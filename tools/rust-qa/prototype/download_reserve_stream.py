"""Compare the release worker and Rust at the 1 GiB download reserve on a private Linux tmpfs."""
import argparse
from contextlib import closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import download_order
from overlapping_uploads import compile_oracle, digest

RESERVE = 1 << 30
PREFIX = b'first original block' * 4096
PAGE = os.sysconf('SC_PAGE_SIZE')
# Send a page-aligned prefix and wait until it has actually occupied disk blocks.
PREFIX = PREFIX[:len(PREFIX) // PAGE * PAGE]
ASSET = 'reserve-original'
PHOTO = 'test-photo.jpg'


def free_bytes(path):
    fs = os.statvfs(path)
    return fs.f_bavail * fs.f_frsize


def set_free_capacity(volume, wanted):
    fs = os.statvfs(volume)
    allocated = (fs.f_blocks - fs.f_bavail) * fs.f_frsize
    subprocess.run(['mount', '-t', 'tmpfs', '-o', 'remount,nodev,nosuid,noexec,size=' + str(allocated + wanted),
                    'tmpfs', volume], check=True)
    assert free_bytes(volume) == wanted


class Peer(download_order.OrderedPeer):
    protocol_version = 'HTTP/1.1'

    def reply(self, status, value):
        if not self.path.endswith('/original') or status != 200:
            return super().reply(status, value)
        peer = self.server
        set_free_capacity(peer.volume, peer.capacity)
        observed = {'freeAtHeaders': free_bytes(peer.volume)}
        peer.responses.append(observed)
        if peer.scenario == 'refused':
            observed['httpStatus'] = 503
            return super().reply(503, {'message': 'Test original unavailable'})
        observed['httpStatus'] = 200
        if peer.scenario == 'short':
            self.send_response(200)
            self.send_header('Content-Length', str(len(value) + 10))
            self.end_headers()
            self.wfile.write(value)
            self.close_connection = True
            return
        if peer.scenario != 'partial':
            return super().reply(200, value)
        # No Content-Length: neither caller knows at the first write that the rest will not fit.
        self.send_response(200)
        self.send_header('Transfer-Encoding', 'chunked')
        self.end_headers()
        self.wfile.write(f'{len(PREFIX):x}\r\n'.encode() + PREFIX + b'\r\n')
        self.wfile.flush()
        end = time.monotonic() + 8
        while free_bytes(peer.volume) > peer.capacity - len(PREFIX) and time.monotonic() < end:
            time.sleep(.02)
        observed['freeAfterPrefix'] = free_bytes(peer.volume)
        set_free_capacity(peer.volume, RESERVE)
        observed['freeBeforeLastByte'] = free_bytes(peer.volume)
        self.wfile.write(b'1\r\n!\r\n0\r\n\r\n')
        self.wfile.flush()


def trial(worker, home, volume, peer, oracle, previous):
    cases = [('empty-below', RESERVE - PAGE, b'', 'normal', 'reserve'),
             ('empty-at-limit', RESERVE, b'', 'normal', 'ok'),
             ('one-byte-at-limit', RESERVE, b'x', 'normal', 'reserve'),
             ('one-page-available', RESERVE + PAGE, b'x', 'normal', 'ok'),
             ('last-byte-crosses-reserve', RESERVE + len(PREFIX) + 4 * PAGE, PREFIX + b'!', 'partial', 'reserve'),
             ('server-refusal-below-limit', RESERVE - PAGE, b'x', 'refused', 'status'),
             ('broken-transfer-with-space', RESERVE + PAGE * 4, b'short body', 'short', 'network')]
    results = {}
    for case, capacity, body, scenario, outcome in cases:
        folder, media = home / case, volume / home.name / case
        folder.mkdir(parents=True)
        s = download_order.Session(worker, folder, peer, [media], selection=('One',))
        s.env.update(HOME=str(folder), XDG_CONFIG_HOME=str(folder/'config'), XDG_STATE_HOME=str(folder/'state'),
                     XDG_DATA_HOME=str(folder/'data'))
        peer.assets = {ASSET: dict(download_order.asset('one', PHOTO, 2024, 2024), bytes=body)}
        peer.volume, peer.capacity, peer.scenario, peer.responses = volume, capacity, scenario, []
        config = folder/'profile/active/config.yaml'
        db = folder/'shipping.db' if oracle else config.with_name('sync-state.db')
        if previous and not oracle and case == 'empty-below':
            outcome = 'ok'
        if oracle:
            run = subprocess.run([*oracle, config, db, '--download-status'], capture_output=True,
                                 text=True, timeout=30, check=True, env=s.env)
            report = json.loads(run.stdout)
        else:
            report, = s.call('scan', ok=outcome == 'ok')
        error = report['syncError']
        files = sorted(str(path.relative_to(media)) for path in media.rglob('*') if path.is_file())
        with closing(sqlite3.connect(db.resolve().as_uri() + '?mode=ro', uri=True)) as sql:
            rows = sql.execute('SELECT relative_path,asset_id,file_size FROM sync_entries').fetchall()
            clocks = sql.execute('SELECT last_successful_sync_utc FROM sync_account_status').fetchall()
        assert peer.responses and all(r['freeAtHeaders'] == capacity for r in peer.responses), (case, peer.responses)
        if outcome == 'ok':
            assert not error and files == [PHOTO] and (media/PHOTO).read_bytes() == body, (case, error, files)
            assert rows == [(PHOTO, ASSET, len(body))] and len(clocks) == 1 and clocks[0][0], (case, rows, clocks)
        else:
            assert error and not files and not rows and not clocks, (case, error, files, rows, clocks)
            reason = error.removeprefix(str(media / PHOTO) + ': ')
            if outcome == 'reserve':
                if previous and not oracle:
                    assert 'Transport' in reason, error
                else:
                    assert reason == 'The download would exhaust the configured free-space reserve.', error
            elif outcome == 'status':
                assert '503' in reason and 'reserve' not in reason.lower(), error
            else:
                assert 'reserve' not in reason.lower() and '503' not in reason, error
        if scenario == 'partial':
            assert any(r.get('freeAfterPrefix', capacity) <= capacity - len(PREFIX)
                       and r.get('freeBeforeLastByte') == RESERVE for r in peer.responses), (home.name, report, peer.responses)
        results[case] = dict(peer=peer.responses, error=error, filenames=files, mappings=rows, clocks=clocks,
                             originalSha256=hashlib.sha256(body).hexdigest())
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous', action='store_true', help='check the two former behaviors at e581dd7')
    parser.add_argument('--sdk', type=Path)
    parser.add_argument('--signed-package', type=Path)
    parser.add_argument('--private-namespaces', nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if bool(args.sdk) != bool(args.signed_package):
        parser.error('Supply both the SDK and the signed Flatpak assemblies')
    namespaces = [os.readlink('/proc/self/ns/' + name) for name in ('mnt', 'net')]
    if not args.private_namespaces:
        subprocess.run(['unshare', '--user', '--map-root-user', '--mount', '--propagation', 'private', '--net',
                        sys.executable, '-IB', __file__, *sys.argv[1:], '--private-namespaces', *namespaces], check=True)
        return
    assert all(a != b for a, b in zip(namespaces, args.private_namespaces, strict=True))
    subprocess.run(['ip', 'link', 'set', 'lo', 'up'], check=True)
    worker = args.worker.resolve(strict=True)
    result = dict(workerSha256=digest(worker), reserve=RESERVE, page=PAGE)
    with tempfile.TemporaryDirectory(prefix='ifw-reserve-stream-') as name:
        area = Path(name)
        volume = area/'volume'
        volume.mkdir()
        subprocess.run(['mount', '-t', 'tmpfs', '-o', 'size=128m,nodev,nosuid,noexec', 'tmpfs', volume], check=True)
        try:
            with ThreadingHTTPServer(('127.0.0.1', 0), Peer) as peer:
                thread = threading.Thread(target=peer.serve_forever)
                thread.start()
                try:
                    if args.sdk:
                        oracle, result['shippingAssemblies'] = compile_oracle(
                            args.sdk.resolve(), args.signed_package.resolve(), area/'oracle')
                        result['shipping'] = trial(worker, area/'shipping', volume, peer, oracle, False)
                    result['rust'] = trial(worker, area/'rust', volume, peer, None, args.previous)
                finally:
                    peer.shutdown()
                    thread.join()
        finally:
            subprocess.run(['umount', volume], check=True)
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()

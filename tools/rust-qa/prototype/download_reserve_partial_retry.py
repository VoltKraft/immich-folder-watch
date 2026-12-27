"""Exercise a running watcher after part of an original consumed the last space above its reserve."""
import argparse
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import download_free_space as disk
import download_order
import download_reserve_stream as stream
from upload_new_stop import monitoring, stop, wait_report


class PartialPeer(stream.Peer):
    def reply(self, status, value):
        if self.path.endswith('/original') and status == 200:
            self.server.requests.append((self.path.split('/')[3], time.monotonic()))
            if len(self.server.requests) == 1:
                # Wait until the prefix has actually reached the filesystem, then send the last byte.
                return super().reply(status, value)
        return download_order.OrderedPeer.reply(self, status, value)


def trial(worker, home, volume, peer, mode, previous):
    name = 'camera.jpg'
    media = volume.path / 'mirror'
    session = download_order.Session(worker, home, peer, [media], selection=('One',), batch=1)
    profile = home / 'profile'
    db = profile / 'active/sync-state.db'
    initial = stream.PREFIX + b'!'
    original_id = 'first-original'
    asset = dict(download_order.asset('one', name, 2024, 2024), bytes=initial)
    peer.assets = {original_id: asset}
    peer.requests, peer.responses = [], []
    peer.volume, peer.capacity, peer.scenario = volume.path, stream.RESERVE + len(stream.PREFIX) + stream.PAGE * 4, 'partial'
    with monitoring(session.argv, session.env) as (watcher, reports):
        failed = wait_report(reports, lambda r: r['failed'] == 1)
        assert failed['syncError'] == f'{media / name}: {disk.ENGLISH}'
        initial_reply, = peer.responses
        assert initial_reply['freeAtHeaders'] - initial_reply['freeAfterPrefix'] == len(stream.PREFIX)
        assert initial_reply['freeBeforeLastByte'] == stream.RESERVE
        disk.verify_empty(disk.snapshot(db, media))
        free_after_cleanup = stream.free_bytes(volume.path)
        assert free_after_cleanup == stream.RESERVE + len(initial) - 1
        begin = peer.requests[0][1]
        if mode == 'replace':
            # The next inventory selects a different ID as the only member with this filename.
            chosen, body = 'replacement-original', b'r'
            peer.assets = {chosen: dict(asset, bytes=body)}
        elif mode == 'shrink':
            # A previously rejected original is served in its new shorter form under the same ID.
            chosen, body = original_id, b's'
            peer.assets[chosen] = dict(asset, bytes=body)
        elif mode == 'contended':
            # At the first due check, a fresh photo claims the only transfer slot.
            due = time.monotonic() + 10.1
            def competing_photo(_album):
                time.sleep(max(0, due - time.monotonic()))
                stream.set_free_capacity(volume.path, stream.RESERVE + len(stream.PREFIX) + stream.PAGE * 4)
                peer.assets['other-original'] = dict(asset, name='other.jpg', bytes=b'o')
                peer.after_listing = None
            peer.after_listing = competing_photo
            other = wait_report(reports, lambda r: r['downloaded'] == 1)
            assert other['pending'] == 1 and not other['failed'] and other['syncError'] is None, other
            assert (media / 'other.jpg').read_bytes() == b'o'
            chosen, body = original_id, initial
        else:
            # The worker must keep processing its one-second scans after the retry timer expires.
            while time.monotonic() - begin < 12:
                report = wait_report(reports, lambda r: True)
                assert report['syncError'] == failed['syncError'] and not report['downloaded'], report
            if previous:
                assert len(peer.requests) >= 5, peer.requests
            else:
                assert len(peer.requests) == 1, peer.requests
            stream.set_free_capacity(volume.path, stream.RESERVE + len(stream.PREFIX) + stream.PAGE * 4)
            chosen, body = original_id, initial
        changed = time.monotonic()
        report = wait_report(reports, lambda r: r['downloaded'] == 1, timeout=85)
        assert not report['failed'] and report['syncError'] is None, report
        saved = disk.snapshot(db, media)
        row, = [r for r in saved['mappings'] if r['relative_path'] == name]
        assert row['asset_id'] == chosen and row['file_size'] == len(body) and saved['clocks']
        expected = {name, 'other.jpg'} if mode == 'contended' else {name}
        assert set(saved['files']) == expected and (media / name).read_bytes() == body
        assert stop(watcher) == 0
    requests = [(key, round(stamp - begin, 3)) for key, stamp in peer.requests]
    delay = peer.requests[-1][1] - changed
    if not previous:
        middle = ['other-original'] if mode == 'contended' else []
        assert [key for key, _ in requests] == [original_id, *middle, chosen], requests
        if mode == 'shrink':
            assert 59.5 <= requests[-1][1] <= 77, requests
        if mode == 'space':
            assert delay <= 13, requests
        if mode == 'replace':
            assert delay < 8, requests  # A different asset must not inherit the original's wait.
    count = len(peer.requests)
    reopened, = session.call('scan')
    assert reopened['unchanged'] == len(expected) and not (reopened['uploaded'] or reopened['downloaded'] or reopened['failed'])
    assert len(peer.requests) == count and disk.snapshot(db, media) == saved
    evidence = dict(firstResponse=initial_reply, freeAfterCleanup=free_after_cleanup, requests=requests,
                    secondsAfterChange=round(delay, 3), watcherPid=watcher.pid, finalMapping=row,
                    transferClock=saved['clocks'], file=saved['files'][name], reopened=reopened)
    if mode == 'contended':
        evidence['competingTransferReport'] = other
    return evidence


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous', action='store_true', help='expect repeated reads on 27e52c1')
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--private', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.private:
        subprocess.run(disk.namespaced([sys.executable, '-IB', str(Path(__file__).resolve()), *sys.argv[1:], '--private']), check=True)
        return
    worker = args.worker.resolve(strict=True)
    result = dict(workerSha256=disk.digest(worker), previous=args.previous, cases={})
    with tempfile.TemporaryDirectory(prefix='ifw-reserve-retry-') as name, ThreadingHTTPServer(('127.0.0.1', 0), PartialPeer) as peer:
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            modes = ['space', 'replace', 'shrink']
            if not args.previous:
                modes.append('contended')
            for mode in modes:
                home = Path(name) / mode
                home.mkdir()
                with disk.small_volume(home / 'volume') as volume:
                    result['cases'][mode] = trial(worker, home, volume, peer, mode, args.previous)
        finally:
            peer.shutdown()
            thread.join()
    args.output.write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    main()

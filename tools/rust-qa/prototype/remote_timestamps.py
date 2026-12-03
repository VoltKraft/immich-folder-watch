"""Compare the dates, download order and restart of originals in a Central European test zone."""
import argparse
from contextlib import closing, contextmanager
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile
import threading
import time

import download_order


# Expected Unix nanoseconds from independently specified UTC instants (winter UTC+1,
# summer UTC+2; the shipping DateTimeOffset reader uses standard time at both transitions).
DATES = {
    'winter': ('2020-01-15T12:15:30', 1579086930000000000),
    'gap': ('2020-03-29T02:15:00', 1585444500000000000),
    'overlap': ('2020-10-25T02:15:00', 1603588500000000000),
    'local': ('2020-07-01T04:00:00', 1593568800000000000),
    'offset': ('2020-07-01T05:30:00+03:00', 1593570600000000000),
    'long': ('2020-07-01T05:45:00.1234567890123456+03:00', 1593571500123456700),
    'utc': ('2020-07-01T03:00:00Z', 1593572400000000000),
}
LOCAL = {'winter', 'gap', 'overlap', 'local'}
LOCAL_MODIFIED = ('2020-07-02T06:00:01.1234567', 1593662401123456700)


@contextmanager
def receiver():
    with ThreadingHTTPServer(('127.0.0.1', 0), download_order.OrderedPeer) as peer:
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            yield peer
        finally:
            peer.shutdown()
            thread.join()


def rows(database):
    if not database.is_file():
        return {}
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
        if not db.execute("SELECT 1 FROM sqlite_schema WHERE name='sync_entries'").fetchone():
            return {}
        return dict(db.execute('SELECT relative_path,asset_id FROM sync_entries'))


def snapshot(media):
    result = {}
    for path in media.glob('*.jpg'):
        info = path.stat()
        result[path.stem] = {'sha256': hashlib.sha256(path.read_bytes()).hexdigest(),
                             'mtimeNs': info.st_mtime_ns, 'fileId': info.st_ino}
        if os.name == 'nt':
            result[path.stem]['createdNs'] = info.st_birthtime_ns
    return result


def populate(peer):
    peer.assets = {key: dict(download_order.asset('one', key + '.jpg'), created=value, modified=value)
                   for key, (value, _) in DATES.items()}
    peer.assets['local']['modified'] = LOCAL_MODIFIED[0]


def checked_originals(media, peer, old=False):
    expected_order = sorted(DATES, key=lambda key: DATES[key][1])
    requests = list(peer.originals)
    expected_requests = ['offset', 'long', 'utc', 'winter', 'gap', 'overlap', 'local'] if old else expected_order
    assert requests == expected_requests, (requests, expected_requests)
    originals = snapshot(media)
    assert originals.keys() == DATES.keys()
    for key, (_, created_ns) in DATES.items():
        file = originals[key]
        assert file['sha256'] == hashlib.sha256(peer.assets[key]['bytes']).hexdigest()
        modified_ns = LOCAL_MODIFIED[1] if key == 'local' and os.name == 'nt' else created_ns
        if old and key in LOCAL:
            assert file['mtimeNs'] != modified_ns
        else:
            assert file['mtimeNs'] == modified_ns, (key, file['mtimeNs'], modified_ns)
            if os.name == 'nt':
                assert file['createdNs'] == created_ns, (key, file['createdNs'], created_ns)
    return originals


def observe(worker, folder, peer, *, run_shipping=None, zone=None, old=False):
    """Scan twice with one private profile. The optional shipping callback starts the real .NET worker."""
    folder = folder.resolve()
    media = folder / 'album'
    session = download_order.Session(worker, folder, peer, [media], batch=1, selection=('One',))
    if zone:
        session.env['TZ'] = zone
    session.env.update(HOME=str(folder), XDG_CONFIG_HOME=str(folder / 'config'),
                       XDG_DATA_HOME=str(folder / 'data'), XDG_STATE_HOME=str(folder / 'state'))
    populate(peer)
    database = folder / 'profile/active/sync-state.db' if run_shipping is None else folder / 'shipping.db'
    expected_rows = {key + '.jpg': key for key in DATES}

    def scan():
        if run_shipping is None:
            result, = session.call('scan')
            assert result['failed'] == result['pending'] == result['uploaded'] == 0, result
            return result
        run_shipping(folder / 'profile/active/config.yaml', database, session.env, set(DATES))
        return None

    first = scan()
    requests = list(peer.originals)
    originals = checked_originals(media, peer, old)
    assert rows(database) == expected_rows
    peer.originals.clear()
    peer.events.clear()
    second = scan()
    assert any(event == 'list' for event, _ in peer.events), peer.events
    assert peer.originals == [] and rows(database) == expected_rows and snapshot(media) == originals
    if first is not None:
        assert first['downloaded'] == len(DATES) and second['downloaded'] == 0
    return {'originalRequests': requests, 'secondRequests': list(peer.originals), 'files': originals,
            'rows': expected_rows, 'firstScan': first, 'secondScan': second}


def shipping_runner(command, peer):
    def run(config, database, env, expected_ids):
        query_count = len(peer.events)
        proc = subprocess.Popen([*command, config, database], env=env, stdin=subprocess.PIPE, text=True)
        try:
            deadline = time.monotonic() + 30
            while proc.poll() is None and time.monotonic() < deadline:
                if set(rows(database).values()) == expected_ids and any(
                        kind == 'list' for kind, _ in peer.events[query_count:]):
                    break
                time.sleep(.05)
            else:
                raise RuntimeError('Shipping worker did not read the album and commit its mappings')
            proc.communicate('stop\n', timeout=15)
            assert proc.returncode == 0
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    return run


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--sdk', type=Path)
    parser.add_argument('--signed-package', type=Path)
    parser.add_argument('--old', action='store_true', help='verify the previous worker discards offsetless dates')
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if bool(args.sdk) != bool(args.signed_package):
        parser.error('Supply both the .NET SDK and the signed Flatpak assemblies')
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory() as work, receiver() as peer:
        home = Path(work)
        result = {'workerSha256': hashlib.sha256(worker.read_bytes()).hexdigest(),
                  'rust': observe(worker, home/'rust', peer, zone='Europe/Berlin', old=args.old)}
        if args.sdk:
            from overlapping_uploads import compile_oracle
            command, assemblies = compile_oracle(args.sdk.resolve(), args.signed_package.resolve(), home/'shipping-bin')
            result['shipping'] = observe(worker, home/'shipping', peer, run_shipping=shipping_runner(command, peer),
                                         zone='Europe/Berlin')
            result['shippingAssemblies'] = assemblies
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()

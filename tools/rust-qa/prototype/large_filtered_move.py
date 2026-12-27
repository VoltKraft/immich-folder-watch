"""Rename a photo beside 100,000 excluded entries or in a periodic-only mirror."""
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
import large_folder_moves as moves


class PeriodicPeer(moves.Peer):
    """Serve the empty neighboring albums and keep the original paged mirror."""

    def body(self):
        return self.query_body if self.query_body is not None else super().body()

    query_body = None

    def do_POST(self):
        if self.path != '/api/search/metadata' or self.headers.get('x-api-key') != moves.flow['KEY']:
            return super().do_POST()
        self.query_body = super().body()
        try:
            query = json.loads(self.query_body)
            ids = query.get('albumIds', [])
            if ids == [moves.ALBUM] and query['page'] == 1:
                gate = getattr(self.server, 'before_page', None)
                if gate:
                    gate()
            if len(ids) == 1 and ids[0] != moves.ALBUM and ids[0] in self.server.albums:
                assert query['page'] == 1
                return self.reply(200, {'assets': {'items': [], 'nextPage': None}})
            return super().do_POST()
        finally:
            self.query_body = None


def rename_twice(peer, pid, mappings, initial, before, after, identity):
    """Move the intermediate NTFS name before another inventory can reopen it."""
    from windows_delete_name import worker_handle

    committed, resume = threading.Event(), threading.Event()
    expected = dict(initial)
    expected[after.name] = expected.pop(before.name)

    def before_page():
        if after.name in mappings():
            committed.set()
            if not resume.wait(30):
                raise TimeoutError('Second rename did not release the album inventory')

    final = after.with_name('renamed-again.jpg')
    peer.before_page = before_page
    try:
        before.rename(after)
        assert committed.wait(60), 'No album inventory after the first rename'
        assert mappings() == expected and not before.exists() and not peer.mutations
        middle = after.stat()
        assert middle.st_ino and os.path.samestat(identity, middle) and identity.st_mtime_ns == middle.st_mtime_ns
        observed = worker_handle(after, pid)
        assert observed['workerHoldsFile'] is True, observed
        after.rename(final)
        assert not after.exists() and os.path.samestat(identity, final.stat())
        assert final.stat().st_mtime_ns == identity.st_mtime_ns
        receipt = {'from': after.name, 'to': final.name, 'rowId': expected[after.name][0],
                   'fileId': middle.st_ino, 'modifiedNs': middle.st_mtime_ns,
                   'workerHoldsFile': observed['workerHoldsFile']}
        return final, receipt
    finally:
        peer.before_page = None
        resume.set()


def trial(worker, home, peer, indexed, previous, periodic=False):
    profile, media = home/'profile', home/'media'
    media.mkdir()
    argv = [str(worker), '--profile', str(profile)]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'

    def call(action, value=None):
        response = subprocess.run([*argv, action], env=env, input=json.dumps(value) if value else '',
                                  text=True, encoding='utf-8', capture_output=True, check=True, timeout=160)
        return json.loads(response.stdout)

    def mappings():
        database = profile/'active'/'sync-state.db'
        with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as db:
            return {name: (key, asset, album, direction, status) for name, key, asset, album, direction, status
                    in db.execute('SELECT relative_path,rowid,asset_id,album_name,direction,status FROM sync_entries')}

    sources = []
    peer.albums = {moves.ALBUM: moves.TITLE}
    if periodic:
        # Reserve all native subscriptions before the mirror. No sleep or ordering
        # of NTFS publication events can provide a rename notification for it.
        indexed = True
        for i in range(16):
            folder = home/f'empty-{i:02}'
            folder.mkdir()
            # An upload-only peer independently prevents a filtered move.
            peer.albums[folder.name] = folder.name
            sources.append(dict(path=str(folder), mode='sync', albumName=folder.name, extensions=['.jpg']))
    sources.append(dict(path=str(media), mode='sync', albumName=moves.TITLE, extensions=['.jpg']))
    call('save', dict(call('describe'), apiKey=moves.flow['KEY'], serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                      allowInsecureHttp=True, batchIntervalSeconds=1, maxBatchSize=100, maxAttempts=1,
                      fileReadyTimeoutSeconds=3, sources=sources))
    peer.assets = {moves.photo(i): moves.original(moves.photo(i)) for i in range(256 if indexed else 1)}
    peer.originals, peer.details, peer.pages, peer.mutations = [], [], [], []
    peer.wrong_original, peer.withheld = None, []
    excluded = 0 if periodic else 100_000
    for i in range(excluded):
        (media/f'{i:05}.skip').touch(exist_ok=False)
    wait = moves.watch['wait_report']
    with moves.watch['monitoring'](argv, env) as (process, reports):
        def coverage(r):
            if periodic:
                assert r['nativeWatchSources'] == 16 and r['periodicOnlySources'] == 1, r
                assert not r['nativeWatchWarnings'], r

        def ready(r):
            coverage(r)
            if periodic:
                assert not r['failed'] and not r['uploaded'], r
            return not r['pending'] and not r['failed'] and len(mappings()) == len(peer.assets)

        wait(reports, ready, timeout=300)
        asset = moves.photo(256 if indexed else 0)
        if indexed:
            peer.assets = dict(peer.assets, **{asset: moves.original(asset)})
            published = wait(reports, ready, timeout=160)
        initial = mappings()
        assert len(peer.originals) == len(peer.assets) and not peer.mutations
        before = media/peer.assets[asset]['name']
        after = media/'renamed.jpg'
        if periodic:
            assert published['downloaded'] == 1 and initial[before.name] == (257, asset, moves.TITLE, 1, 0)
        held = moves.media_handles(process.pid, media)
        if held is not None:
            assert (before.name in held) == (not indexed)
        identity = before.stat()
        second = None
        if periodic and not previous and os.name == 'nt':
            after, second = rename_twice(peer, process.pid, mappings, initial, before, after, identity)
        else:
            before.rename(after)
        incoming = 'next'
        if not (periodic and previous):
            peer.assets = dict(peer.assets, **{incoming: moves.original(incoming)})
        if periodic and previous:
            # The older NTFS worker can see the file ID but lacks its event proof.
            failed = [wait(reports, lambda r: any('local rename identity is ambiguous' in e
                                                  for e in r['errors']), timeout=45) for _ in range(2)]
            for report in failed:
                coverage(report)
                assert report['failed'] == 1 and not report['uploaded'] and not report['downloaded'], report
            assert initial == mappings() and len(peer.originals) == 257 and not peer.mutations
            summary = dict(failures=[r['errors'] for r in failed])
        elif previous:
            failed = [wait(reports, lambda r: any('directory enumeration limit reached' in e
                                                 for e in r['errors']), timeout=160) for _ in range(2)]
            assert initial == mappings() and incoming not in peer.originals and not peer.mutations
            summary = dict(failures=[r['errors'] for r in failed])
        else:
            wait(reports, lambda r: ready(r) and after.name in mappings(), timeout=60 if periodic else 240)
            current = mappings()
            assert current[after.name] == initial.pop(before.name)
            assert all(current[name] == row for name, row in initial.items())
            assert current['next.jpg'][1:] == (incoming, moves.TITLE, 1, 0)
            assert (media/'next.jpg').read_bytes() == peer.assets[incoming]['bytes']
            summary = dict(rowId=current[after.name][0], count=len(current))
        assert not before.exists() and os.path.samestat(identity, after.stat())
        assert after.read_bytes() == moves.original(asset)['bytes']
        if periodic:
            summary.update(periodic=True, nativeWatchSources=published['nativeWatchSources'],
                           periodicOnlySources=published['periodicOnlySources'])
        assert moves.watch['stop'](process) == 0
    if not previous:
        reads = list(peer.originals)
        scan = call('scan')
        assert not scan['failed'] and not scan['uploaded'] and not scan['downloaded']
        if periodic:
            assert scan['unchanged'] == 258 and not scan['pending']
        assert current == mappings() and peer.originals == reads
        if second:
            final = after.stat()
            assert os.path.samestat(identity, final) and final.st_mtime_ns == identity.st_mtime_ns
            assert not before.exists() and not (media/second['from']).exists()
            assert after.read_bytes() == moves.original(asset)['bytes']
            summary['secondRename'] = dict(second, unchangedAfterRestart=scan['unchanged'])
        summary['restart'] = scan
    assert not peer.mutations
    return dict(workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(), indexed=indexed,
                previous=previous, excluded=excluded, mutations=peer.mutations, **summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--indexed', action='store_true')
    parser.add_argument('--periodic', action='store_true',
                        help='rename the 257th photo in source 17 without native events, twice on Windows')
    parser.add_argument('--previous', action='store_true',
                        help='expect the old enumeration limit, or the NTFS ambiguity with --periodic')
    args = parser.parse_args()
    handler = PeriodicPeer if args.periodic else moves.Peer
    with ThreadingHTTPServer(('127.0.0.1', 0), handler) as server, tempfile.TemporaryDirectory() as directory:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            print(json.dumps(trial(args.worker.resolve(), Path(directory), server, args.indexed, args.previous,
                                   args.periodic)))
        finally:
            server.shutdown()
            thread.join()

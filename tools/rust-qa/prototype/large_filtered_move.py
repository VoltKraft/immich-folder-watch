"""Rename a held or indexed photo alongside 100,000 excluded directory entries."""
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


def trial(worker, home, peer, indexed, previous):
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

    call('save', dict(call('describe'), apiKey=moves.flow['KEY'], serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                      allowInsecureHttp=True, batchIntervalSeconds=1, maxBatchSize=100, maxAttempts=1,
                      fileReadyTimeoutSeconds=3, sources=[dict(path=str(media), mode='sync', albumName=moves.TITLE,
                                                               extensions=['.jpg'])]))
    peer.albums = {moves.ALBUM: moves.TITLE}
    peer.assets = {moves.photo(i): moves.original(moves.photo(i)) for i in range(256 if indexed else 1)}
    peer.originals, peer.details, peer.pages, peer.mutations = [], [], [], []
    peer.wrong_original, peer.withheld = None, []
    for i in range(100_000):
        (media/f'{i:05}.skip').touch(exist_ok=False)
    wait = moves.watch['wait_report']
    with moves.watch['monitoring'](argv, env) as (process, reports):
        def ready(r):
            return not r['pending'] and not r['failed'] and len(mappings()) == len(peer.assets)

        wait(reports, ready, timeout=300)
        asset = moves.photo(256 if indexed else 0)
        if indexed:
            peer.assets = dict(peer.assets, **{asset: moves.original(asset)})
            wait(reports, ready, timeout=160)
        initial = mappings()
        assert len(peer.originals) == len(peer.assets) and not peer.mutations
        before = media/peer.assets[asset]['name']
        after = media/'renamed.jpg'
        held = moves.media_handles(process.pid, media)
        if held is not None:
            assert (before.name in held) == (not indexed)
        identity = before.stat()
        before.rename(after)
        incoming = 'next'
        peer.assets = dict(peer.assets, **{incoming: moves.original(incoming)})
        if previous:
            failed = [wait(reports, lambda r: any('directory enumeration limit reached' in e
                                                 for e in r['errors']), timeout=160) for _ in range(2)]
            assert initial == mappings() and incoming not in peer.originals and not peer.mutations
            summary = dict(failures=[r['errors'] for r in failed])
        else:
            wait(reports, lambda r: ready(r) and after.name in mappings(), timeout=240)
            current = mappings()
            assert current[after.name] == initial.pop(before.name)
            assert all(current[name] == row for name, row in initial.items())
            assert current['next.jpg'][1:] == (incoming, moves.TITLE, 1, 0)
            assert (media/'next.jpg').read_bytes() == peer.assets[incoming]['bytes']
            summary = dict(rowId=current[after.name][0], count=len(current))
        assert not before.exists() and os.path.samestat(identity, after.stat())
        assert after.read_bytes() == moves.original(asset)['bytes']
        assert moves.watch['stop'](process) == 0
    if not previous:
        reads = list(peer.originals)
        scan = call('scan')
        assert not scan['failed'] and not scan['uploaded'] and not scan['downloaded']
        assert current == mappings() and peer.originals == reads
        summary['restart'] = scan
    assert not peer.mutations
    return dict(workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(), indexed=indexed,
                previous=previous, excluded=100_000, mutations=peer.mutations, **summary)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--indexed', action='store_true')
    parser.add_argument('--previous', action='store_true')
    args = parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1', 0), moves.Peer) as server, tempfile.TemporaryDirectory() as directory:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            print(json.dumps(trial(args.worker.resolve(), Path(directory), server, args.indexed, args.previous)))
        finally:
            server.shutdown()
            thread.join()

"""Sync originals and follow a live album rename in a mirror with over 512 directories."""
import argparse
from contextlib import closing, contextmanager
import hashlib
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import queue
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time


order = runpy.run_path(str(Path(__file__).with_name('download_order.py')))
flow = order['flow']
LOCAL = b'private original from the root of a large mirror'
ROOT = b'private unassigned remote original'
MEMBER = b'private original in the last album directory'


class AlbumPeer(flow['Peer']):
    def do_GET(self):
        if self.path == '/api/albums' and (gate := self.server.gate):
            reached, release = gate
            reached.set()
            if not release.wait(25):
                return self.reply(503, {})
        return super().do_GET()


@contextmanager
def receiver():
    with ThreadingHTTPServer(('127.0.0.1', 0), AlbumPeer) as peer:
        peer.creates, peer.renames, peer.removals = [], [], []
        peer.broken = False
        peer.gate = None
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            yield peer
        finally:
            peer.shutdown()
            thread.join()


def setup(worker, home, peer, count):
    root = home / 'mirror'
    session = order['Session'](worker, home, peer, [root], selection=('',), batch=8)
    for i in range(1, count+1):
        (root / f'Event {i:03}').mkdir()
    album = f'Event {count:03}'
    peer.albums = {'existing': album}
    peer.assets = {
        'outside-albums': dict(name='outside.jpg', album=None, bytes=ROOT, trashed=False),
        'album-member': dict(name='inside.jpg', album='existing', bytes=MEMBER, trashed=False),
    }
    (root / 'local.jpg').write_bytes(LOCAL)
    return session, root


def database(home):
    with closing(sqlite3.connect((home/'profile/active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as db:
        mappings = db.execute('select asset_id, relative_path, album_name, file_size from sync_entries order by asset_id')
        return dict(rows=[list(row) for row in mappings],
                    clocks=db.execute('select last_successful_sync_utc from sync_account_status').fetchall(),
                    ownership=dict(db.execute('select album_id, directory_key from owned_albums')))


def snapshot(home, root, peer, album):
    files = {}
    for path in (root/'local.jpg', root/'outside.jpg', root/album/'inside.jpg'):
        if path.exists():
            files[str(path.relative_to(root))] = dict(fileId=path.stat().st_ino,
                                                       sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    return dict(**database(home), files=files, get=list(peer.originals),
                post=[hashlib.sha256(data).hexdigest() for data in peer.uploads])


def verify_synced(state, album):
    expected = {'album-member': (str(Path(album)/'inside.jpg'),album,MEMBER),
                'outside-albums': ('outside.jpg','',ROOT), 'local-id': ('local.jpg','',LOCAL)}
    assert state['rows'] == [[key, path, title, len(data)] for key,(path,title,data) in sorted(expected.items())], state
    assert sorted(state['get']) == ['album-member','outside-albums'] and state['post'] == [hashlib.sha256(LOCAL).hexdigest()], state
    assert len(state['clocks']) == 1 and state['clocks'][0][0]
    for path, _, data in expected.values():
        assert state['files'][path]['sha256'] == hashlib.sha256(data).hexdigest() and state['files'][path]['fileId'] > 0


@contextmanager
def watching(session):
    process = subprocess.Popen([*session.argv, 'watch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                               stderr=subprocess.PIPE, text=True, env=session.env)
    reports = queue.Queue()
    def consume():
        for line in process.stdout:
            reports.put(json.loads(line))
        reports.put(None)
    reader = threading.Thread(target=consume, daemon=True)
    reader.start()
    def wait_for(test):
        deadline = time.monotonic()+45
        while time.monotonic() < deadline:
            report = reports.get(timeout=max(.1, deadline-time.monotonic()))
            if report is None:
                raise RuntimeError(process.stderr.read())
            if test(report):
                return report
        raise TimeoutError('No confirmed album ownership change')
    try:
        yield wait_for
        process.stdin.write('stop\n')
        process.stdin.flush()
        assert process.wait(timeout=45) == 0
    finally:
        if process.poll() is None:
            process.kill()
            process.wait()
        reader.join(timeout=3)


def owned_changes(session, home, root, peer):
    with watching(session) as wait_for:
        wait_for(lambda r: not r['failed'] and not database(home)['ownership'])
        (root/'New event').mkdir()
        wait_for(lambda r: not r['failed'] and bool(database(home)['ownership']))
        [(album, _)] = database(home)['ownership'].items()
        assert peer.albums[album] == 'New event'
        original_dir = (root/'New event').stat().st_ino
        (root/'New event').rename(root/'Moved event')
        wait_for(lambda r: not r['failed'] and peer.albums.get(album) == 'Moved event' and album in database(home)['ownership'])
        assert original_dir == (root/'Moved event').stat().st_ino
        (root/'Moved event').rmdir()
        wait_for(lambda r: not r['failed'] and album not in peer.albums and not database(home)['ownership'])
    assert peer.creates == [album] and peer.renames == [(album,'Moved event')] and peer.removals == [album]
    assert peer.albums == {'existing':'Event 513'} and not peer.trash
    return dict(albumId=album, created=list(peer.creates), renamed=list(peer.renames), removed=list(peer.removals),
                retained=dict(peer.albums), directoryId=original_dir)


def trial(worker, home, previous):
    result = {}
    for count in (512, 513):
        with receiver() as peer:
            case = home / str(count)
            session, root = setup(worker, case, peer, count)
            album = peer.albums['existing']
            limited = previous and count == 513
            report, = session.call('scan', ok=not limited)
            state = snapshot(case, root, peer, album)
            result[f'at{count}'] = dict(report=report, state=state)
            if limited:
                assert 'too many first-level album directories' in report['syncError'] and report['failed']
                assert not any(state[k] for k in ('rows','clocks','post','get','ownership'))
                assert list(state['files']) == ['local.jpg']
                continue
            assert report['downloaded'] == 2 and report['uploaded'] == 1 and not report['failed']
            verify_synced(state, album)
            if count == 513:
                result['ownership'] = owned_changes(session, case, root, peer)
                restarted, = session.call('scan')
                again = snapshot(case, root, peer, album)
                assert restarted['unchanged'] == 3 and not any(restarted[k] for k in ('pending','uploaded','downloaded','failed'))
                assert again == state
                result['afterRestart'] = dict(report=restarted, state=again)
    return result


def limited_process(worker, home):
    """Constrain only this Linux worker; retain unpublished albums and allow root transfers."""
    with receiver() as peer:
        session, root = setup(worker, home, peer, 513)
        album = peer.albums['existing']
        session.argv[:0] = ['prlimit', '--nofile=64:64', '--']
        constrained, = session.call('scan', ok=False)
        state = snapshot(home, root, peer, album)
        assert constrained['failed'] and 'file handles' in constrained['syncError'], constrained
        assert constrained['uploaded'] == constrained['downloaded'] == 1
        assert state['get'] == ['outside-albums'] and set(state['files']) == {'local.jpg', 'outside.jpg'}
        assert {r[0] for r in state['rows']} == {'local-id', 'outside-albums'}
        assert peer.albums == {'existing':album} and not any((peer.creates,peer.renames,peer.removals,peer.trash))
        del session.argv[:3]
        recovered, = session.call('scan')
        again = snapshot(home, root, peer, album)
        verify_synced(again, album)
        assert recovered['downloaded'] == 1 and not recovered['uploaded'] and not recovered['failed']
        return dict(softAndHardFdLimit=64, constrained=constrained, before=state, recovered=recovered, after=again)


@contextmanager
def editing_tree(peer):
    reached, release = threading.Event(), threading.Event()
    peer.gate = (reached, release)
    try:
        assert reached.wait(25), 'No album inventory reached the loopback peer'
        yield
    finally:
        peer.gate = None
        release.set()


def replaced_tree(worker, home):
    """Keep live ownership through pressure and retire only directories replaced across it."""
    with receiver() as peer:
        session, root = setup(worker, home, peer, 80)
        second = home / 'separate'
        second.mkdir()
        original, = session.call('describe')
        session.call('save', payload=dict(original, sources=[*original['sources'],
                     dict(mode='sync',path=str(second),albumName='Independent',extensions=['.jpg'])]))
        peer.albums['independent'] = 'Independent'
        session.argv[:0] = ['prlimit', '--nofile=160:160', '--']
        with watching(session) as wait_for:
            wait_for(lambda r: not r['failed'] and len(database(home)['rows']) == 3)
            for name in ('Keep', 'Replace'):
                (root/name).mkdir()
                wait_for(lambda r: not r['failed'] and name in peer.albums.values())
            keep, replace = (next(id for id,title in peer.albums.items() if title==name) for name in ('Keep','Replace'))
            with editing_tree(peer):
                for i in range(120):
                    (root/f'filler-{i}').mkdir()
            limited = wait_for(lambda r: 'file handles' in str(r['errors']))
            assert {keep, replace} == set(database(home)['ownership'])
            outside = home/'detached'
            outside.mkdir()
            with editing_tree(peer):
                for name in [*(f'Event {i:03}' for i in range(1,80)), 'Replace']:
                    (root/name).rename(outside/name)
                    (root/name).mkdir()
                for i in range(120):
                    (root/f'filler-{i}').rmdir()
                del peer.albums['independent']
                peer.albums['new-record'] = 'Event 001'
                peer.assets['new-member'] = dict(name='new.jpg',album='new-record',bytes=b'after replacing the tree',trashed=False)
            recovered = wait_for(lambda r: 'new-member' in peer.originals and (root/'Event 001'/'new.jpg').is_file()
                                 and 'Independent' in str(r['errors']))
            assert (root/'Event 001'/'new.jpg').read_bytes() == peer.assets['new-member']['bytes']
            assert set(database(home)['ownership']) == {keep}
            peer.albums['independent'] = 'Independent'
            wait_for(lambda r: not r['failed'])
            (root/'Keep').rename(root/'Moved')
            wait_for(lambda r: not r['failed'] and peer.albums.get(keep) == 'Moved')
            (root/'Replace').rmdir()
            scans = peer.album_reads
            wait_for(lambda r: not r['failed'] and peer.album_reads >= scans + 2)
            assert peer.albums[replace] == 'Replace' and not peer.removals and not peer.trash
            assert set(peer.creates) == {keep,replace} and peer.renames == [(keep,'Moved')]
        return dict(softAndHardFdLimit=160, pressure=limited, recoveredWhilePeerMissing=recovered,
                    retainedId=keep, releasedId=replace, peerAfter=dict(peer.albums),
                    renamed=list(peer.renames), removed=list(peer.removals), state=database(home))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous', action='store_true')
    parser.add_argument('--temp-root', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--low-handles', action='store_true', help='also constrain a separate Linux worker with prlimit')
    args = parser.parse_args()
    if args.low_handles and (sys.platform != 'linux' or args.previous):
        parser.error('--low-handles requires the corrected native Linux worker')
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory(dir=args.temp_root) as tmp:
        result = trial(worker, Path(tmp), args.previous)
        if args.low_handles:
            result['limitedProcess'] = limited_process(worker, Path(tmp)/'limited')
            result['replacedTree'] = replaced_tree(worker, Path(tmp)/'replaced')
    result.update(sourceRevision=worker.with_name('REVISION.txt').read_text(encoding='ascii').strip(),
                  workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(), previous=args.previous)
    args.output.write_text(json.dumps(result, indent=2)+'\n', encoding='utf-8')

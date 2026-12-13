"""Write through an existing shared handle after the worker finishes a cleanup attempt."""
import argparse
from contextlib import contextmanager, nullcontext
import hashlib
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from accepted_clock import ALBUM_ID, ClockPeer, identity, running_peer
from cleanup_retry import ALBUM, FILENAME, KEY, ORIGINAL, ORIGINAL_ID, REPLACEMENT, REPLACEMENT_ID, clock, invoke, serve, state
from upload_new_stop import monitoring, stop, wait_report


@contextmanager
def shared_writer(photo):
    if os.name == 'nt':
        import ctypes
        from ctypes import wintypes as w
        import msvcrt
        kernel = ctypes.WinDLL('kernel32', use_last_error=True)
        create = kernel.CreateFileW
        create.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
        create.restype = w.HANDLE
        handle = create(str(photo), 0xc0000000, 7, None, 3, 0, None)
        if handle == w.HANDLE(-1).value:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            fd = msvcrt.open_osfhandle(handle, os.O_RDWR | os.O_BINARY)
        except BaseException:
            kernel.CloseHandle(w.HANDLE(handle))
            raise
        file = os.fdopen(fd, 'r+b', buffering=0)
    else:
        file = photo.open('r+b', buffering=0)
    with file:
        yield file


class KeepPeer(ClockPeer):
    expected_photos = ((FILENAME, ORIGINAL), (FILENAME, REPLACEMENT))

    def do_PUT(self):
        if self.server.refuse_assignment and self.path == f'/api/albums/{ALBUM_ID}/assets':
            assert self.headers.get('x-api-key') == self.server.key
            body = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            assert body['ids'] == [REPLACEMENT_ID] and REPLACEMENT_ID in self.server.assets
            self.server.refused.append(REPLACEMENT_ID)
            return self.respond(503, {})
        return super().request()


def keep_after_upload(argv, env, database, photo, peer, snapshot, case):
    """Disable deletion after the first blocked cleanup and reopen the same mapping."""
    edited = case in ('edited', 'refused')
    saved = identity(photo)
    old, = snapshot['sync_entries']
    stamp = clock(snapshot)
    draft = invoke(argv, env, 'describe')
    source, = draft['sources']
    assert source['deleteAfterUpload'] is True
    source['deleteAfterUpload'] = False
    if case == 'baseline':
        # A previous cleanup receipt cannot admit an unrelated photo that
        # was already present when the folder switched to uploadNew.
        original = photo.parent.parent/'previous.jpg'
        photo.rename(original)
        photo.write_bytes(REPLACEMENT)
        os.utime(photo, ns=(saved[2], saved[2]))
        replacement = identity(photo)
        assert replacement[:2] != saved[:2] and replacement[2:] == [saved[2], REPLACEMENT_ID]
        assert saved == identity(original)
        source['mode'] = 'uploadNew'
    invoke(argv, env, 'save', draft)
    selected, = invoke(argv, env, 'describe')['sources']
    assert selected['deleteAfterUpload'] is False and selected['mode'] == source['mode']
    if case == 'baseline':
        for _ in range(2):
            report = invoke(argv, env, 'scan')
            assert not any(report[k] for k in ('uploaded', 'downloaded', 'pending', 'failed')), (
                case, report['uploaded'], report['failed'])
            assert identity(photo) == replacement and identity(original) == saved
            assert report['lastSuccessfulSync'] == stamp and state(database) == snapshot
            assert [p['id'] for p in peer.posts] == peer.reads == peer.assignments == [ORIGINAL_ID]
            assert peer.members == set(peer.assets) == {ORIGINAL_ID} and not peer.unexpected
        return dict(case=case, mode='uploadNew', restoredMtime=True, independentFile=True,
                    localSha256=replacement[3], previousSha256=saved[3], quietRestart=True,
                    committedBeforeEdit=stamp, finalClock=clock(state(database)), originals=[ORIGINAL_ID])
    assert state(database) == snapshot and identity(photo) == saved
    if case == 'refused':
        peer.refuse_assignment = True
        denied = subprocess.run([*argv, 'scan'], env=env, stdin=subprocess.DEVNULL,
                                capture_output=True, timeout=40)
        report = json.loads(denied.stdout)
        assert denied.returncode == 1 and report['failed'] == 1 and not report['uploaded']
        assert report['lastSuccessfulSync'] == stamp and state(database) == snapshot
        assert identity(photo) == saved and peer.members == {ORIGINAL_ID}
        assert peer.refused == [REPLACEMENT_ID]
        peer.refuse_assignment = False
    report = invoke(argv, env, 'scan')
    assert report['uploaded'] == int(edited) and not report['failed'], (case, report['uploaded'], report['unchanged'])
    result = state(database)
    row, = result['sync_entries']
    expected = [ORIGINAL_ID, REPLACEMENT_ID] if edited else [ORIGINAL_ID]
    assert row['asset_id'] == saved[3] == expected[-1]
    for key in ('account_scope', 'source_path', 'relative_path', 'file_size', 'last_write_time_utc', 'album_name'):
        assert row[key] == old[key], key
    assert row['last_synchronized_at_utc'] == clock(result) == report['lastSuccessfulSync']
    if edited:
        assert clock(result) > stamp
    else:
        assert result == snapshot and report['unchanged'] == 1
    quiet = invoke(argv, env, 'scan')
    assert not any(quiet[k] for k in ('uploaded', 'downloaded', 'pending', 'failed'))
    assert quiet['lastSuccessfulSync'] == clock(result) and state(database) == result
    assert identity(photo) == saved and peer.reads == [ORIGINAL_ID]
    assert peer.assignments == expected and peer.members == set(peer.assets) == set(expected)
    assert [p['id'] for p in peer.posts] == expected + peer.refused
    statuses = [201] * len(expected) + [200] * len(peer.refused)
    assert [p['httpStatus'] for p in peer.posts] == statuses and not peer.unexpected
    assert peer.assets[ORIGINAL_ID][0] == ORIGINAL
    if edited:
        assert peer.assets[REPLACEMENT_ID][0] == REPLACEMENT
    return dict(case=case, retainedAfterClose=True, restoredMtime=True, quietRestart=True,
                committedBeforeEdit=stamp, finalClock=clock(result), asset=row['asset_id'],
                uploadStatuses=statuses, refusedAssignments=peer.refused, originals=expected)


def run(worker, root, control=False, live=False, keep=None):
    assert int(control) + int(live) + int(keep is not None) <= 1
    assert keep in (None, 'unchanged', 'edited', 'refused', 'baseline')
    root.mkdir(exist_ok=True)
    media, profile = root/'media', root/'profile'
    media.mkdir()
    photo = media/FILENAME
    database = profile/'active/sync-state.db'
    argv = [str(worker), '--profile', str(profile)]
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1')
    if os.name == 'posix':
        env.update(HOME=str(root), XDG_CONFIG_HOME=str(root/'config'), XDG_DATA_HOME=str(root/'data'))
    with running_peer(0, KEY, handler=KeepPeer) if keep else serve('unlocked') as peer:
        if keep:
            peer.refuse_assignment, peer.refused = False, []
            peer.release.set()
        invoke(argv, env, 'save', dict(invoke(argv, env, 'describe'),
               serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True,
               apiKey=KEY, batchIntervalSeconds=1, maxAttempts=1,
               sources=[dict(path=str(media), mode='uploadAll', albumName=ALBUM,
                             extensions=['.jpg'], deleteAfterUpload=True)]))
        held_seconds = 0
        with monitoring(argv, env) if live else nullcontext() as watcher:
            if live:
                proc, stream = watcher
                initial = wait_report(stream, lambda r: r['pending'] == r['failed'] == 0)
                assert initial['nativeWatchSources'] == 1 and not initial['nativeWatchWarnings']
            photo.write_bytes(ORIGINAL)
            with shared_writer(photo) as writer:
                before = os.fstat(writer.fileno())
                if live:
                    report = wait_report(stream, lambda r: r['failed'] == 1)
                else:
                    first = subprocess.run([*argv, 'scan'], env=env, stdin=subprocess.DEVNULL,
                                           capture_output=True, timeout=40)
                    assert first.returncode == int(not control), first.returncode
                    report = json.loads(first.stdout)
                assert report['uploaded'] == 1 and report['failed'] == int(not control)
                assert peer.members == {ORIGINAL_ID} and peer.reads == [ORIGINAL_ID]
                snapshot = state(database)
                stamp = clock(snapshot)
                assert stamp and report['lastSuccessfulSync'] == stamp
                if control:
                    assert not snapshot['sync_entries']
                else:
                    row, = snapshot['sync_entries']
                    assert row['asset_id'] == ORIGINAL_ID and row['album_name'] == ALBUM
                    assert row['last_synchronized_at_utc'] == stamp
                    assert os.path.samestat(photo.stat(), os.fstat(writer.fileno()))
                if live:
                    # Span two five-second retries. Do not send the original
                    # repeatedly while an unchanged busy file cannot be removed.
                    start = time.monotonic()
                    while time.monotonic() - start < 11:
                        event = wait_report(stream, lambda r: True, timeout=8)
                        assert event['failed'] == 1 and not event['uploaded']
                        assert event['lastSuccessfulSync'] == stamp
                    held_seconds = time.monotonic() - start
                    assert state(database) == snapshot and len(peer.posts) == len(peer.reads) == 1
                assert len(REPLACEMENT) == len(ORIGINAL) and REPLACEMENT != ORIGINAL
                content = ORIGINAL if keep in ('unchanged', 'baseline') else REPLACEMENT
                writer.seek(0)
                assert writer.write(content) == len(content)
                os.fsync(writer.fileno())
                writer.seek(0)
                assert writer.read() == content
                links = os.fstat(writer.fileno()).st_nlink
            retained = photo.exists()
            assert retained == (not control)
            if retained:
                os.utime(photo, ns=(before.st_atime_ns, before.st_mtime_ns))
                after = photo.stat()
                assert os.path.samestat(after, before) and after.st_mtime_ns == before.st_mtime_ns
                assert photo.read_bytes() == content
                if keep:
                    return keep_after_upload(argv, env, database, photo, peer, snapshot, keep)
                if live:
                    retry = wait_report(stream, lambda r: r['uploaded'] == 1 and not r['failed']
                                        and not photo.exists(), timeout=40)
                    assert proc.poll() is None and stop(proc) == 0
                else:
                    retry = invoke(argv, env, 'scan')
                assert retry['uploaded'] == 1 and not retry['failed'] and not photo.exists()
                assert retry['lastSuccessfulSync'] == clock(state(database)) > stamp
        last = invoke(argv, env, 'scan')
        assert not any(last[k] for k in ('uploaded','downloaded','pending','failed'))
        assert not state(database)['sync_entries']
        ids = [ORIGINAL_ID] if control else [ORIGINAL_ID, REPLACEMENT_ID]
        assert [p['id'] for p in peer.posts] == peer.reads == peer.assignments == ids
        assert peer.members == set(ids) and not peer.unexpected
        return dict(control=control, linksBeforeClose=links, retainedAfterClose=retained,
                    committedBeforeEdit=stamp, originals=ids, quietRestart=True,
                    live=live, secondsHeldAfterUpload=held_seconds, restoredMtime=retained)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--control', action='store_true')
    modes.add_argument('--live', action='store_true')
    modes.add_argument('--keep-after-upload', action='store_true',
                       help='turn off deletion and check unchanged bytes, edits, a refused assignment and an uploadNew baseline')
    args = parser.parse_args()
    if not __debug__ or (os.name == 'posix' and {n for _, n in socket.if_nameindex()} != {'lo'}):
        parser.error('Use the private loopback-only namespace and keep assertions enabled')
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory() as tmp:
        if args.keep_after_upload:
            result = dict(cases=[run(worker, Path(tmp)/case, keep=case)
                                 for case in ('unchanged', 'edited', 'refused', 'baseline')])
        else:
            result = run(worker, Path(tmp), args.control, args.live)
    with worker.open('rb') as binary:
        result['workerSha256'] = hashlib.file_digest(binary, 'sha256').hexdigest()
    print(json.dumps(result, indent=2))

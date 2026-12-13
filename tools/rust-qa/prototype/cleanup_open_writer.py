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


def run(worker, root, control=False, live=False):
    assert not (control and live)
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
    with serve('unlocked') as peer:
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
                writer.seek(0)
                assert writer.write(REPLACEMENT) == len(REPLACEMENT)
                os.fsync(writer.fileno())
                writer.seek(0)
                assert writer.read() == REPLACEMENT
                links = os.fstat(writer.fileno()).st_nlink
            retained = photo.exists()
            assert retained == (not control)
            if retained:
                os.utime(photo, ns=(before.st_atime_ns, before.st_mtime_ns))
                after = photo.stat()
                assert os.path.samestat(after, before) and after.st_mtime_ns == before.st_mtime_ns
                assert photo.read_bytes() == REPLACEMENT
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
    args = parser.parse_args()
    if not __debug__ or (os.name == 'posix' and {n for _, n in socket.if_nameindex()} != {'lo'}):
        parser.error('Use the private loopback-only namespace and keep assertions enabled')
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory() as tmp:
        result = run(worker, Path(tmp), args.control, args.live)
    with worker.open('rb') as binary:
        result['workerSha256'] = hashlib.file_digest(binary, 'sha256').hexdigest()
    print(json.dumps(result, indent=2))

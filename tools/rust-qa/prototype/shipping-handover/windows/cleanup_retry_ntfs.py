"""Temporarily prevent unlink of an accepted photo on the isolated Windows NTFS volume."""
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
import ctypes
from ctypes import wintypes
import os
from pathlib import Path
import runpy
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


@contextmanager
def deny_delete(photo):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    open_file = kernel.CreateFileW
    open_file.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                          wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    open_file.restype = wintypes.HANDLE
    close = kernel.CloseHandle
    close.argtypes = [wintypes.HANDLE]
    close.restype = wintypes.BOOL
    generic_read, share_read_write, open_existing = 0x80000000, 0x01 | 0x02, 3
    handle = open_file(str(photo), generic_read, share_read_write, None, open_existing, 0, None)
    if handle in (None, ctypes.c_void_p(-1).value):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        yield
    finally:
        if not close(handle):
            raise ctypes.WinError(ctypes.get_last_error())


def overview(worker, work):
    from accepted_clock import ALBUM, FILENAME, KEY, ORIGINAL, digest, identity, invoke, state
    from cleanup_retry import clock, serve

    profile, folder = work / 'overview-profile', work / 'overview-inbox'
    folder.mkdir()
    photo = folder / FILENAME
    database = profile / 'active/sync-state.db'
    ready, observed, recovered = (work / name for name in ('watching', 'refused', 'recovered'))
    gui = worker.with_name('immich-folder-watch.exe')
    env = dict(os.environ, IFW_EDITOR_PROFILE=str(profile), IFW_EDITOR_EXE=str(gui), IFW_PHOTO=str(photo),
               IFW_READY=str(ready), IFW_OBSERVED=str(observed), IFW_RECOVERED=str(recovered))
    controls = runpy.run_path(str(HERE / 'windows_editor.py'))['EDITOR_HOST']
    script = controls + (HERE / 'launch_controls.ps1').read_text('ascii') + (HERE / 'cleanup_retry_overview.ps1').read_text('ascii')
    argv = [str(worker), '--profile', str(profile)]
    with serve('restore') as peer, ThreadPoolExecutor(1) as pool:
        draft = invoke(argv, env, 'describe')
        invoke(argv, env, 'save', dict(draft, serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
               allowInsecureHttp=True, apiKey=KEY, batchIntervalSeconds=1, maxAttempts=1,
               localization=dict(draft['localization'], language='en'),
               sources=[dict(path=str(folder), albumName=ALBUM, mode='uploadAll', extensions=['.jpg'], deleteAfterUpload=True)]))
        run = runpy.run_path(str(HERE / 'windows_guest.py'))['run_ps']
        desktop = pool.submit(run, script, env=env, timeout=100)

        def wait_until(condition, name):
            end = time.monotonic() + 40
            while time.monotonic() < end:
                if desktop.done():
                    raise RuntimeError(f'Editor exited before {name}: {desktop.result()}')
                if condition():
                    return
                time.sleep(.04)
            raise TimeoutError(name)

        wait_until(ready.is_file, 'the first watcher')
        photo.write_bytes(ORIGINAL)
        first_id = identity(photo)
        reached, release = peer.barriers['first-original']
        try:
            wait_until(reached.is_set, 'verification of the accepted original')
            with deny_delete(photo):
                release.set()
                wait_until(observed.is_file, 'the native sharing violation in Overview')
                first = state(database)
                assert identity(photo) == first_id and first['sync_entries'][0]['asset_id'] == digest(ORIGINAL)
        finally:
            release.set()
        wait_until(lambda: not photo.exists() and not state(database)['sync_entries'], 'local cleanup')
        final = state(database)
        stamp = clock(final)
        assert stamp > clock(first)
        pending = recovered.with_suffix('.tmp')
        pending.write_text(stamp, encoding='ascii')
        pending.rename(recovered)
        result = desktop.result(timeout=30)
        assert result['fileError'].startswith(str(photo) + ': ') and 'os error 32' in result['fileError']
        assert result['initialClock'] == 'Last successful sync: ' + clock(first)
        assert result['finalClock'] == 'Last successful sync: ' + stamp
        assert result['activeErrors'] == result['quit'] == 0
        assert [p['httpStatus'] for p in peer.posts] == [201, 200]
        assert peer.members == {digest(ORIGINAL)} and peer.assets[digest(ORIGINAL)][0] == ORIGINAL
        return dict(**result, pending=first, final=final, posts=peer.posts)


def guest_trial(worker, work, mode, cleanup_albums=None):
    from cleanup_retry import run_trial
    import cleanup_retry_connection

    if cleanup_albums:
        from overlap_cleanup_albums import trial
        album_result = trial(worker, work / 'overlapping-albums', old=cleanup_albums == 'old')
        if mode is None:
            return dict(overlappingAlbums=album_result)
    expected = 'recover' if mode == 'fixed' else 'stuck-control'
    cases = [('restore', 'uploadAll')] if mode == 'control' else [
        ('unlocked', 'uploadAll'), ('restore', 'uploadAll'), ('replace-during-verification', 'uploadAll'),
        ('identical-replacement', 'uploadAll'), ('restore', 'uploadNew'),
    ]
    evidence = {}
    for case, source_mode in cases:
        name = f'{source_mode}-{case}'
        evidence[name] = run_trial(worker, work / name, deny_delete=deny_delete, case=case,
                                   expected=expected, mode=source_mode)
    resumed = work / 'reopened-inbox'
    resumed.mkdir()
    with cleanup_retry_connection.serving() as peer:
        interrupted = cleanup_retry_connection.trial(worker, resumed, peer, old=mode == 'control',
                                                     deny_delete=deny_delete)
    report = dict(cleanupRetry=mode, hold='GENERIC_READ with FILE_SHARE_READ | FILE_SHARE_WRITE',
                  cases=evidence, refusedOriginalAtRestart=interrupted)
    if cleanup_albums:
        report['overlappingAlbums'] = album_result
    if mode == 'fixed':
        report['overview'] = overview(worker, work)
    return report

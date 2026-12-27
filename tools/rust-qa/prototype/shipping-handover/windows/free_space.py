"""Check the ordinary Windows download watcher below and above its 1 GiB reserve."""
import argparse
from contextlib import contextmanager
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
QA = HERE if (HERE / 'windows_editor.py').is_file() else HERE.parents[1]
sys.path.insert(0, str(QA))
import download_free_space as fixture
import windows_editor
import windows_guest
from windows_delete_name import StandardInfo

MIB = 1 << 20


def capacity(root):
    free, size, total_free = (ctypes.c_ulonglong() for _ in range(3))
    ok = ctypes.windll.kernel32.GetDiskFreeSpaceExW(str(root), ctypes.byref(free), ctypes.byref(size), ctypes.byref(total_free))
    if not ok:
        raise ctypes.WinError()
    return dict(available=free.value, total=size.value, allFree=total_free.value)


def locate(marker):
    system = Path(os.environ['SystemRoot']).anchor.casefold()
    limit = time.monotonic() + 40
    while time.monotonic() < limit:
        drives = ctypes.windll.kernel32.GetLogicalDrives()
        for i in range(26):
            root = Path(chr(ord('A') + i) + ':\\')
            if not drives & (1 << i) or str(root).casefold() == system:
                continue
            kind = ctypes.windll.kernel32.GetDriveTypeW(str(root))
            if kind not in (2, 3):
                continue
            label, fs = ctypes.create_unicode_buffer(50), ctypes.create_unicode_buffer(50)
            serial = ctypes.c_uint32()
            if not ctypes.windll.kernel32.GetVolumeInformationW(str(root), label, len(label), ctypes.byref(serial),
                                                                 None, None, fs, len(fs)):
                continue
            if label.value != 'IFWRESERVE' or fs.value != 'NTFS':
                continue
            mark = root / 'ifw-space-volume.json'
            if not mark.is_file() or hashlib.sha256(mark.read_bytes()).hexdigest() != marker['markerSha256']:
                continue
            assert json.loads(mark.read_bytes())['token'] == marker['token']
            size = capacity(root)['total']
            assert marker['diskBytes'] == 1152*MIB and 1100*MIB < size <= marker['partitionBytes']
            return root, dict(root=str(root), driveType=kind, label=label.value, filesystem=fs.value,
                              serial=serial.value, totalBytes=size)
        time.sleep(.5)
    raise RuntimeError('The separately marked disposable NTFS volume did not receive a drive letter')


def fill(root, area):
    import msvcrt

    assert area.parent == root and area.is_dir() and not area.is_symlink()
    target = area / 'reserve-test-filler.bin'
    before = capacity(root)
    amount = before['available'] - fixture.RESERVE + 8*MIB
    assert 8*MIB < amount <= 176*MIB, before
    block = bytes(range(256)) * 4096
    with target.open('xb') as stream:
        remaining = amount
        while remaining:
            written = stream.write(block[:min(len(block), remaining)])
            remaining -= written
        stream.flush()
        os.fsync(stream.fileno())
        query = ctypes.WinDLL('kernel32', use_last_error=True).GetFileInformationByHandleEx
        query.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
        info = StandardInfo()
        if not query(msvcrt.get_osfhandle(stream.fileno()), 1, ctypes.byref(info), ctypes.sizeof(info)):
            raise ctypes.WinError(ctypes.get_last_error())
        assert info.size == amount and not info.directory
    stats = target.stat()
    assert stats.st_size == amount and not stats.st_file_attributes & (0x200 | 0x800)
    low_space = capacity(root)
    assert info.allocation >= amount and 0 < low_space['available'] < fixture.RESERVE
    return target, dict(initial=before, below=low_space, fillerBytes=amount, allocatedBytes=info.allocation)


@contextmanager
def synchronized_peer():
    with fixture.serve() as peer:
        arm, waiting, release = (threading.Event() for _ in range(3))
        origin = time.monotonic()
        peer.original_response_seconds = []
        class Peer(peer.RequestHandlerClass):
            def reply(self, status, value):
                original = self.path == '/api/assets/' + fixture.ASSET + '/original'
                if original and arm.is_set():
                    waiting.set()
                    if not release.wait(45):
                        raise TimeoutError('The fixture did not release its pending original response')
                if original:
                    peer.original_response_seconds.append(time.monotonic() - origin)
                return super().reply(status, value)
        peer.RequestHandlerClass = Peer
        try:
            yield peer, arm, waiting, release
        finally:
            release.set()


def completed_failure(database, media):
    end = time.monotonic() + 15
    staging = re.compile(r'\.ifw-internal-[0-9a-f]{32}/payload')
    while True:
        try:
            snapshot = fixture.snapshot(database, media)
        except (FileNotFoundError, PermissionError) as error:
            if not error.filename or not staging.fullmatch(Path(error.filename).relative_to(media).as_posix()):
                raise
        else:
            if not snapshot['files']:
                fixture.verify_empty(snapshot)
                return snapshot
            assert not snapshot['mappings'] and not snapshot['clocks']
            assert all(staging.fullmatch(name) and f['length'] == 0 for name, f in snapshot['files'].items()), snapshot
        # A new attempt reserves its private payload before the response headers arrive.
        if time.monotonic() >= end:
            raise TimeoutError('No completed failure with an empty staging directory')
        time.sleep(.025)


@contextmanager
def desktop(gui, profile, expected, language, previous):
    body = windows_editor.EDITOR_INPUT + (HERE / 'launch_controls.ps1').read_text('ascii') + (HERE / 'missing_album.ps1').read_text('ascii')
    with subprocess.Popen([gui, '--profile', profile], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as app:
        def ui(mode, report=''):
            env = dict(os.environ, IFW_EDITOR_EXE=str(gui), IFW_EDITOR_PROFILE=str(profile), IFW_EDITOR_PID=str(app.pid),
                       IFW_ALBUM_EXPECT=mode, IFW_ALBUM_TITLE=expected, IFW_ALBUM_REPORT=report,
                       IFW_ALBUM_LANGUAGE=language, IFW_ALBUM_PREVIOUS=str(int(previous)))
            return windows_guest.run_ps(body, env=env, timeout=85)
        try:
            yield ui
            assert ui('quit')['exit'] == app.wait(timeout=15) == 0
        finally:
            if app.poll() is None:
                app.kill()
                app.wait(timeout=15)


def trial(gui, worker, area, marker, language, old):
    windows_guest.preflight()
    root, volume = locate(marker)
    # Only this newly created directory on the volume with the authenticated marker may receive filler.
    with tempfile.TemporaryDirectory(prefix='ifw-reserve-', dir=root) as temp:
        scratch = Path(temp)
        media = scratch / 'Pictures'
        media.mkdir()
        filler, space = fill(root, scratch)
        with synchronized_peer() as (peer, arm, waiting, release):
            fixture.prepare(worker, area, media, peer, language=language)
            profile = area / 'profile'
            database = profile / 'active/sync-state.db'
            config = (profile / 'active/config.yaml').read_bytes()
            message = fixture.OLD if old else (fixture.GERMAN if language == 'de' else fixture.ENGLISH_GUIDANCE)
            expected = f'{media / fixture.NAME}: {message}'
            with desktop(gui, profile, expected, language, old) as observe:
                warning = observe('hint')
                assert warning['hint'] == expected and warning['counts']['failed'] == 1, warning
                refused = completed_failure(database, media)
                # Gate the next allowed body across the capacity change.
                arm.set()
                if old:
                    assert waiting.wait(40), 'The previous watcher did not repeat the refused download'
                rejected = list(peer.bodies)
                original_sha = hashlib.sha256(fixture.DATA).hexdigest()
                assert rejected and all(r['status'] == 200 and r['length'] == len(fixture.DATA) and r['sha256'] == original_sha for r in rejected)
                filler.unlink()
                space['restored'] = capacity(root)
                assert space['restored']['available'] > fixture.RESERVE + len(fixture.DATA)
                assert waiting.wait(45), 'The running watcher did not resume after space became available'
                arm.clear()
                release.set()
                healthy = observe('quiet')
                assert all(healthy[k] == warning[k] for k in ('window', 'editorPid', 'watcherPid'))
                assert (media/fixture.NAME).read_bytes() == fixture.DATA
                recovered = fixture.snapshot(database, media)
                fixture.verify_saved(recovered)
                received = list(peer.bodies)
                assert len(received) == len(rejected) + 1 and all(r == rejected[0] for r in received)
            reads = len(peer.events)
            with desktop(gui, profile, expected, language, old) as observe:
                restarted = observe('quiet', '1 unchanged')
                assert restarted['watcherPid'] != healthy['watcherPid'] and restarted['editorPid'] != healthy['editorPid']
            assert len(peer.events) > reads and list(peer.bodies) == received and not peer.mutations
            assert fixture.snapshot(database, media) == recovered and (profile / 'active/config.yaml').read_bytes() == config
            assert len(peer.original_response_seconds) == len(received)
            return dict(old=old, language=language, volume=volume, space=space, warning=warning, healthy=healthy,
                        restarted=restarted, refused=refused, recovered=recovered, refusedBodies=rejected, bodies=received,
                        originalResponseSeconds=peer.original_response_seconds)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('desktop', type=Path)
    parser.add_argument('marker', type=Path, help='Host receipt for the separate synthetic NTFS volume')
    parser.add_argument('--previous', action='store_true')
    parser.add_argument('--language', choices=['en', 'de'], default='en')
    args = parser.parse_args()
    gui = args.desktop.resolve(strict=True)
    worker = gui.with_name('immich-folder-watch-worker.exe').resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='ifw-reserve-profile-') as name:
        print(json.dumps(trial(gui, worker, Path(name), json.loads(args.marker.read_bytes()),
                               args.language, args.previous), indent=2))

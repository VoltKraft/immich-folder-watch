"""Compare the released Windows MSI worker with the worker inside a portable x64 ZIP on private NTFS files.

Pass the same --shipping and --observer directories as upload_order.py. With
--check-inputs, verify the binaries on the host without running either worker.

From the copied test directory on Windows x64, run
python.exe -IB upload_new_ntfs.py CANDIDATE.zip --shipping . --observer . --output ntfs-results.json

The MSI worker establishes which of the in-place write, read-only attribute
change, same-time update, read, writable open/close and external hard-link
removal actually produce uploads. The ZIP worker repeats those operations in
its own profile on the same NTFS volume. Each peer checks the multipart bytes.
"""
import argparse
from collections import Counter
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import stat
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
QA = HERE if (HERE / 'overlapping_uploads.py').is_file() else HERE.parents[1]
sys.path.insert(0, str(QA))
sys.path.insert(0, str(HERE))
import overlapping_uploads as shared
from upload_new_replacement import settled
from upload_order import shipping_command
from upload_queue_order import state, wait, worker_session

STAMP = 1_720_000_000_000_000_000
BEFORE = {'edited.jpg': b'AAAA', 'readonly.jpg': b'MODE', 'utime.jpg': b'TIME', 'read.jpg': b'READ',
          'opened-rw.jpg': b'OPEN', 'untouched.jpg': b'STAY', 'external-unlink.jpg': b'LINK'}
ORIGINALS = {**BEFORE, 'edited.jpg': b'BBBB', 'arrival.jpg': b'NEW1',
             'after-events.jpg': b'NEW2', 'after-restart.jpg': b'NEW3'}


def portable(archive, directory):
    prefix = 'immich-folder-watch-windows-x64/'
    name = 'immich-folder-watch-worker.exe'
    with zipfile.ZipFile(archive) as source:
        manifest = source.read(prefix + 'SHA256SUMS').decode('utf-8').splitlines()
        verified = {}
        for leaf in ('REVISION.txt', name):
            assert source.namelist().count(prefix + leaf) == 1
            body = source.read(prefix + leaf)
            digest = hashlib.sha256(body).hexdigest()
            assert manifest.count(f'{digest}  {leaf}') == 1
            verified[leaf] = body
        revision = verified['REVISION.txt'].decode('ascii').strip()
        assert re.fullmatch('[0-9a-f]{40}', revision)
        worker = directory / name
        worker.write_bytes(verified[name])
    return worker, dict(zipSha256=shared.digest(archive), revision=revision, workerSha256=shared.digest(worker))


def require_local_ntfs(root):
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    volume = ctypes.create_unicode_buffer(32768)
    name = ctypes.create_unicode_buffer(64)
    if not kernel.GetVolumePathNameW(str(root), volume, len(volume)):
        raise ctypes.WinError(ctypes.get_last_error())
    if not kernel.GetVolumeInformationW(volume.value, None, 0, None, None, None, name, len(name)):
        raise ctypes.WinError(ctypes.get_last_error())
    if name.value != 'NTFS' or kernel.GetDriveTypeW(volume.value) != 3:
        raise RuntimeError('The temporary test directory must be on a local fixed NTFS volume')


def identity(file):
    s = file.stat()
    return dict(volume=s.st_dev, file=s.st_ino, size=s.st_size, mtimeNs=s.st_mtime_ns)


def edit_at_original_mtime(file):
    # Disable the automatic write-time change on our one synthetic NTFS handle.
    # This keeps a concurrent metadata scan from seeing an intermediate timestamp.
    import msvcrt
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    stamp = wintypes.FILETIME(0xffffffff, 0xffffffff)
    with file.open('r+b', buffering=0) as writer:
        handle = wintypes.HANDLE(msvcrt.get_osfhandle(writer.fileno()))
        original = wintypes.FILETIME()
        if not kernel.GetFileTime(handle, None, None, ctypes.byref(original)):
            raise ctypes.WinError(ctypes.get_last_error())
        if not kernel.SetFileTime(handle, None, None, ctypes.byref(stamp)):
            raise ctypes.WinError(ctypes.get_last_error())
        assert writer.write(ORIGINALS[file.name]) == len(BEFORE[file.name])
        os.fsync(writer.fileno())
        if not kernel.SetFileTime(handle, None, None, ctypes.byref(original)):
            raise ctypes.WinError(ctypes.get_last_error())


def case(worker, root, shipping=None):
    root.mkdir()
    media = root / 'Pictures'
    media.mkdir()
    profile = root / 'profile'
    db = root / 'shipping.db' if shipping else profile / 'active/sync-state.db'
    command = ([*shipping, profile / 'active/config.yaml', db, '--observe-queue']
               if shipping else [worker, '--profile', profile, 'watch'])
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    for name, body in BEFORE.items():
        path = media / name
        path.write_bytes(body)
        os.utime(path, ns=(STAMP, STAMP))
    alias = root / 'outside-link.jpg'
    os.link(media / 'external-unlink.jpg', alias)
    before = {name: identity(media / name) for name in BEFORE}
    assert all(item['file'] and item['mtimeNs'] == STAMP for item in before.values())
    assert alias.stat().st_nlink == 2

    def baseline(observe, count):
        report = wait(lambda lines: settled(lines, count, bool(shipping)), observe, 'settled native watcher', timeout=35)
        if shipping:
            assert any('Polling watcher registered for ' in line for line in observe())
        else:
            assert (report['nativeWatchSources'], report['periodicOnlySources']) == (1, 0)

    def committed(observe, name):
        wait(lambda _: any(row[1] == name for row in state(db)[0]), observe, f'committed {name}', timeout=35)

    with shared.serving(desktop_checks=True) as peer:
        peer.originals = ORIGINALS
        settings = dict(shared.call(worker, profile, 'describe'), serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                        apiKey=shared.KEY, allowInsecureHttp=True, maxBatchSize=1, batchIntervalSeconds=1,
                        sources=[dict(path=str(media), mode='uploadNew', includeSubdirectories=False, extensions=['.jpg'])])
        shared.call(worker, profile, 'save', settings)
        readonly = media / 'readonly.jpg'
        try:
            with worker_session(command, root, env, bool(shipping)) as observe:
                baseline(observe, len(BEFORE))
                assert not state(db)[0] and not peer.posts
                edit_at_original_mtime(media / 'edited.jpg')
                readonly.chmod(stat.S_IREAD)
                assert readonly.stat().st_file_attributes & stat.FILE_ATTRIBUTE_READONLY
                os.utime(media / 'utime.jpg', ns=(STAMP, STAMP))
                assert (media / 'read.jpg').read_bytes() == BEFORE['read.jpg']
                with (media / 'opened-rw.jpg').open('r+b'):
                    pass
                alias.unlink()
                assert (media / 'external-unlink.jpg').stat().st_nlink == 1
                assert {name: identity(media / name) for name in BEFORE} == before
                for name in ('arrival.jpg', 'after-events.jpg'):
                    (media / name).write_bytes(ORIGINALS[name])
                    committed(observe, name)
            rows, clocks = state(db)
            first = list(peer.posts)
            assert not peer.unexpected and len(first) == len(set(first))
            assert {'arrival.jpg', 'after-events.jpg'} <= set(first)
            assert 'untouched.jpg' not in first
            assert {(r[1], r[2]) for r in rows} == {(name, 'id-' + name) for name in first}
            with worker_session(command, root, env, bool(shipping)) as observe:
                baseline(observe, len(BEFORE) + 2)
                assert state(db) == (rows, clocks) and peer.posts == first
                name = 'after-restart.jpg'
                (media / name).write_bytes(ORIGINALS[name])
                committed(observe, name)
            final, final_clock = state(db)
            assert Counter(peer.posts) == Counter([*first, name]) and not peer.unexpected
            assert [r for r in final if r[1] != name] == rows
            assert all((media / key).read_bytes() == body for key, body in ORIGINALS.items())
            return dict(admitted=sorted(first), editedOriginalAdmitted='edited.jpg' in first,
                        baselineIdentities=before, originalSha256={name: shared.digest(media / name) for name in ORIGINALS},
                        uploaded=peer.posts, committedBeforeRestart=rows,
                        beforeClock=clocks, finalRows=final, finalClock=final_clock, repeatedUploads=0)
        finally:
            readonly.chmod(stat.S_IREAD | stat.S_IWRITE)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path, help='ordinary portable Windows x64 ZIP')
    parser.add_argument('--shipping', type=Path, required=True, help='authenticated MSI worker and .NET runtime inputs')
    parser.add_argument('--observer', type=Path, required=True, help='queue observer prepared by upload_order.py')
    parser.add_argument('--check-inputs', action='store_true', help='verify inputs only on any host')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if not args.check_inputs and (sys.platform != 'win32' or platform.machine().upper() != 'AMD64'):
        parser.error('Run the trial in a Windows x64 guest, or use --check-inputs.')
    with tempfile.TemporaryDirectory(prefix='ifw-ntfs-upload-new-') as name:
        area = Path(name)
        worker, package = portable(args.archive.resolve(strict=True), area)
        with shipping_command(args.shipping.resolve(strict=True), args.observer.resolve(strict=True), area) as (command, inputs):
            result = dict(portable=package, msiInputs=inputs, inputsOnly=args.check_inputs)
            if not args.check_inputs:
                require_local_ntfs(area)
                result['shipping'] = case(worker, area / 'shipping-case', command)
                result['rust'] = case(worker, area / 'rust-case')
                result['sameAdmissions'] = result['shipping']['admitted'] == result['rust']['admitted']
        text = json.dumps(result, indent=2) + '\n'
        if args.output:
            args.output.write_text(text, encoding='utf-8')
        else:
            print(text, end='')
        if result.get('sameAdmissions') is False:
            raise SystemExit('The Windows workers admitted different files; see the native receipt.')


if __name__ == '__main__':
    main()

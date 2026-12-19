"""Rescan an unchanged NTFS download with every byte locked against ordinary reads."""
import argparse
from contextlib import closing, contextmanager
import ctypes
from ctypes import wintypes
from hashlib import file_digest, sha256
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import threading
import traceback


HERE = Path(__file__).resolve().parent
MODE = 'ntfs-unchanged'
GUI, WORKER = 'immich-folder-watch.exe', 'immich-folder-watch-worker.exe'
WORK = Path('C:/ifw-ui')
PHOTO = bytes(range(256)) * 32768
COUNTS = ('uploaded', 'downloaded', 'unchanged', 'pending', 'failed')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def check_package(revision, package, entries):
    runpy.run_path(str(HERE/'candidate_pair.py'))['check_package'](revision, package, entries)


def stage(job):
    clock = runpy.run_path(str(HERE/'clock_notifications.py'))
    files = {'ntfs_unchanged.py': Path(__file__).read_bytes(),
             'sync_flow.py': (HERE.parents[1]/'prototype/sync_flow.py').read_bytes(),
             'windows_guest.py': next(data for name, data in clock['observer_sources']() if name == 'windows_guest.py')}
    for name, data in files.items():
        with (job/name).open('xb') as stream:
            stream.write(data)
    return {name: sha256(data).hexdigest() for name, data in files.items()}


def digest(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def verify(inputs, desktop, result):
    pair = {name: inputs['files']['app/'+name] for name in (GUI, WORKER)}
    check_package(inputs['revision'], inputs['packageSha256'], pair)
    require(inputs['trial'] == MODE and result['sourceRevision'] == inputs['revision']
            and result['packageSha256'] == inputs['packageSha256'] and result['sha256'] == pair
            and result['profilesRemoved'] is True and not result.get('error'), 'Incomplete metadata trial.')
    require(result['first'] == [0, 1, 0, 0, 0] and result['locked'] == result['released'] == [0, 0, 1, 0, 0]
            and result['originals'] == ['remote-id'] and result['mutations'] == 0,
            'Unexpected transfer or incomplete rescan.')
    require(result['before'] == result['during'] == result['after']
            and result['before']['fileId'] > 0 and result['before']['mtime'] > 0
            and result['before']['row'] == [1, 'remote.jpg', 'remote-id', 1, 0]
            and result['before']['size'] == result['lockedBytes'] == len(PHOTO)
            and result['controls'] == [33, 33] and result['digestBefore'] == result['digestAfter'] == sha256(PHOTO).hexdigest()
            and result['syncBefore'] == result['syncLocked'] == result['syncAfter'] and result['syncBefore'],
            'Changed mapping, bytes, clock or missing NTFS lock control.')


@contextmanager
def locked(path):
    # Share metadata and delete access. Only the data range is locked.
    api = ctypes.WinDLL('kernel32', use_last_error=True)
    handle, word = wintypes.HANDLE, wintypes.DWORD
    create = api.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, word, word, ctypes.c_void_p, word, word, handle]
    create.restype = handle
    api.CloseHandle.argtypes = [handle]
    for f in (api.LockFile, api.UnlockFile):
        f.argtypes = [handle, word, word, word, word]
        f.restype = wintypes.BOOL
    fd = create(str(path), 0x80000000, 7, None, 3, 0, None)
    if fd == handle(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    extent = (fd, 0, 0, len(PHOTO), 0)
    try:
        if not api.LockFile(*extent):
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            yield
        finally:
            require(api.UnlockFile(*extent), 'UnlockFile failed.')
    finally:
        require(api.CloseHandle(fd), 'CloseHandle failed.')


def refusal(path, offset):
    # Use a second file handle. The locking handle itself may read.
    import msvcrt
    read = ctypes.WinDLL('kernel32', use_last_error=True).ReadFile
    read.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    read.restype = wintypes.BOOL
    with path.open('rb', buffering=0) as other:
        other.seek(offset)
        data, count = ctypes.c_char(), wintypes.DWORD()
        if not read(msvcrt.get_osfhandle(other.fileno()), ctypes.byref(data), 1, ctypes.byref(count), None):
            code = ctypes.get_last_error()
            if code == 33:  # ERROR_LOCK_VIOLATION
                return code
            raise ctypes.WinError(code)
    raise RuntimeError('The control read succeeded under the byte lock.')


def trial(worker, area, peer, flow, report):
    profile, media = area/'profile', area/'media'
    media.mkdir()
    path = media/'remote.jpg'

    def call(action, payload=None):
        data = json.dumps(payload) if payload else None
        run = subprocess.run([worker, '--profile', profile, action], input=data, text=True,
                             capture_output=True, timeout=70, check=True, cwd=area)
        return json.loads(run.stdout)

    def state():
        with closing(sqlite3.connect(profile/'active/sync-state.db')) as db:
            row, = db.execute('SELECT rowid, relative_path, asset_id, direction, status FROM sync_entries')
        st = path.stat()
        return dict(fileId=st.st_ino, size=st.st_size, mtime=st.st_mtime_ns, row=list(row))

    def scan(name, clock):
        result = call('scan')
        report[name] = [result[k] for k in COUNTS]
        report[clock] = result['lastSuccessfulSync']

    call('save', dict(call('describe'), serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                      allowInsecureHttp=True, apiKey=flow['KEY'], batchIntervalSeconds=1,
                      sources=[dict(path=str(media), mode='sync', albumName='Summer', extensions=['.jpg'])]))
    scan('first', 'syncBefore')
    report.update(before=state(), digestBefore=digest(path))
    with locked(path):
        report.update(lockedBytes=len(PHOTO), controls=[refusal(path, 0)])
        scan('locked', 'syncLocked')
        report['controls'].append(refusal(path, len(PHOTO)-1))
        report['during'] = state()
    scan('released', 'syncAfter')
    report.update(after=state(), digestAfter=digest(path), originals=peer.originals,
                  mutations=sum(map(len, (peer.uploads, peer.trash, peer.creates, peer.renames, peer.removals))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    require(sys.platform == 'win32' and __debug__ and sys.flags.isolated and args.editor == WORK/'app'/GUI
            and args.output == WORK/'result-1.json' and not args.output.exists(), 'Expected a fresh console trial.')
    job = json.loads((HERE/'manifest.json').read_bytes())
    pair = {name: digest(args.editor.parent/name) for name in (GUI, WORKER)}
    require(job['mode'] == MODE and job['packageExecutables'] == pair
            and args.editor.with_name('REVISION.txt').read_text('ascii').strip() == job['sourceRevision'],
            'Unexpected guest input.')
    runpy.run_path(str(HERE/'windows_guest.py'))['preflight']()
    flow = runpy.run_path(str(HERE/'sync_flow.py'))
    report = dict(standardUser=True, architecture='AMD64', sourceRevision=job['sourceRevision'],
                  sha256=pair, packageSha256=job['packageSha256'])
    try:
        with tempfile.TemporaryDirectory(dir=WORK, prefix='unchanged-') as tmp, \
                ThreadingHTTPServer(('127.0.0.1', 0), flow['Peer']) as peer:
            peer.albums = {flow['COLLECTION']: 'Summer'}
            peer.assets = {'remote-id': dict(name='remote.jpg', bytes=PHOTO, album=flow['COLLECTION'], trashed=False)}
            peer.creates, peer.renames, peer.removals, peer.originals = [], [], [], []
            peer.trash, peer.details, peer.uploads, peer.broken = [], [], [], False
            thread = threading.Thread(target=peer.serve_forever, daemon=True)
            thread.start()
            try:
                trial(args.editor.with_name(WORKER), Path(tmp), peer, flow, report)
            finally:
                peer.shutdown()
                thread.join()
        report['profilesRemoved'] = not Path(tmp).exists()
    except Exception as error:
        report['error'] = dict(kind=type(error).__name__, winerror=getattr(error, 'winerror', None),
                               frames=[(Path(f.filename).name, f.lineno) for f in traceback.extract_tb(error.__traceback__)[-5:]])
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, allow_nan=False, separators=(',', ':'))


if __name__ == '__main__':
    main()

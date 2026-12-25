"""Exercise the installed WPF profile and the ordinary portable importer across MSI removal."""
from contextlib import closing, contextmanager
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess
import threading
import time
import zipfile


HERE = Path(__file__).resolve().parent
PROTO = HERE.parents[1]
DISC = PROTO.parents[2]
WINDOWS = runpy.run_path(str(PROTO / 'windows_guest.py'))
FIXTURE = runpy.run_path(str(PROTO / 'worker_flow.py'))
LOCAL = Path(os.environ['LOCALAPPDATA'])
SOURCE = LOCAL / 'Immich Folder Watch'
AREA = LOCAL / 'IFW-QA' / 'portable-import-test'
DEST = AREA / 'Rust profile'
MEDIA = AREA / 'Pictures'
WORKER = AREA / 'pair' / WINDOWS['WORKER']
APP = Path(r'C:\Program Files\Immich Folder Watch\bin\ImmichFolderWatch.exe')
WPF_HASH = 'b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675'
ORIGINAL = b'first original from the installed .NET desktop\n'
NEW = b'second original from the imported Rust profile\n'
TABLES = ('sync_entries', 'sync_account_status', 'sync_timestamp_repairs', 'owned_albums')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def invoke(profile, *action, payload=None, success=True):
    result = subprocess.run([WORKER, '--profile', profile, *action], input=json.dumps(payload) if payload else '',
                            capture_output=True, text=True, timeout=40)
    assert (result.returncode == 0) == success, (action, result.stderr[-1500:])
    assert FIXTURE['KEY'] not in result.stderr + result.stdout
    lines = [json.loads(line) for line in (result.stdout if success else result.stderr).splitlines()]
    return lines[0] if len(lines) == 1 else lines


def rows(profile, *, stopped):
    db = profile / 'sync-state.db'
    # Opening an ordinary read connection after WPF Quit can create a new WAL and SHM.
    bare = not any((profile / (db.name + suffix)).exists() for suffix in ('-wal', '-shm'))
    uri = db.as_uri() + ('?mode=ro&immutable=1' if stopped and bare else '?mode=ro')
    with closing(sqlite3.connect(uri, uri=True)) as cx:
        cx.row_factory = sqlite3.Row
        assert cx.execute('PRAGMA integrity_check').fetchone()[0] == 'ok'
        return {name: [dict(row) for row in cx.execute(f'SELECT rowid, * FROM {name} ORDER BY rowid')] for name in TABLES}


def fingerprints():
    return {p.name: [p.stat().st_ino, digest(p)] for p in SOURCE.iterdir()
            if p.name == 'config.yaml' or p.name.startswith('sync-state.db')}


@contextmanager
def peer(port, identifier, *, handler=None):
    with ThreadingHTTPServer(('127.0.0.1', port), handler or FIXTURE['Peer']) as server:
        server.uploads, server.rejected_key_requests = [], 0
        server.upload_receipt = {'id': identifier}
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def wpf_visit(server, expected, verified, *, fresh=False, after_start=None, retained=False):
    program = AREA/'retained-wpf'/APP.name if retained else APP
    assert digest(program) == WPF_HASH and (not retained or fresh)
    process = subprocess.Popen([program], cwd=program.parent)
    receipt = AREA / f'wpf-quit-{process.pid}.json'
    try:
        if after_start is not None:
            after_start(process)
        deadline = time.monotonic() + 55
        while time.monotonic() < deadline:
            if process.poll() is not None:
                raise RuntimeError(f'WPF exited before Quit, code {process.returncode}')
            if server.uploads == expected:
                try:
                    if verified():
                        break
                except sqlite3.OperationalError:
                    pass  # The first WPF start creates the database and schema.
            time.sleep(.25)
        else:
            raise TimeoutError(f'WPF did not reconcile the synthetic folder: {len(server.uploads)} uploads')
        time.sleep(6)
        assert server.uploads == expected and verified()
        from ctypes import byref, POINTER, WinDLL, WinError
        from ctypes.wintypes import FILETIME, HANDLE
        times = WinDLL('kernel32', use_last_error=True).GetProcessTimes
        times.argtypes = [HANDLE, *([POINTER(FILETIME)] * 4)]
        stamps = [FILETIME() for _ in range(4)]
        if not times(int(process._handle), *(byref(stamp) for stamp in stamps)):
            raise WinError()
        born = stamps[0].dwHighDateTime << 32 | stamps[0].dwLowDateTime
        quit_script = AREA / HERE.relative_to(DISC) / 'quit.ps1'
        completed = subprocess.run([AREA / 'powershell/pwsh.exe', '-NoProfile', '-NonInteractive', '-STA',
                                    '-ExecutionPolicy', 'RemoteSigned', '-File', quit_script,
                                    '-ProcessId', str(process.pid), '-Created', str(born), '-Evidence', receipt,
                                    *(['-FreshDesktop'] if fresh else []), *(['-RetainedAppHost'] if retained else [])],
                                   capture_output=True, text=True, timeout=50)
        if completed.returncode:
            raise RuntimeError(completed.stderr[-1800:])
        assert process.wait(timeout=35) == 0
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)
    result = json.loads(receipt.read_bytes())
    assert result['pid'] == process.pid and result['created'] == born
    return result


def seed(*, installed_worker=None, powershell_zip=None, extracted_powershell=None, pending_inbox=None):
    assert not SOURCE.exists() and digest(APP) == WPF_HASH
    if installed_worker is not None:
        AREA.parent.mkdir(exist_ok=True)
    AREA.mkdir()
    MEDIA.mkdir()
    (AREA / 'pair').mkdir()
    shutil.copyfile(installed_worker or DISC / WORKER.name, WORKER)
    if extracted_powershell is not None:
        extracted_powershell.rename(AREA / 'powershell')
    else:
        with zipfile.ZipFile(powershell_zip or DISC / 'powershell.zip') as archive:
            archive.extractall(AREA / 'powershell')
    for path in (HERE / 'quit.ps1', PROTO.parent / 'windows-msi-interop/reverse/quit-source.ps1',
                 DISC / 'packaging/windows/Test-InstalledUpgrade.ps1'):
        target = AREA / path.relative_to(DISC)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, target)
        assert digest(target) == digest(path)
    first = MEDIA / 'from-dotnet.jpg'
    first.write_bytes(ORIGINAL)
    with peer(0, 'old-wpf-asset') as server:
        setup = AREA / 'setup'
        draft = invoke(setup, 'describe')
        sources = [{'path': str(MEDIA), 'mode': 'uploadAll', 'extensions': ['.jpg']}]
        if pending_inbox is not None:
            pending_inbox.mkdir()
            sources.append({'path': str(pending_inbox), 'mode': 'uploadNew', 'extensions': ['.jpg']})
            draft.update(fileReadyTimeoutSeconds=3, maxAttempts=1, baseDelayMilliseconds=300)
        if installed_worker is not None:
            draft['logging'] = dict(draft['logging'], target='file', logDirectory=str(AREA / 'logs'), level='Information')
        saved = invoke(setup, 'save', payload=dict(draft, serverUrl=f'http://127.0.0.1:{server.server_port}/api',
                       allowInsecureHttp=True, apiKey=FIXTURE['KEY'], batchIntervalSeconds=1,
                       sources=sources))
        SOURCE.mkdir()
        shutil.copyfile(setup / 'active/config.yaml', SOURCE / 'config.yaml')
        assert not (SOURCE / 'sync-state.db').exists()
        def committed():
            return [r['asset_id'] for r in rows(SOURCE, stopped=False)['sync_entries']] == ['old-wpf-asset']
        session = wpf_visit(server, [ORIGINAL], committed, fresh=installed_worker is not None)
        before = rows(SOURCE, stopped=True)
        assert len(before['sync_account_status']) == 1 and len(before['sync_entries']) == 1
        results = dict(port=server.server_port, wpf=session, before=before, files=fingerprints(),
                       revision=saved['revision'], mediaIdentity=first.stat().st_ino, workerSha256=digest(WORKER))
        if installed_worker is not None:
            results['uploads'] = [hashlib.sha256(body).hexdigest() for body in server.uploads]
    (AREA / 'seed.json').write_text(json.dumps(results), encoding='utf-8')
    return results


def installed(state):
    assert digest(APP) == WPF_HASH and fingerprints() == state['files']
    rejection = invoke(DEST, 'import-legacy', SOURCE, success=False)
    assert 'MSI' in rejection['error'] and 'uninstall' in rejection['error']
    assert not DEST.exists() and fingerprints() == state['files']
    return {'rejected': rejection, 'sourceUntouched': True}


def unpack_package(pair=None):
    pair = WORKER.parent if pair is None else pair
    prefix = 'immich-folder-watch-windows-x64/'
    expected = {'LICENSE','README.md','REVISION.txt','SHA256SUMS','third-party-notices.zip',
                WINDOWS['GUI'],WINDOWS['WORKER'],'immich-folder-watch-compiler.json','immich-folder-watch-worker-compiler.json'}
    with zipfile.ZipFile(DISC / 'prototype.zip') as archive:
        assert len(archive.namelist()) == len(expected) and set(archive.namelist()) == {prefix + name for name in expected}
        hashes = dict(line.split('  ', 1)[::-1] for line in archive.read(prefix + 'SHA256SUMS').decode('ascii').splitlines())
        assert set(hashes) == expected - {'SHA256SUMS'}
        for name in sorted(expected):
            target = pair / name
            with archive.open(prefix + name) as source, target.open('wb' if name == WORKER.name else 'xb') as dest:
                shutil.copyfileobj(source, dest)
            if name in hashes:
                assert digest(target) == hashes[name]
    assert digest(pair / WORKER.name) == digest(DISC / WORKER.name)
    assert digest(pair / WINDOWS['GUI']) == digest(DISC / WINDOWS['GUI'])
    revision = json.loads((DISC/'manifest.json').read_bytes())['revision']
    assert (pair/'REVISION.txt').read_text().strip() == revision
    return {'sha256':digest(DISC / 'prototype.zip'), 'revision':revision, 'members':hashes}


def switched(state):
    assert not APP.exists() and fingerprints() == state['files'] and not DEST.exists()
    package = unpack_package()
    imported = invoke(DEST, 'import-legacy', SOURCE)
    assert imported['alreadyImported'] is False
    active = DEST / 'active'
    assert rows(active, stopped=True) == state['before']
    assert digest(active / 'config.yaml') == state['files']['config.yaml'][1]
    description = invoke(DEST, 'describe')
    assert description['revision'] == state['revision'] and description['hasApiKey']
    assert description['sources'][0]['path'] == str(MEDIA) and description['sources'][0]['mode'] == 'uploadAll'
    assert description['lastSuccessfulSync'] == state['before']['sync_account_status'][0]['last_successful_sync_utc']
    with peer(state['port'], 'new-rust-asset') as server:
        first = invoke(DEST, 'scan')
        assert first['unchanged'] == 1 and [first[k] for k in ('uploaded','downloaded','failed','pending')] == [0]*4
        assert not server.uploads
        (MEDIA / 'from-rust.jpg').write_bytes(NEW)
        second = invoke(DEST, 'scan')
        assert second['uploaded'] == second['unchanged'] == 1 and second['failed'] == 0
        third, sealed = invoke(DEST, 'scan', '--checkpoint')
        assert third['unchanged'] == 2 and not third['uploaded'] and not third['failed'] and server.uploads == [NEW]
        desktop = WINDOWS['observe_gui'](WORKER.with_name(WINDOWS['GUI']), DEST)
        assert server.uploads == [NEW]
    after = rows(active, stopped=True)
    repeated = invoke(DEST, 'import-legacy', SOURCE)
    assert repeated['alreadyImported'] and rows(active, stopped=True) == after
    alternate = AREA / 'unused duplicate'
    refused = invoke(alternate, 'import-legacy', SOURCE, success=False)
    assert 'handover already exists' in refused['error']
    assert not alternate.exists() and rows(active, stopped=True) == after
    shutil.copytree(DEST, alternate)
    copied = invoke(alternate, 'scan', success=False)
    assert 'handover' in copied['error'] and rows(active, stopped=True) == after
    assert len(after['sync_entries']) == 2 and after['sync_entries'][0] == state['before']['sync_entries'][0]
    assert (MEDIA / 'from-dotnet.jpg').stat().st_ino == state['mediaIdentity'] and (MEDIA / 'from-dotnet.jpg').read_bytes() == ORIGINAL
    assert fingerprints() == state['files']
    sealed = sealed['checkpoint']
    restored = invoke(DEST, 'restore-copy', sealed['sequence'])['restoredCopy']
    assert restored['databaseSha256'] == sealed['databaseSha256'] and restored['configSha256'] == sealed['configSha256']
    result = dict(package=package, imported=imported, recovery=restored, repeat=repeated, alternateRejection=refused, copiedProfileRejection=copied, scans=[first,second,third], desktop=desktop, workerSha256=digest(WORKER),
                  rows=after, sourceUntouched=True, originalBytesPreserved=True)
    (AREA / 'switch.json').write_text(json.dumps(result), encoding='utf-8')
    return result


def rollback(state):
    assert digest(APP) == WPF_HASH and fingerprints() == state['files']
    private = rows(DEST / 'active', stopped=True)
    refusal = invoke(DEST, 'scan', success=False)
    assert 'MSI' in refusal['error'] and 'uninstall' in refusal['error']
    assert rows(DEST / 'active', stopped=True) == private
    switch = json.loads((AREA / 'switch.json').read_bytes())
    assert private == switch['rows']
    # Return the post-transfer pair to the reinstalled application. Keep the
    # original shipping directory, including its initial rollback point, intact.
    restored = switch['recovery']
    copy = Path(restored['directory']).resolve(strict=True)
    assert copy.parent == DEST and copy.name.startswith('ifw-restored-') and rows(copy, stopped=True) == private
    assert digest(copy / 'sync-state.db') == restored['databaseSha256'] and digest(copy / 'config.yaml') == restored['configSha256']
    original = AREA / 'original-shipping-profile'
    SOURCE.rename(original)
    copy.rename(SOURCE)
    # A third, distinguishable original proves that the returning WPF worker
    # really reconciled the folder. Both previously mapped files stay in place.
    witness = b'third original uploaded only by the reinstalled .NET worker\n'
    (MEDIA / 'after-return.jpg').write_bytes(witness)
    with peer(state['port'], 'after-return-id') as server:
        def reconciled():
            entries = rows(SOURCE, stopped=False)['sync_entries']
            return len(entries) == 3 and entries[:2] == private['sync_entries'] and entries[2]['asset_id'] == 'after-return-id'
        session = wpf_visit(server, [witness], reconciled)
    returned = rows(SOURCE, stopped=True)
    assert returned['sync_entries'][:2] == private['sync_entries'] and returned['sync_entries'][2]['relative_path'] == 'after-return.jpg'
    assert returned['sync_account_status'][0]['last_successful_sync_utc'] > private['sync_account_status'][0]['last_successful_sync_utc']
    assert rows(DEST / 'active', stopped=True) == private
    assert rows(original, stopped=True) == state['before']
    for name, metadata in state['files'].items():
        assert [(original / name).stat().st_ino, digest(original / name)] == metadata
    return dict(wpf=session, shippingRows=returned, originalAndImportedMappingsPreserved=True, newShippingUpload=1, portableRowsPreserved=True, originalPreserved=True, reinstalledRustRefusal=refusal, repeatedUploads=0)


def main():
    state = WINDOWS['preflight']()
    assert LOCAL == Path(r'C:\Users\ifw-test\AppData\Local')
    manifest = json.loads((DISC / 'manifest.json').read_bytes())
    for name,value in manifest['files'].items():
        assert digest(DISC / name) == value, name
    stage = manifest['stage']
    if stage == 'seed':
        trial = seed()
    else:
        saved = json.loads((AREA / 'seed.json').read_bytes())
        if digest(WORKER) != manifest['files'][WORKER.name]:
            shutil.copyfile(DISC / WORKER.name, WORKER)
        assert digest(WORKER) == manifest['files'][WORKER.name]
        trial = {'installed':installed,'switch':switched,'rollback':rollback}[stage](saved)
    print(json.dumps(dict(stage=stage, platform=state, manifestSha256=digest(DISC/'manifest.json'), result=trial)))


if __name__ == '__main__':
    main()

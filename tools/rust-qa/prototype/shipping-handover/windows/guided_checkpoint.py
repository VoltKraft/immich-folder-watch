"""Optional second Windows return using the private offline reader and the installed WPF app."""
from contextlib import contextmanager
import base64
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import runpy
import shutil
import subprocess
from types import SimpleNamespace
import zipfile


HERE = Path(__file__).resolve().parent
PROTO = 'tools/rust-qa/prototype/'
SOURCE = Path(r'C:\Users\ifw-ui\AppData\Local\Immich Folder Watch')
ACCOUNT = r'ifw-desktop-qa\ifw-ui'
WORKER = 'immich-folder-watch-worker.exe'
# 77977c7 supplies only the same Windows .NET readers, never an old worker or VM.
ISO = '50dd1a162dbf318aed004ba5e686c6e3c9d140e3c31bfb7c20ec33e6f54d4f1b'
ZIPS = {
    'reader.zip': 'f47cb60cb670f989d60661ef708eb5e2a688a0653107ec53ce24fb1ab59664a8',
    'runtime.zip': 'da3947e6acbb5228e4e987c7585aa40ce2d7000856e3da0804e6ee3771e806dc',
}
RUNTIME = '21a46f1e5235cf4e844b9de5429f0e198b9c97a41f0503a66442f1d639ca3ee6'
READER = 'b84d8211a60c227b80066ef7f551e3db743fcb7ffaacccbf203995bdf497357a'
CORE = 'b50dc72573df1d564ad0fd46f5dfaba4cda8304caabe31336889e8040c6f1a65'
SCRIPTS = ('checkpoint.py', 'checkpoint_dates.py', 'checkpoint_deletion.py', 'sync_flow.py',
           'shipping-handover/handover.py', 'shipping-handover/windows/guest.py',
           'shipping-handover/windows/guided_checkpoint.py')


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def prepare(iso, root):
    if not iso.is_file() or iso.is_symlink() or sha(iso) != ISO:
        raise ValueError(f'Expected the original 77977c7 Windows checkpoint inputs.iso with SHA-256 {ISO}')
    inputs = root/'checkpoint-return'
    inputs.mkdir()
    for name, expected in ZIPS.items():
        dest = inputs/name
        with dest.open('xb') as out:
            subprocess.run(['7z', 'x', '-so', iso.resolve(), name], check=True, stdout=out)
        if sha(dest) != expected:
            raise ValueError(f'Unexpected checkpoint reader medium member: {name}')
    return dict(isoSha256=ISO, archives=ZIPS)


def stage(job, names, files):
    """Both the first and any replacement observer DVD use the same verified inputs."""
    names.extend(PROTO + name for name in SCRIPTS)
    (job/'checkpoint-return').mkdir(parents=True)
    for name, expected in ZIPS.items():
        dest = job/'checkpoint-return'/name
        shutil.copyfile(job.parent/'checkpoint-return'/name, dest)
        if sha(dest) != expected:
            raise ValueError(f'Checkpoint input changed: {name}')
        files[dest.relative_to(job).as_posix()] = expected


def unpack(disc, work):
    for name, expected in ZIPS.items():
        src = disc/'checkpoint-return'/name
        assert sha(src) == expected
        target = work/src.stem
        target.mkdir()
        with zipfile.ZipFile(src) as archive:
            for item in archive.infolist():
                path = PurePosixPath(item.filename)
                if path.is_absolute() or '..' in path.parts or '\\' in item.filename or ':' in item.filename:
                    raise ValueError('Unsafe checkpoint reader member')
                archive.extract(item, target)
    assert sha(work/'runtime/dotnet.exe') == RUNTIME
    assert sha(work/'reader/StorageReadback.dll') == READER
    assert sha(work/'reader/ImmichFolderWatch.Core.dll') == CORE


def platform_state(trial):
    state = trial['WINDOWS']['run_ps'](r"""
        $id=[Security.Principal.WindowsIdentity]::GetCurrent()
        @{account=$id.Name; sid=$id.User.Value; session=[Diagnostics.Process]::GetCurrentProcess().SessionId;
          hasNetworkAdapter=@(Get-NetAdapter -ErrorAction Stop).Count -gt 0;
          hypervisor=(Get-CimInstance Win32_ComputerSystem -ErrorAction Stop).HypervisorPresent;
          filesystem=([IO.DriveInfo]::new('C')).DriveFormat;
          profile=[Environment]::GetFolderPath('LocalApplicationData');
          writers=@(Get-Process ImmichFolderWatch,immich-folder-watch,immich-folder-watch-worker -ErrorAction SilentlyContinue).Count
        } | ConvertTo-Json -Compress
    """)
    assert state['account'].lower() == ACCOUNT and state['session'] > 0 and not state['hasNetworkAdapter']
    assert state['hypervisor'] and state['filesystem'] == 'NTFS' and state['writers'] == 0
    assert trial['SOURCE'] == SOURCE and Path(state['profile']) == SOURCE.parent
    assert not SOURCE.is_junction() and not SOURCE.is_symlink()
    return state


@contextmanager
def preserve(profile, held):
    """Keep the original folder by identity. Never remove an unexpected replacement."""
    identity = profile.stat()
    if os.path.lexists(held):
        raise FileExistsError(held)
    profile.rename(held)
    try:
        yield
    finally:
        if os.path.lexists(profile) or not os.path.samestat(held.stat(), identity):
            raise RuntimeError('Cannot restore the guided profile safely. Both folders retained.')
        held.rename(profile)


def bundle(output):
    """Keep the original files the host replays, omitting temporary .NET reader workspaces."""
    raw = io.BytesIO()
    with zipfile.ZipFile(raw, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(output.rglob('*')):
            relative = path.relative_to(output)
            if relative.parts[0].startswith('csharp-') or relative.parts[0].startswith('after-shipping-'):
                continue
            if path.is_file() and not path.is_symlink():
                archive.write(path, relative.as_posix())
    data = raw.getvalue()
    if len(data) > 65536:
        raise ValueError('Checkpoint evidence exceeds the private console packet allowance')
    return dict(evidenceSha256=hashlib.sha256(data).hexdigest(),
                evidenceZip=base64.b64encode(data).decode('ascii'))


def observe(trial, worker, report, work):
    guest = runpy.run_path(str(HERE/'guest.py'))
    state = platform_state(trial)
    assert sha(worker) == report['sha256'][WORKER] and sha(trial['APP']) == trial['WPF_HASH']
    assert trial['rows'](SOURCE, stopped=True) == report['rows']['wpfReopened']
    original = trial['fingerprints']()
    work.mkdir()
    unpack(trial['DISC'], work)
    args = SimpleNamespace(worker=worker, output=work/'evidence', reader=work/'reader/StorageReadback.dll',
                           dotnet=work/'runtime/dotnet.exe', pwsh=trial['AREA']/'powershell/pwsh.exe')
    install = report['msi']['reinstall']
    receipt = dict(msiSha256=install['msiSha256'], exeSha256=install['wpfSha256'],
                   installExit=install['exitCode'], sid=state['sid'])
    with preserve(SOURCE, work/'previous'):
        guest['observe'](args, SOURCE, receipt, state, fresh=True)
    assert platform_state(trial) == state and trial['fingerprints']() == original
    assert trial['rows'](SOURCE, stopped=True) == report['rows']['wpfReopened']
    return dict(**bundle(args.output), previousProfile=original, restoredProfile=trial['fingerprints']())


def verify_history(observation, archive, common):
    """Compare the three sealed generations and both actual WPF starts with the native databases."""
    import tempfile
    rust = observation['rust']
    dates = observation['dateCorrection']
    before, deleted = rust['generations']
    corrected = dates['generation']
    assert rust['dotnetSha256'] == RUNTIME and rust['activeGenerationMediaPeerUnchangedByExports']
    assert rust['trashRequests'] == [{'path': '/api/assets', 'body': {'ids': ['local-id'], 'force': False}}]
    assert rust['originalRequests'] == ['remote-id', 'local-id', common['ADDED_ID']]
    assert dates['noDuplicateMediaRequests'] and dates['fileMtimeNsAfter'] != dates['fileMtimeNsBefore']
    assert dates['previousSequence'] == deleted['receipt']['sequence']
    assert int(before['receipt']['sequence']) < int(dates['previousSequence']) < int(corrected['receipt']['sequence'])
    with tempfile.TemporaryDirectory() as tmp:
        for index, generation in enumerate((before, deleted, corrected)):
            receipt = generation['receipt']
            assert receipt['profileId'] == corrected['receipt']['profileId']
            assert receipt['configSha256'] == corrected['receipt']['configSha256']
            directory = f"ifw-restored-{int(receipt['sequence']):016x}"
            assert directory == generation['copy']
            db = Path(tmp)/f'{index}.db'
            db.write_bytes(archive.read(f'profile/{directory}/sync-state.db'))
            assert sha(db) == receipt['databaseSha256']
            assert common['database'](db) == generation['rows']
    first = {item['asset_id']: item for item in before['rows']['sync_entries']}
    last = {item['asset_id']: item for item in corrected['rows']['sync_entries']}
    assert set(first) == set(last) == {'remote-id', 'local-id'}
    original, tombstone = first['local-id'], last['local-id']
    assert (original['direction'], original['status']) == (0, 0)
    assert tombstone['status'] == 1 and tombstone['rowid'] == original['rowid'] == dates['survivingTombstoneRowId']
    ticks = common['ticks']
    expiry = ticks(tombstone['tombstone_expires_at_utc']) - ticks(tombstone['last_synchronized_at_utc'])
    assert expiry == rust['tombstoneLifetimeTicks'] == 120 * 10_000_000
    remote = first['remote-id']
    assert remote['direction'] == 1 and remote['status'] == 0
    assert remote['rowid'] == dates['originalRowId']
    assert last['remote-id'] == dict(remote, last_write_time_utc=dates['remoteModified'])
    assert int(dates['fileMtimeNsAfter']) == (ticks(dates['remoteModified']) - ticks('1970-01-01T00:00:00.0000000+00:00')) * 100
    assert deleted['rows']['sync_entries'] == [remote if row['asset_id']=='remote-id' else tombstone
                                               for row in corrected['rows']['sync_entries']]
    for session in observation['shippingSessions']:
        entries = session['rows']['sync_entries']
        assert [row for row in entries if row['asset_id'] != common['ADDED_ID']] == corrected['rows']['sync_entries']
        assert len(entries) == 3 and not session['rows']['sync_timestamp_repairs']
    for item in [before, deleted, corrected, *observation['shippingSessions']]:
        readback = item['shippingReadback']
        assert (readback['runtime'], readback['readerSha256'], readback['coreSha256']) == ('10.0.12', READER, CORE)
    return dict(restoredSequence=corrected['receipt']['sequence'], originalUploadRow=tombstone['rowid'],
                retainedDownloadRow=remote['rowid'], trashLifetimeSeconds=120, correctedMtimeNs=dates['fileMtimeNsAfter'],
                installedStarts=2, newFileSha256=observation['newFileSha256'])


def verify(inputs, desktop, report):
    assert inputs['trial'] == 'guided-return' and inputs['checkpointReturn'] == dict(isoSha256=ISO, archives=ZIPS)
    for name, expected in ZIPS.items():
        assert inputs['files']['checkpoint-return/' + name] == expected
    assert all(PROTO + name in inputs['files'] for name in SCRIPTS)
    proof = report['checkpointReturn']
    if 'failed' in proof:
        raise ValueError(f"Checkpoint return failed: {proof['failed']} at {proof['frames']}")
    assert proof['previousProfile'] == proof['restoredProfile']
    assert {'config.yaml', 'sync-state.db'} <= proof['previousProfile'].keys()
    raw = base64.b64decode(proof['evidenceZip'], validate=True)
    assert len(raw) <= 65536 and hashlib.sha256(raw).hexdigest() == proof['evidenceSha256']
    replay = runpy.run_path(str(HERE/'verify.py'))
    worker = inputs['files']['app/' + WORKER]
    assert worker == report['sha256'][WORKER]
    result = replay['verify_evidence'](io.BytesIO(raw), worker, fresh=True)
    state = result['platform']
    assert state['sid'] == result['installation']['sid'] == desktop['sid']
    assert state['session'] == desktop['session'] and state['hypervisor'] and state['writers'] == 0
    assert state['filesystem'] == 'NTFS' and PureWindowsPath(state['profile']) == PureWindowsPath(SOURCE).parent
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        summary = verify_history(result, archive, replay['COMMON'])
    return dict(**summary, workerSha256=worker, evidenceSha256=proof['evidenceSha256'])

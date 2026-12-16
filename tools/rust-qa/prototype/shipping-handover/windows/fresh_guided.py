"""Switch one disposable NTFS console from installed WPF to the guided Rust desktop and back."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import shutil
import sys
import time
import uuid
import zipfile

HERE = Path(__file__).resolve().parent
GUIDED = runpy.run_path(str(HERE / 'guided_import.py'))
TRIAL = GUIDED['TRIAL']
AREA, SOURCE, MEDIA = (TRIAL[k] for k in ('AREA', 'SOURCE', 'MEDIA'))
DEST, ACTIVE = GUIDED['DEST'], GUIDED['DEST'] / 'active'
WORK = Path(r'C:\ifw-ui')
RUNTIME = Path(r'C:\ifw-runtime')
STATE = WORK / 'guided-receipts'
MSI = '419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187'
PWSH = '7c74e03b20a75b59715847439d046a6214b1863ee79b187872980f139bb4a05f'
WITNESS = b'third original uploaded only by the reinstalled .NET worker\n'
WITNESS_PATH = MEDIA / 'after-return.jpg'


def saved(stage, run):
    """Keep passed phases available for an observer-DVD retry in the same disposable guest."""
    path = STATE / (stage + '.json')
    if path.exists():
        return json.loads(path.read_bytes())
    value = run()
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value), encoding='utf-8')
    temp.replace(path)
    return value


def retain(*paths):
    """Preserve files produced by an interrupted phase in this test account."""
    for path in paths:
        if path.exists():
            path.rename(STATE / (path.name + '-' + uuid.uuid4().hex))


def msi(stage):
    result = RUNTIME / ('msi-' + stage + '.json')
    if not result.exists() and stage in ('remove', 'reinstall', 'remove-again'):
        (WORK / ('msi-' + stage + '.request')).touch(exist_ok=True)
    end = time.monotonic() + 160
    while not result.exists():
        failure = result.with_name('msi-' + stage + '-error.txt')
        if failure.exists():
            raise RuntimeError(f'{stage} MSI: ' + failure.read_text(encoding='utf-8-sig'))
        if time.monotonic() >= end:
            raise TimeoutError(f'Missing {stage} MSI receipt')
        time.sleep(.25)
    # A newly published receipt can be visible on NTFS before the
    # standard account can open it. Never repeat an installer operation.
    read_until = min(end, time.monotonic() + 5)
    while True:
        try:
            payload = result.read_bytes()
            break
        except PermissionError:
            if time.monotonic() >= read_until:
                raise
            time.sleep(.1)
    data = json.loads(payload)
    assert data['stage'] == stage and data['exitCode'] == 0 and data['msiSha256'] == MSI
    removed = stage in ('remove', 'remove-again')
    assert data['imagePresent'] is (not removed)
    if removed:
        assert data['productState'] == -1 and data['wpfSha256'] in (None, {})
    else:
        assert data['productState'] == 5 and data['wpfSha256'] == TRIAL['WPF_HASH']
    return data


def bodies(server):
    return [hashlib.sha256(data).hexdigest() for data in server.uploads]


def clock(rows):
    return rows['sync_account_status'][0]['last_successful_sync_utc']


def existing_powershell(archive):
    reused = STATE / 'verified-powershell'
    if not reused.exists() and (AREA / 'powershell').is_dir():
        (AREA / 'powershell').rename(reused)
    if not reused.exists():
        return None
    with zipfile.ZipFile(archive) as source:
        for entry in source.infolist():
            if entry.is_dir():
                continue
            with source.open(entry) as stream:
                assert TRIAL['digest'](reused / entry.filename) == hashlib.file_digest(stream, 'sha256').hexdigest()
    return reused


def visible_clock(process, stamp):
    script = """
    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
    $app=Get-Process -Id ([int]$env:IFW_WPF_PID)
    $expected=([DateTimeOffset]::Parse($env:IFW_WPF_STAMP,[Globalization.CultureInfo]::InvariantCulture)).ToLocalTime().ToString('dd.MM.yyyy HH:mm:ss')
    $until=(Get-Date).AddSeconds(8)
    $found=$null
    do {
        $app.Refresh()
        if($app.HasExited){throw 'The observed WPF process exited'}
        if($app.MainWindowHandle -ne 0){
            $root=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
            $condition=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$expected)
            foreach($node in $root.FindAll([Windows.Automation.TreeScope]::Descendants,$condition)){
                $v=$node.Current
                if($v.ProcessId -eq $app.Id -and -not $v.IsOffscreen -and $v.ControlType -eq [Windows.Automation.ControlType]::Text){
                    $found=$v.Name
                    break
                }
            }
        }
        if(-not $found){Start-Sleep -Milliseconds 150}
    } until($found -or (Get-Date) -ge $until)
    @{pid=$app.Id;expected=$expected;text=$found;hwnd=$app.MainWindowHandle.ToInt64()} | ConvertTo-Json -Compress
    """
    return TRIAL['WINDOWS']['run_ps'](script, env=dict(os.environ, IFW_WPF_PID=str(process.pid), IFW_WPF_STAMP=stamp))


def seal(seed, editor, *, capture_login=False, desktop_return=None, hot=None, rdp=None):
    # An unconfirmed entry/retry runs on the same stopped donor with an empty import destination.
    assert TRIAL['fingerprints']() == seed['files'] and not TRIAL['APP'].exists()
    retain(DEST, GUIDED['REGISTRY'], GUIDED['DEFAULT'], GUIDED['PHOTO'])
    if desktop_return:
        retain(desktop_return['pending_photo'](AREA))
    with TRIAL['peer'](seed['port'], 'guided-rust-asset') as server:
        imported = GUIDED['observe']('confirm', editor, clock(seed['before']), check_donor=True)
        rows = TRIAL['rows'](ACTIVE, stopped=True)
        old, new = rows['sync_entries']
        assert old == seed['before']['sync_entries'][0]
        assert (new['relative_path'], new['asset_id']) == ('guided-rust.jpg', 'guided-rust-asset')
        assert clock(rows) > clock(seed['before']) and server.uploads == [GUIDED['NEW']]
        uploads = {'import': bodies(server)}
        server.uploads.clear()
        token = TRIAL['digest'](GUIDED['CLAIM']) if capture_login else None
        if hot:
            proof = hot['interrupt'](DEST, WORK/'hot-journal-control/immich-folder-watch-worker.exe',
                                     rows, TRIAL['rows'], GUIDED['PHOTO'])
            assert not server.uploads
        reopened = GUIDED['observe']('reopen', editor, clock(rows), capture_login=token, check_donor=True)
        again = TRIAL['rows'](ACTIVE, stopped=True)
        assert rows == again and not server.uploads
        if hot:
            hot['after_restart'](proof, DEST, GUIDED['PHOTO'])
        uploads['reopen'] = bodies(server)
        if rdp:
            rows = rdp.transfer(server, rows, seed)
            uploads['rdp'] = bodies(server)
            server.uploads.clear()
        if not desktop_return:
            scan, receipt = TRIAL['invoke'](DEST, 'scan', '--checkpoint')
            assert scan['unchanged'] == (3 if rdp else 2) and not any(scan[k] for k in ('uploaded','downloaded','pending','failed'))
            assert not server.uploads
            uploads['checkpoint'] = bodies(server)
    claim = json.loads(GUIDED['CLAIM'].read_bytes())
    claim_hash = TRIAL['digest'](GUIDED['CLAIM'])
    assert claim == json.loads((DEST / 'legacy-import.json').read_bytes())
    assert claim['destination'] == str(DEST) and claim['source'] == str(SOURCE)
    assert imported['pid'] != reopened['pid'] and all(claim_hash in ui['watcher']['command'] for ui in (imported, reopened))
    if desktop_return:
        export = desktop_return['observe'](GUIDED, seed, editor, rows)
        rows = TRIAL['rows'](ACTIVE, stopped=True)
        checkpoint, restored = export['generation'], export['copy']
    else:
        checkpoint = receipt['checkpoint']
        restored = TRIAL['invoke'](DEST, 'restore-copy', checkpoint['sequence'])['restoredCopy']
    sequences = sorted(int(p.name.removeprefix('ifw-backup-'), 16) for p in (DEST / 'backups').glob('ifw-backup-*'))
    assert int(checkpoint['sequence']) == sequences[-1]
    copy = Path(restored['directory']).resolve(strict=True)
    assert copy == DEST / f"ifw-restored-{sequences[-1]:016x}"
    for file, key in (('config.yaml', 'configSha256'), ('sync-state.db', 'databaseSha256')):
        assert TRIAL['digest'](copy / file) == restored[key] == checkpoint[key]
    restored_rows = TRIAL['rows'](copy, stopped=True)
    assert restored_rows == rows and TRIAL['fingerprints']() == seed['files'] and not GUIDED['DEFAULT'].exists()
    result = dict(imported=imported, reopened=reopened, rustRows=rows, reopenedRows=again, restoredRows=restored_rows,
                claim=claim, claimSha256=claim_hash, checkpoint=checkpoint, checkpointSequences=list(map(str, sequences)),
                restoredCopy=restored, uploads=uploads, photo=GUIDED['photo'](GUIDED['PHOTO']))
    if hot:
        result['interruptedDatabase'] = proof
    if desktop_return:
        result['desktopReturn'] = export
    return result


def returned_visit(seed, initial, *, add_witness, rdp=None):
    logs = AREA / 'logs'
    offsets = {p: p.stat().st_size for p in logs.glob('immich-folder-watch-*.log')}
    observation = {}
    with TRIAL['peer'](seed['port'], 'after-return-id') as server:
        def watch_start(process):
            expected = f'Persistent reconciliation for uploadAll queued 0 changed file(s) from {MEDIA}.'
            end = time.monotonic() + 60
            while process.poll() is None and time.monotonic() < end:
                for file in logs.glob('immich-folder-watch-*.log'):
                    with file.open('rb') as current:
                        current.seek(offsets.get(file, 0))
                        lines = current.read().decode('utf-8-sig', 'replace').splitlines()
                    for line in lines:
                        if line.endswith(expected):
                            live = TRIAL['rows'](SOURCE, stopped=False)
                            assert live == initial and not server.uploads
                            observation.update(initialScan=line, rows=live, visibleClock=visible_clock(process, clock(live)))
                            if rdp:
                                assert not add_witness and observation['visibleClock']['text'] == observation['visibleClock']['expected']
                                rdp.refuse(process)
                            if add_witness:
                                with WITNESS_PATH.open('xb') as photo:
                                    photo.write(WITNESS)
                            return
                time.sleep(.2)
            raise RuntimeError(f'No completed WPF startup scan in this session (exit {process.poll()})')

        def committed():
            current = TRIAL['rows'](SOURCE, stopped=False)
            if not add_witness:
                return current == initial
            entries = current['sync_entries']
            return (entries[:-1] == initial['sync_entries'] and entries[-1]['asset_id'] == 'after-return-id'
                    and entries[-1]['relative_path'] == WITNESS_PATH.name and clock(current) > clock(initial))

        ui = TRIAL['wpf_visit'](server, [WITNESS] if add_witness else [], committed, fresh=True, after_start=watch_start,
                                retained=rdp is not None)
        return dict(ui=dict(ui, initialScan=observation['initialScan'], visibleClock=observation['visibleClock']), before=observation['rows'],
                    after=TRIAL['rows'](SOURCE, stopped=True), uploads=bodies(server))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if (sys.platform != 'win32' or platform.machine().upper() != 'AMD64' or ctypes.windll.shell32.IsUserAnAdmin()
            or os.environ.get('USERNAME', '').lower() != 'ifw-ui' or os.environ.get('COMPUTERNAME', '').lower() != 'ifw-desktop-qa'):
        parser.error('Use the native disposable desktop as its standard test user.')
    editor = args.editor.resolve(strict=True)
    worker = editor.with_name(TRIAL['WINDOWS']['WORKER'])
    assert editor.parent == WORK / 'app' and editor.name == TRIAL['WINDOWS']['GUI'] and args.output.parent == WORK
    disk = TRIAL['DISC']
    spec = json.loads((disk / 'manifest.json').read_bytes())
    revision = editor.with_name('REVISION.txt').read_text(encoding='ascii').strip()
    hashes = {p.name: TRIAL['digest'](p) for p in (editor, worker)}
    assert spec['mode'] in ('guided-handover', 'guided-repeat', 'guided-return') and spec['sourceRevision'] == revision and spec['packageExecutables'] == hashes
    repeat = spec['mode'] == 'guided-repeat'
    desktop_return = runpy.run_path(str(HERE/'return_copy.py')) if spec['mode'] == 'guided-return' else None
    hot = runpy.run_path(str(disk/'hot_handover.py')) if 'hotJournalControl' in spec else None
    descriptor = dict(sourceRevision=revision, packageSha256=spec['packageSha256'], sha256=hashes)
    if 'wpfRdpGuard' in spec:
        assert spec['mode'] == 'guided-handover' and not STATE.exists()
    if not STATE.exists():
        assert not any(p.exists() for p in (SOURCE, AREA, DEST, GUIDED['REGISTRY'], GUIDED['DEFAULT']))
        STATE.mkdir()
    assert saved('package', lambda: descriptor) == descriptor
    installation = msi('install')
    if 'firstStartControl' in spec:
        first = runpy.run_path(str(HERE/'first_profile.py'))
        default = saved('first-default', lambda: first['ordinary_default'](editor, GUIDED['DEFAULT']))
        if not (STATE/'seed.json').exists():
            retain(GUIDED['DEFAULT'])

    def create_donor():
        powershell_zip = STATE / 'powershell.zip'
        if not powershell_zip.exists():
            shutil.copyfile(disk / 'powershell.zip', powershell_zip)
        assert TRIAL['digest'](powershell_zip) == PWSH
        reused = existing_powershell(powershell_zip)
        retain(SOURCE, AREA)
        return TRIAL['seed'](installed_worker=worker, powershell_zip=powershell_zip, extracted_powershell=reused,
                             pending_inbox=desktop_return['pending_photo'](AREA).parent if desktop_return else None)

    seed = saved('seed', create_donor)
    original = GUIDED['photo'](MEDIA / 'from-dotnet.jpg')
    assert original['ntfsId'] == seed['mediaIdentity'] and seed['workerSha256'] == hashes[worker.name]

    def reject():
        assert TRIAL['fingerprints']() == seed['files'] and TRIAL['digest'](TRIAL['APP']) == TRIAL['WPF_HASH']
        with TRIAL['peer'](seed['port'], 'unexpected') as server:
            ui = GUIDED['observe']('reject', editor, clock(seed['before']), quit_on_refusal=True)
            assert not server.uploads and not any(p.exists() for p in (DEST, GUIDED['REGISTRY'], GUIDED['DEFAULT']))
            assert TRIAL['fingerprints']() == seed['files']
            return dict(ui=ui, uploads=bodies(server))

    rejection = saved('rejection', reject)
    rdp = runpy.run_path(str(RUNTIME/'wpf_rdp.py'))['Console'](GUIDED, spec) if 'wpfRdpGuard' in spec else None
    removal = msi('remove')
    if 'contrast' in spec:
        # The real donor is stopped and still unclaimed. Quit the offer before confirming it in seal().
        contrast = runpy.run_path(str(disk/'contrast/guided_contrast.py'))
        pixels = saved('contrast', lambda: contrast['observe'](GUIDED, spec, seed, editor))
    if repeat:
        follow = runpy.run_path(str(HERE/'repeat_import.py'))
        if revision in follow['FIRST_CHANGED_REVISIONS']:
            first_changed = saved('first-changed', lambda: follow['compare_changed_first'](seed, editor))
    if rdp:
        rdp.unclaimed()
        original_visit = returned_visit(seed, seed['before'], add_witness=False, rdp=rdp)
        assert not original_visit['uploads'] and original_visit['before'] == original_visit['after'] == seed['before']
        # WPF writes PRAGMA user_version even when reopening schema v1. Keep the
        # installed snapshot and pin the last normally stopped donor for import.
        stopped = TRIAL['fingerprints']()
        assert stopped['config.yaml'] == seed['files']['config.yaml']
        assert stopped['sync-state.db'][0] == seed['files']['sync-state.db'][0]
        rdp.evidence.update(original=original_visit['ui'], originalUploads=original_visit['uploads'],
                            installedDonor=seed['files'], stoppedRows=original_visit['after'])
        seed = dict(seed, files=stopped)
    switched = saved('rust', lambda: seal(seed, editor, capture_login=repeat, desktop_return=desktop_return, hot=hot, rdp=rdp))
    for phase in ('imported', 'reopened'):
        GUIDED['verify_donor'](switched[phase])
    assert switched['imported']['donorBefore'] == switched['reopened']['donorAfter']
    if repeat:
        saved('repeat-first-registration', lambda: follow['first_registration_trial'](worker, DEST, switched['claimSha256']))
    reinstalled = msi('reinstall')
    retained = AREA / 'original-shipping-profile'

    def return_to_wpf():
        assert TRIAL['digest'](TRIAL['APP']) == TRIAL['WPF_HASH']
        if not retained.exists():
            assert TRIAL['fingerprints']() == seed['files']
            SOURCE.rename(retained)
        retain(SOURCE, WITNESS_PATH)
        shutil.copytree(switched['restoredCopy']['directory'], SOURCE)
        return returned_visit(seed, switched['restoredRows'], add_witness=True)

    returned = saved('returned', return_to_wpf)
    reopened = saved('wpf-reopened', lambda: returned_visit(seed, returned['after'], add_witness=False))
    donor_after = {name:[(retained / name).stat().st_ino,TRIAL['digest'](retained / name)] for name in seed['files']}
    assert donor_after == seed['files'] and TRIAL['rows'](retained, stopped=True) == seed['before']
    assert switched['rustRows'] == TRIAL['rows'](ACTIVE, stopped=True)
    assert original == GUIDED['photo'](MEDIA / 'from-dotnet.jpg') and switched['photo'] == GUIDED['photo'](GUIDED['PHOTO'])
    report = dict(**descriptor, standardUser=True, architecture=platform.machine(), wpfSha256=reinstalled['wpfSha256'],
                  source=str(SOURCE), destination=str(DEST), msi=dict(install=installation, remove=removal, reinstall=reinstalled),
                  donorBefore=seed['files'], donorAfter=donor_after, claim=switched['claim'], claimSha256=switched['claimSha256'],
                  checkpoint=switched['checkpoint'], checkpointSequences=switched['checkpointSequences'], restoredCopy=switched['restoredCopy'],
                  rust=dict(rejected=rejection['ui'], imported=switched['imported'], reopened=switched['reopened']),
                  wpf=dict(seed=seed['wpf'], returned=returned['ui'], reopened=reopened['ui']),
                  rows=dict(seed=seed['before'], rust=switched['rustRows'], reopened=switched['reopenedRows'], restored=switched['restoredRows'],
                            wpfBeforeWitness=returned['before'], returned=returned['after'], wpfReopened=reopened['after']),
                  photos={'seed':original, 'rust':switched['photo'], 'return':GUIDED['photo'](WITNESS_PATH)},
                  uploads={'seed':seed['uploads'], 'reject':rejection['uploads'], **switched['uploads'],
                           'return':returned['uploads'], 'wpfReopen':reopened['uploads']})
    if 'contrast' in spec:
        report['contrast'] = pixels
    if rdp:
        assert rdp.evidence['photo'] == GUIDED['photo'](rdp.photo)
        report['wpfRdpGuard'] = rdp.evidence
    if repeat:
        report['msi']['remove-again'] = msi('remove-again')
        report['repeat'] = follow['fresh'](report, seed['port'], editor, saved)
        if revision in follow['FIRST_CHANGED_REVISIONS']:
            report['repeat']['changedFirst'] = first_changed
    if desktop_return:
        report['desktopReturn'] = switched['desktopReturn']
        assert report['desktopReturn']['photo'] == GUIDED['photo'](desktop_return['pending_photo'](AREA))
        if 'checkpointReturn' in spec:
            checkpoint = runpy.run_path(str(HERE/'guided_checkpoint.py'))
            # The normal WPF return is complete. Keep it independently inspectable on failure.
            try:
                report['checkpointReturn'] = saved('checkpoint-return', lambda: checkpoint['observe'](
                    TRIAL, worker, report, WORK/('checkpoint-' + uuid.uuid4().hex[:12])))
            except Exception as error:
                import traceback
                report['checkpointReturn'] = dict(failed=type(error).__name__, frames=[
                    [Path(frame.filename).name, frame.lineno] for frame in traceback.extract_tb(error.__traceback__)])
    if 'firstStartControl' in spec:
        report['firstProfile'] = first['compare'](TRIAL, editor, worker, WORK, spec['firstStartControl'], saved)
        report['firstProfile']['ordinaryDefault'] = default
    if 'batchControl' in spec:
        batch = runpy.run_path(str(HERE/'upload_batch.py'))
        report['uploadBatch'] = batch['compare'](TRIAL, editor, worker, WORK, spec['batchControl'], saved)
    if hot:
        report['interruptedDatabase'] = switched['interruptedDatabase']
        (WORK/'hot-gui-completed.json').write_text(json.dumps(report, separators=(',', ':')), encoding='utf-8')
        report['hotJournalReplay'] = saved('journal-replay', lambda: hot['replay_captures'](disk, spec['hotJournalControl'], worker))
        hot['verify'](dict(revision=revision, hotJournalControl=spec['hotJournalControl']), report)
        if 'spaceVolume' in spec['hotJournalControl']:
            (WORK/'hot-replay-completed.json').write_text(json.dumps(report, separators=(',', ':')), encoding='utf-8')
            limited = runpy.run_path(str(disk/'hot_space.py'))
            report['boundedRecoverySpace'] = limited['compare'](disk, spec['hotJournalControl'], worker)
            limited['verify'](dict(revision=revision, hotJournalControl=spec['hotJournalControl']), report['boundedRecoverySpace'])
    # Keep the five paired recovery reports within the serial packet's bound.
    compact = rdp or hot or repeat or 'batchControl' in spec or 'firstStartControl' in spec or 'contrast' in spec or 'checkpointReturn' in spec
    payload = json.dumps(report, separators=(',', ':')) if compact else json.dumps(report, indent=2)
    args.output.write_text(payload + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()

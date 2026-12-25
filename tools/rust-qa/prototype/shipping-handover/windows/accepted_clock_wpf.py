"""Interrupt a Windows upload after acknowledgement on a copy of the retired WPF profile."""
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent


def native_modes(initial, recovery):
    from accepted_clock import KEY, digest, run_trial, running_peer

    expected = 'atomic' if initial == recovery else 'split'
    cases = []
    for mode, cleanup in [('uploadAll', False), ('uploadNew', False), ('sync', False), ('uploadAll', True)]:
        with tempfile.TemporaryDirectory() as temp, running_peer(0, KEY) as peer:
            root = Path(temp)
            cases.append(run_trial(initial, root / 'profile', root / 'seed', peer, mode=mode, cleanup=cleanup,
                                   expected=expected, recovery_worker=recovery))
    return dict(workerSha256=digest(initial.read_bytes()), recoveryWorkerSha256=digest(recovery.read_bytes()), cases=cases)


def guest_trial(work, profile, spec, win):
    sys.path.insert(0, str(HERE))  # The embedded Python uses -I on the read-only DVD.
    from accepted_clock import imported_trial

    shipping = runpy.run_path(str(HERE / 'tools/rust-qa/prototype/shipping-handover/windows/import_trial.py'))
    seed_file = HERE / 'wpf-seed.json'
    seed = json.loads(seed_file.read_bytes())['result']['result']
    assert seed == json.loads((shipping['AREA'] / 'seed.json').read_bytes()) and not shipping['APP'].exists()
    photo = shipping['MEDIA'] / 'from-dotnet.jpg'
    worker, gui = work / win['WORKER'], work / win['GUI']
    key = shipping['FIXTURE']['KEY']
    expected = spec['acceptedClock']

    def verify_donor():
        assert shipping['fingerprints']() == seed['files']
        assert shipping['rows'](shipping['SOURCE'], stopped=True) == seed['before']
        assert photo.stat().st_ino == seed['mediaIdentity'] and photo.read_bytes() == shipping['ORIGINAL']

    def command(*args):
        result = subprocess.run([worker, *args], check=True, capture_output=True, timeout=30)
        assert key.encode() not in result.stdout + result.stderr
        return json.loads(result.stdout)

    verify_donor()
    assert not profile.exists() and command('select-profile')['selection'] == 'default'
    imported = command('--profile', profile, 'import-legacy', shipping['SOURCE'])
    assert not imported['alreadyImported'] and imported['importedProfile']['configSha256'] == seed['revision']
    receipt = profile / 'legacy-import.json'
    assert json.loads(receipt.read_bytes()) == imported['importedProfile']
    receipt_digest = shipping['digest'](receipt)
    selected = command('select-profile')
    assert Path(selected['path']) == profile and selected['selection'] != 'default'
    active = profile / 'active'
    assert shipping['rows'](active, stopped=True) == seed['before']
    original, = seed['before']['sync_entries']
    clock, = seed['before']['sync_account_status']
    describe = command('--profile', profile, 'describe')
    assert describe['lastSuccessfulSync'] == clock['last_successful_sync_utc']
    source, = describe['sources']
    assert Path(source['path']) == shipping['MEDIA'] and source['mode'] == 'uploadAll' and not source['albumName']
    desktop = {}

    def reopen():
        current = shipping['rows'](active, stopped=True)
        old, new = current['sync_entries']
        stamp, = current['sync_account_status']
        assert old == original and new['rowid'] != old['rowid'] and new['account_scope'] == clock['account_scope']
        assert stamp['rowid'] == clock['rowid'] and stamp['last_successful_sync_utc'] > clock['last_successful_sync_utc']
        script = (runpy.run_path(str(HERE / 'windows_editor.py'))['EDITOR_INPUT']
                  + (HERE / 'launch_controls.ps1').read_text('ascii')
                  + (HERE / 'guided_import.ps1').read_text('ascii'))
        env = dict(os.environ, IFW_LAUNCH_CASE='reopen', IFW_LAUNCH_GUI=str(gui), IFW_GUIDED_DEST=str(profile),
                   IFW_GUIDED_CLOCK=stamp['last_successful_sync_utc'])
        seen = win['run_ps'](script, env=env, timeout=100)
        assert seen['exit'] == 0 and '--profile' not in seen['command'] and seen['watcher']['pid'] > 0
        assert seen['initialScan'] == '0 uploaded  ·  0 downloaded  ·  2 unchanged  ·  0 pending  ·  0 failed', seen['initialScan']
        assert seen['clock'].endswith(stamp['last_successful_sync_utc'])
        assert shipping['rows'](active, stopped=True) == current
        desktop.update(pid=seen['pid'], watcherPid=seen['watcher']['pid'], summary=seen['initialScan'],
                       clock=stamp['last_successful_sync_utc'], originalRow=old, recoveredRow=new)
        return {'pid': seen['pid'], 'summary': seen['initialScan']}

    live = expected == 'split-live'
    cut = imported_trial(worker, profile, shipping['MEDIA'], port=seed['port'], key=key,
                         expected='split' if live else expected, live=live, final_desktop=reopen)
    verify_donor()
    assert desktop and command('select-profile') == selected
    report = dict(acceptedClock=expected, wpfSeedSha256=shipping['digest'](seed_file), donorFilesPreserved=True,
                  originalFileId=photo.stat().st_ino, originalSha256=shipping['digest'](photo),
                  importReceiptSha256=receipt_digest, originalClock=clock['last_successful_sync_utc'],
                  desktop=desktop, interruptedUpload=cut)
    if expected == 'atomic':
        report['nativeModes'] = native_modes(worker, worker)
    if not live:
        from download_clock import trial as download_trial
        report['refusedDownload'] = download_trial(worker, expected)
        verify_donor()
    if spec.get('previous'):
        older = work / 'previous' / win['WORKER']
        older.parent.mkdir()
        shutil.copyfile(HERE / ('previous-' + win['WORKER']), older)
        assert shipping['digest'](older) == spec['files']['previous-' + win['WORKER']]
        report['upgradeFrom'] = spec['previous']
        report['upgradedModes'] = native_modes(older, worker)
    assert shipping['digest'](receipt) == receipt_digest
    assert key not in json.dumps(report)
    return report

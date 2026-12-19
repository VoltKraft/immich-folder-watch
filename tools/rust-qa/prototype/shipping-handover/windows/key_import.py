"""Verify explicit key display after importing the retired synthetic WPF profile."""
import hashlib
import json
from pathlib import Path
import runpy
import subprocess

HERE = Path(__file__).resolve().parent


def guest_trial(work, profile, run_ps, describe):
    trial = runpy.run_path(str(HERE / 'tools/rust-qa/prototype/shipping-handover/windows/import_trial.py'))
    view = runpy.run_path(str(HERE / 'key_display.py'))['observe_editor']
    seed_receipt = HERE / 'wpf-seed.json'
    seed = json.loads(seed_receipt.read_bytes())['result']['result']
    assert seed == json.loads((trial['AREA'] / 'seed.json').read_bytes()) and not trial['APP'].exists()
    source = trial['SOURCE']
    photo = trial['MEDIA'] / 'from-dotnet.jpg'
    assert not profile.exists()
    gui = work / trial['WINDOWS']['GUI']
    worker = work / trial['WINDOWS']['WORKER']
    expected = trial['FIXTURE']['KEY']

    def preserved():
        assert trial['fingerprints']() == seed['files'] and trial['rows'](source, stopped=True) == seed['before']
        assert photo.stat().st_ino == seed['mediaIdentity'] and photo.read_bytes() == trial['ORIGINAL']

    def command(*args):
        process = subprocess.run([worker, *args], capture_output=True, timeout=30, check=True)
        assert expected.encode() not in process.stdout + process.stderr
        return json.loads(process.stdout)

    def verify_copy():
        state = describe()
        assert expected not in json.dumps(state) and state['hasApiKey']
        assert state['revision'] == seed['revision'] == seed['files']['config.yaml'][1]
        assert state['lastSuccessfulSync'] == seed['before']['sync_account_status'][0]['last_successful_sync_utc']
        assert trial['rows'](profile / 'active', stopped=True) == seed['before']
        for log in (profile / 'active/activity').glob('*.log'):
            assert expected.encode() not in log.read_bytes()

    preserved()
    assert command('select-profile')['selection'] == 'default'
    result = command('--profile', profile, 'import-legacy', source)
    assert not result['alreadyImported']
    saved = command('select-profile')
    assert Path(saved['path']) == profile and saved['selection'] != 'default'
    receipt = profile / 'legacy-import.json'
    assert json.loads(receipt.read_bytes()) == result['importedProfile']
    receipt_digest = trial['digest'](receipt)
    verify_copy()
    checks, launched = {}, []
    with trial['peer'](seed['port'], 'unexpected-key-test-upload') as peer:
        for phase in ('firstLaunch', 'reopened'):
            app = subprocess.Popen([gui], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                checks[phase] = view(app, gui, profile, 'imported', 'imported', run_ps, expected=expected)
                assert app.wait(timeout=12) == 0
            finally:
                if app.poll() is None:
                    app.kill()
                    app.wait(timeout=12)
            launched.append(app.pid)
            preserved()
            verify_copy()
            assert trial['digest'](receipt) == receipt_digest and command('select-profile') == saved
        assert launched[0] != launched[1] and not peer.uploads
    rows = json.dumps(seed['before'], sort_keys=True, separators=(',', ':')).encode()
    return dict(keyDisplay='imported', checks=checks, ordinaryOutputRedacted=True, originalWpfFilesPreserved=True,
                bothHistoryReadbacksMatched=True, noRepeatedOriginalTransfers=True, twoOrdinaryProcesses=True,
                wpfSeedSha256=trial['digest'](seed_receipt), importReceiptSha256=receipt_digest,
                wpfHistorySha256=hashlib.sha256(rows).hexdigest())

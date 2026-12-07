"""Replay a retained-profile 3.0.5 to 3.0.6 minor update on the host."""
import hashlib
from datetime import datetime
import json
import re
import runpy
from pathlib import Path, PureWindowsPath
import xml.etree.ElementTree as ET


OLD_MSI = '64fdc39111643fc27f09d8b8a12e743923431fc8fa9e308c6c999ad9cd916864'
OLD_CODE = '{95BD1649-54F2-59EC-B3F0-EDE0F324A54B}'
PRODUCT = '{49CDD0D7-6CB8-57BF-9755-A302B1363355}'
WORKER_COMPONENT = '{F052FE0B-7DAC-59E6-994A-150688FA69DE}'
TARGET_ARCHIVE = '045b08965d4706490e462d56253a62b7a1b094b31d1e1fc4374b8774a4e44cba'
TARGET_REVISION = '585aef446109c60de744f2f714b605a5a689c3d1'
# SHA-256 of the filename-to-digest map independently read from the pinned ZIP.
TARGET_FILES = 'c27cbcdeeaa8b4789ec5f1baa70b12490da04c08bec34f65e0c7160308f68aee'
EDITOR_SHA = '997c9b86dcffde71ab4ae053c6ea1b63b8bae243d4faa2fd0b050884f3cee3e7'
WORKER_SHA = 'caca1dcea7d6863cce85f63281569c7a817b0f93a76039750e0dc9dcf5e5ca4f'
STAGES = (('minor-active', 1603), ('minor-rollback', 1603), ('minor-update', 0))


def account_clock(snapshot):
    account, = snapshot['sync_account_status']
    return account['last_successful_sync_utc']


def profile_after_update(guarded):
    update = guarded['minorUpdate']
    before = guarded['rows']
    assert update['before'] == before == update['after']
    assert update['claimBefore'] == guarded['claimSha256'] == update['claimAfter']
    for member in ('profileId', 'databaseId'):
        identity = update[member + 'Before']
        assert isinstance(identity, int) and identity > 0 and identity == update[member + 'After']
    body = b'\xff\xd8new original after the installed Rust minor update\xff\xd9'
    digest = hashlib.sha256(body).hexdigest()
    photo = update['photo']
    assert PureWindowsPath(photo['path']) == PureWindowsPath(guarded['transfer']['path']).with_name('after-minor.jpg')
    assert photo['sha256'] == digest and photo['bytes'] == len(body)
    assert photo['ntfsId'] > 0 and photo['ntfsId'] != guarded['transfer']['ntfsId']
    assert update['uploads'] == [digest]
    after = update['afterTransfer']
    assert after == update['restart'] and set(after) == set(before)
    entries = after['sync_entries']
    assert entries[:-1] == before['sync_entries'] and entries[-1]['asset_id'] == 'after-minor-id'
    assert entries[-1]['relative_path'] == 'after-minor.jpg' and entries[-1]['file_size'] == len(body)
    assert entries[-1]['source_path'] == entries[-2]['source_path'] and entries[-1]['direction'] == 0
    for table in ('owned_albums', 'sync_timestamp_repairs'):
        assert after[table] == before[table]
    assert account_clock(after) > account_clock(before)
    initial, reopened = update['sessions']
    hidden = update['hidden']
    assert hidden['before'] == hidden['after'] and hidden['after']['hidden']
    assert hidden['before']['exclusiveReadError'] == 32 and hidden['afterQuit']['exclusiveReadError'] == 0
    assert update['pendingRename']['queuedInstalledPaths'] == []
    assert hidden['after']['editorPid'] > 0 and hidden['after']['workerPid'] == hidden['quit']['workerPid'] > 0
    assert PureWindowsPath(hidden['after']['worker']) == PureWindowsPath(guarded['guard']['session']['worker'])
    for session in (initial, reopened):
        assert session['editorPid'] > 0 and session['workerPid'] > 0 and session['quit']
        assert session['editorSha256'] == EDITOR_SHA and session['workerSha256'] == WORKER_SHA
        assert PureWindowsPath(session['profile']) == PureWindowsPath(guarded['destination'])
        for image in ('editor', 'worker'):
            assert PureWindowsPath(session[image]) == PureWindowsPath(guarded['guard']['session'][image])
    assert initial['editorPid'] != reopened['editorPid'] and initial['workerPid'] != reopened['workerPid']
    return after


def verify_actions(path, stage):
    raw = path.read_bytes()
    text = raw.decode('utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'cp1252')
    outcomes = re.findall(r'^Action ended [^\r\n]+?: (\w+)\. Return value (\d+)\.\r?$', text, re.MULTILINE)
    if stage == 'minor-active':
        assert ('RefuseActiveRust', '3') in outcomes and ('INSTALL', '3') in outcomes
        assert 'Quit the Rust desktop in every session before updating.' in text
        assert not any(action in ('InstallValidate', 'InstallFiles', 'InstallExecute') for action, _ in outcomes)
    elif stage == 'minor-rollback':
        assert outcomes.index(('InstallExecute', '1')) < outcomes.index(('TrialFailure', '3'))
        assert ('INSTALL', '3') in outcomes
        assert 'Requested private minor update rollback after InstallExecute.' in text
        failed = text.index('TrialFailure. Return value 3.')
        assert re.search(r'^Rollback:|: Rollback\. |Executing op: (?:FileRemove|FileCopy)\(', text[failed:], re.MULTILINE)
    else:
        assert stage == 'minor-update'
        assert outcomes.index(('InstallExecute', '1')) < outcomes.index(('InstallFinalize', '1'))
        assert ('INSTALL', '1') in outcomes and ('TrialFailure', '3') not in outcomes



def verify_directory(directory, result, old, updated):
    user = result['guardedImport']['minorUpdate']['directoryProbes']
    phases = [(name,phase) for name,_ in STAGES[1:] for phase in ('before','after')]
    assert [(p['stage'],p['phase']) for p in user] == phases
    for report in user:
        assert report['exit'] != 0 and '32' in report['error']
        expected = updated if (report['stage'],report['phase']) == phases[-1] else old
        assert report['workerSha256'] == expected['files']['immich-folder-watch-worker.exe']
    ids = set()
    for name, code in STAGES:
        probe = json.loads((directory / (name+'-directory-probe.json')).read_bytes())
        assert probe['stage'] == name and probe['directoryId'] > 0
        ids.add(probe['directoryId'])
        if name == 'minor-active':
            assert probe['directoryOpenError'] == 32 and not probe['actions']
            continue
        assert probe['directoryOpenError'] == 0 and probe['afterOpenError'] == 32
        assert probe['directoryAfter'] == probe['directoryId'] and probe['installerExit'] == code
        actions = {action['name'] for action in probe['actions']}
        assert {'InstallValidate','InstallExecute', 'TrialFailure' if code else 'InstallFinalize'} <= actions
        assert all(action['directoryOpenError'] == 32 for action in probe['actions'])
    assert len(ids) == 1


def verify_shortcut(directory, stage, attempt, result):
    """Compare the shell request with Windows Installer's own transaction timestamps."""
    ns = {'e':'http://schemas.microsoft.com/win/2004/08/events/event'}
    document = ET.fromstring((directory/(stage+'-events.xml')).read_bytes())
    pair = {}
    for event in document.findall('e:Event', ns):
        record = int(event.findtext('e:System/e:EventRecordID', namespaces=ns))
        code = event.findtext('e:System/e:EventID', namespaces=ns)
        if record < attempt['eventRecord'] or code not in ('1040','1042'):
            continue
        fields = [node.text for node in event.findall('e:EventData/e:Data', ns)]
        if fields[0] != r'C:\ifw-runtime\msi-state\minor\prototype.msi':
            continue
        when = event.find('e:System/e:TimeCreated', ns).get('SystemTime')
        assert code not in pair, 'Ambiguous installer transaction'
        pair[code] = (record, fields[1], datetime.fromisoformat(when))
    start, end = pair['1040'], pair['1042']
    requested = datetime.fromisoformat(attempt['requestedUtc'])
    assert start[0] == attempt['eventRecord'] and start[0] < end[0] and start[1] == end[1]
    assert start[2] <= requested <= end[2], 'The shell request fell outside the Windows Installer transaction'
    assert requested <= datetime.fromisoformat(attempt['returnedUtc'])
    assert attempt['session'] == result['session'] and attempt['userSid'] == result['userSid']
    assert attempt['explorerPid'] == result['explorerPid'] and attempt['shortcut'] == result['shortcut']
    transaction = dict(startRecord=start[0], endRecord=end[0], beginUtc=start[2].isoformat(), endUtc=end[2].isoformat())
    if 'launchError' in attempt:
        assert attempt['errorCode'] in (32, 1618) and 'editorPid' not in attempt
        return transaction
    expected = result['guardedImport']['guard']['session']
    assert attempt['editor'] == expected['editor'] and attempt['hwnd'] > 0 and attempt['editorPid'] > 0
    process_started = datetime.fromisoformat(attempt['editorStartedUtc'])
    assert attempt['quit'] and process_started >= requested
    if 'workerPid' in attempt:
        assert attempt['workerPid'] > 0 and attempt['worker'] == expected['worker']
        assert attempt['profile'] == result['privateRustProfile']
    else:
        assert 'os error 32' in attempt['label']
    return dict(transaction, processStartedDuringTransaction=process_started <= end[2])


def verify_bound(directory, inputs, result, package, sha):
    media = inputs['cutoverInputs']
    pins = media['minorUpdate']['boundClient']
    seal = json.loads((directory/'minor/client.json').read_bytes())
    client = 'immich-folder-watch-upgrade.exe'
    assert seal['unsealedSha256'] == pins['sha256'] == media['files']['minor-'+client]
    assert seal['compilerReceiptSha256'] == media['files']['minor-client-build.json']
    assert seal['sealedSha256'] == sha(directory/'minor'/client)
    assert seal['embeddedMsiSha256'] == package['sha256'] and seal['revision'] == pins['revision']
    observer = runpy.run_path(str(Path(__file__).with_name('cutover_events.py')))
    observed = result['guardedImport']['minorUpdate']['boundOverlap']
    shortcuts = media['minorUpdate'].get('shortcutStarts')
    if shortcuts:
        assert observed is None
    else:
        observation = json.loads((directory/'minor-bound-observation.json').read_bytes())
        assert all(observed[key] == value for key, value in observation.items())
    stages = [('minor-active',1),('minor-rollback',1603),('minor-update',0)]
    if not shortcuts and observation['completed']:
        stages.append(('minor-overlap',1603))
    for name, code in stages:
        detail = json.loads((directory/(name+'-client.json')).read_bytes())
        events = observer['records']((directory/(name+'-events.xml')).read_bytes())
        events = [event for event in events if event['recordId'] > detail['previousEvent']]
        assert detail['stage'] == name and detail['installerClientExit'] == code
        if name == 'minor-active':
            assert detail['workerDirectoryError'] is None
            assert any('Cannot reserve the installed Rust folder.' in s and '32' in s for s in detail['output'])
            assert not events
        else:
            assert detail['workerDirectoryError'] == 32
            assert 'MsiInstallProductW returned '+str(code) in detail['output']
            assert any(event['code'] in (1033,1035) and
                       event['data'][0] == observer['PRODUCT'] and event['data'][3] == str(code)
                       for event in events), events
            if name == 'minor-rollback':
                assert any(event['code'] == 1013 and 'Requested private minor update rollback after InstallExecute.'
                           in ' '.join(event['data']) for event in events), events
    if shortcuts:
        attempts = result['guardedImport']['minorUpdate']['shortcutStarts']
        assert set(attempts) == {'minor-rollback', 'minor-update'}
        for stage, attempt in attempts.items():
            verify_shortcut(directory, stage, attempt, result)
        return
    if not observation['completed']:
        assert observation.get('error') or ('clientExit' in observation and observation['clientExit'] != 1603)
        return
    batch, desktop = observed['batch'], observed['desktop']
    assert batch['sid'] == result['userSid'] and batch['session'] != desktop['session']
    assert desktop['session'] > 0
    if 'createError' in desktop:
        assert desktop['createError'] == 32
    else:
        assert desktop['hwnd'] > 0 and desktop['exit'] == 0
        if desktop['normalWatcher']:
            overlap = json.loads((directory/'minor-overlap-client.json').read_bytes())
            events = observer['records']((directory/'minor-overlap-events.xml').read_bytes())
            assert any(event['recordId'] > overlap['previousEvent'] and
                       'Quit the Rust desktop in every session before updating.' in ' '.join(event['data'])
                       for event in events)
        else:
            assert 'os error 32' in desktop['label']
    assert batch['exit'] != 0 and '32' in batch['error']
    assert PureWindowsPath(batch['profile']) == PureWindowsPath(result['privateRustProfile'])



def verify_installer(directory, inputs, result, old, sha, read_cabinet):
    pins = inputs['cutoverInputs']['minorUpdate']
    assert pins['sourceMsiSha256'] == old['sha256'] == OLD_MSI
    assert pins['sourcePackageCode'].upper() == old['packageCode'].upper() == OLD_CODE
    assert pins['targetArchiveSha256'] == TARGET_ARCHIVE and pins['targetRevision'] == TARGET_REVISION
    target = directory / 'minor'
    build = json.loads((target / 'build.json').read_bytes())
    assert build['archiveSha256'] == TARGET_ARCHIVE and build['revision'] == TARGET_REVISION
    assert sha(target / 'prototype.msi') == build['sha256'] == build['repeatedSha256']
    assert old['productCode'].upper() == build['productCode'].upper() == PRODUCT
    assert old['upgradeCode'].lower() == build['upgradeCode'].lower()
    assert old['version'] == '3.0.5' and build['version'] == '3.0.6'
    assert build['packageCode'].upper() != OLD_CODE
    manifest = json.dumps(build['files'], sort_keys=True, separators=(',', ':')).encode('ascii')
    assert hashlib.sha256(manifest).hexdigest() == TARGET_FILES
    read_cabinet(target / 'prototype.msi', build['files'])
    session = result['guardedImport']['guard']['session']
    for name, exit_code in STAGES:
        record = json.loads((directory / (name + '.json')).read_bytes())
        assert record['stage'] == name and record['actorSid'] == 'S-1-5-18'
        assert record['exitCode'] == exit_code
        expected = old if exit_code else build
        assert record['files'] == expected['files']
        for observed, package in ((record['before'], old), (record['after'], expected)):
            assert observed['productCode'].upper() == PRODUCT and observed['version'] == package['version']
            assert observed['packageCode'].upper() == package['packageCode'].upper()
            assert observed['workerComponent'].upper() == WORKER_COMPONENT
            assert PureWindowsPath(observed['workerPath']) == PureWindowsPath(session['worker'])
        if 'boundClient' not in pins or name == 'minor-active':
            verify_actions(directory / (name + '.log'), name)
    if 'directoryProbe' in pins:
        verify_directory(directory, result, old, build)
    if 'boundClient' in pins:
        verify_bound(directory, inputs, result, build, sha)
    return build

"""Exercise an advertised MSI shortcut and the retained profile as a local standard user."""
import argparse
from contextlib import closing
import ctypes
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import runpy
import sqlite3
import subprocess
import sys
import threading
import time


HERE = Path(__file__).resolve().parent
EXES = ('Start-Immich-Folder-Watch.exe', 'immich-folder-watch.exe', 'immich-folder-watch-worker.exe')
STAGES = ('install', 'repair', 'blocked', 'upgrade', 'uninstall')
WORKER_INVENTORY = dict(uploaded=0, downloaded=0, unchanged=2, pending=0, failed=0)
NAMES = ('01-before-repair.jpg', '02-after-refused-upgrade.jpg', '03-after-upgrade.jpg')
PHOTOS = [b'\xff\xd8Private MSI fixture ' + name.encode('ascii') + b'\xff\xd9' for name in NAMES]


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def read_json(path):
    return json.loads(path.read_bytes())


def wait_for(check, seconds, description):
    until = time.monotonic() + seconds
    while True:
        if result := check():
            return result
        if time.monotonic() >= until:
            raise TimeoutError(description)
        time.sleep(0.25)


def admin_stage(stage, work, state, *, expected_exit=None):
    if stage != 'install':
        (work / f'msi-{stage}.request').touch(exist_ok=False)
    diagnose_at = time.monotonic() + 75
    expected_start_by = None
    def receipt():
        nonlocal diagnose_at, expected_start_by
        for error in (state.parent/'msi-task-error.txt', state/'error.txt', state.parent/'vc-runtime-error.txt'):
            if error.is_file():
                raise RuntimeError(error.read_text(encoding='utf-8-sig', errors='replace')[-1600:])
        waiting_for_start = stage == 'install' and not (state/'started.json').is_file()
        runtime = state.parent/'vc-runtime.json'
        if waiting_for_start and expected_start_by is None and runtime.is_file():
            completed = read_json(runtime)
            if completed['signature'] != 'Valid' or completed['exitCode'] != 0:
                raise RuntimeError('The VC runtime did not complete its authenticated installation.')
            expected_start_by = time.monotonic() + 120
        if waiting_for_start and expected_start_by is not None and time.monotonic() >= expected_start_by:
            raise TimeoutError('The MSI task did not write started.json within 120 seconds of the verified VC installation.')
        if waiting_for_start and time.monotonic() >= diagnose_at:
            diagnose_at = float('inf')
            query = subprocess.run(['schtasks', '/query', '/tn', 'IFWPrototypeInstaller', '/fo', 'LIST', '/v'],
                                   capture_output=True, timeout=15)
            # Only the named fixture task is queried. Filter the English guest's fields before saving.
            fields = {}
            for line in query.stdout.decode('oem', errors='replace').splitlines():
                key, sep, value = line.partition(':')
                if sep and key.strip() in ('Status', 'Last Result', 'Last Run Time'):
                    fields[key.strip()] = value.strip()
            diag = dict(queryExit=query.returncode, task=fields, runtimeReceipt=runtime.is_file())
            (work/'msi-task-diagnostic.json').write_text(json.dumps(diag), encoding='utf-8')
            raw = fields.get('Last Result', '')
            try:
                status = int(raw, 0)
            except ValueError:
                status = None
            if fields.get('Status') == 'Ready' and status not in (0, None) and not 0x41300 <= status <= 0x41308:
                raise RuntimeError(f'The fixed MSI task stopped before creating its result directory: {diag}')
        path = state / (stage + '.json')
        return read_json(path) if path.is_file() else None
    result = wait_for(receipt, 780 if stage == 'install' else 180, 'Missing MSI receipt for ' + stage)
    assert result['actorSid'] == 'S-1-5-18' and result['stage'] == stage
    if expected_exit is None:
        assert (result['exitCode'] != 0) == (stage in ('blocked', 'blocked-worker')), result
    else:
        assert result['exitCode'] == expected_exit, result
    return result


def powershell(action, editor, profile, pid=None, clock=None, unchanged=None):
    args = ['powershell.exe', '-NoLogo', '-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
            '-File', str(HERE/'prototype_msi_user.ps1'), '-Action', action, '-Editor', str(editor), '-Profile', str(profile)]
    if pid is not None:
        args += ['-WorkerId' if action == 'standalone' else '-EditorId', str(pid)]
    if clock:
        args += ['-Clock', clock]
    if unchanged is not None:
        args += ['-Unchanged', str(unchanged)]
    result = subprocess.run(args, capture_output=True, timeout=100)
    if result.returncode:
        raise RuntimeError(f'{action} observer failed: {result.stderr.decode(errors="replace")[-1600:]}')
    return json.loads(result.stdout)


def shortcut_target(link):
    """Resolve the installed component of the advertised .lnk through Windows Installer."""
    msi = ctypes.windll.msi
    product, feature, component = (ctypes.create_unicode_buffer(39) for _ in range(3))
    error = msi.MsiGetShortcutTargetW(str(link), product, feature, component)
    if error:
        raise OSError(error, 'Cannot read the MSI shortcut target.')
    target = ctypes.create_unicode_buffer(32768)
    size = ctypes.c_uint(len(target))
    install_state = msi.MsiGetComponentPathW(product, component, target, ctypes.byref(size))
    if install_state != 3:
        raise ValueError(f'The shortcut component is not installed locally ({install_state}).')
    return dict(productCode=product.value, feature=feature.value, component=component.value,
                target=target.value, path=str(link))


def installed(generation, editor, link, state):
    build = read_json(state/generation/'build.json')
    images = {name: sha(editor.with_name(name)) for name in EXES}
    assert images == {name: build['files'][name] for name in EXES}
    revision = editor.with_name('REVISION.txt').read_text('ascii').strip()
    assert revision == build['revision']
    entry = shortcut_target(link)
    assert entry['productCode'].upper() == build['productCode'].upper()
    assert Path(entry['target']) == editor.with_name(EXES[0])
    return dict(revision=revision, productCode=entry['productCode'], images=images, entry=entry)


def prepare_profile(worker, profile, media, peer, key):
    if profile.exists():
        raise FileExistsError('Expected a new disposable default profile.')
    media.mkdir()
    def call(command, draft=None):
        run = subprocess.run([worker, '--profile', str(profile), command], text=True, encoding='utf-8',
                             input=json.dumps(draft) if draft is not None else '', capture_output=True, timeout=40)
        if run.returncode:
            raise RuntimeError('The installed worker could not ' + command + ' the private profile.')
        return json.loads(run.stdout)
    draft = call('describe')
    assert not draft['sources'] and not draft['hasApiKey']
    url = f'http://127.0.0.1:{peer.server_port}/api'
    saved = call('save', dict(draft, serverUrl=url, allowInsecureHttp=True, apiKey=key, batchIntervalSeconds=1,
                              localization=dict(draft['localization'], language='en'),
                              sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])]))
    assert saved['hasApiKey'] and saved['sources'][0]['path'] == str(media) and saved['serverUrl'] == url
    assert saved['localization']['language'] == 'en' and call('describe')['localization']['language'] == 'en'


def snapshot(profile, media):
    database = profile/'active/sync-state.db'
    uri = database.as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True, timeout=3)) as db:
        db.execute('BEGIN')
        rows = [list(row) for row in db.execute('SELECT rowid, relative_path, asset_id, direction, status, '
                                                'last_synchronized_at_utc FROM sync_entries ORDER BY relative_path')]
        clocks = [clock for clock, in db.execute('SELECT last_successful_sync_utc FROM sync_account_status')]
    return dict(databaseId=database.stat().st_ino, configSha256=sha(profile/'active/config.yaml'), rows=rows,
                clocks=clocks, originals={p.name:[p.stat().st_ino, sha(p)] for p in media.iterdir()})


def transfer(profile, media, peer, index):
    (media/NAMES[index]).write_bytes(PHOTOS[index])
    expected = ['msi-photo-' + str(i + 1) for i in range(index + 1)]
    def committed():
        if peer.uploads != PHOTOS[:index + 1]:
            return None
        value = snapshot(profile, media)
        if ([r[2] for r in value['rows']] == expected and len(value['clocks']) == 1
                and all(r[3:5] == [0, 0] for r in value['rows'])):
            return value
        return None
    return wait_for(committed, 90, f'The watcher did not commit exactly {index + 1} distinct uploads.')


def standalone_refusal(editor, profile, media, link, work, state, old, previous):
    observer = runpy.run_path(str(state.parent/'prototype-msi/upload_new_stop.py'))
    argv = [editor.with_name(EXES[2]), '--profile', profile]
    with observer['monitoring'](argv, None) as (worker, reports):
        baseline = observer['wait_report'](reports, lambda r: r['unchanged'] == 2 and not r['pending'], timeout=60)
        inventory = {key: baseline[key] for key in WORKER_INVENTORY}
        assert inventory == WORKER_INVENTORY and snapshot(profile, media) == previous
        before = powershell('standalone', editor, profile, worker.pid)
        stage = admin_stage('blocked-worker', work, state, expected_exit=1603)
        after = powershell('standalone', editor, profile, worker.pid)
        assert worker.poll() is None and before == after
        assert stage['workerPidBefore'] == stage['workerPidAfter'] == worker.pid
        retained = installed('old', editor, link, state)
        assert retained == old
        history = snapshot(profile, media)
        assert history == previous
        stopped = observer['stop'](worker)
        assert stopped == 0
    final = snapshot(profile, media)
    assert final == previous
    return stage, dict(before=before, after=after, inventory=inventory, installed=retained,
                       history=history, afterStop=final, stopExit=stopped)


def trial(editor, work, spec, *, update=False):
    profile = Path(os.environ['LOCALAPPDATA'])/'immich-folder-watch-prototype'
    state = Path(r'C:\ifw-runtime\msi-state')
    identity = powershell('identity', editor, profile)
    link = Path(identity['shortcut'])
    request = 'msi-install.request' if spec.get('msiSystemUcrt') else 'install-vc-runtime.request'
    (work/request).touch(exist_ok=False)
    stages = {'install': admin_stage('install', work, state)}
    guarded = update and 'processGuard' in read_json(state/'new/build.json')
    generations = {'old': installed('old', editor, link, state)}
    media = work/'MSI test photos'
    fixture = runpy.run_path(str(HERE/'worker_flow.py'))
    class Peer(fixture['Peer']):
        def accept_original(self, body):
            if body not in PHOTOS:
                return self.respond(400, {})
            self.server.uploads.append(body)
            return self.respond(201, {'id': 'msi-photo-' + str(PHOTOS.index(body) + 1)})
    history, sessions = {}, {}
    with ThreadingHTTPServer(('127.0.0.1', 0), Peer) as peer:
        peer.uploads = []
        serving = threading.Thread(target=peer.serve_forever)
        serving.start()
        try:
            prepare_profile(editor.with_name(EXES[2]), profile, media, peer, fixture['KEY'])
            for phase in ('installed','repaired','upgraded','restarted'):
                if phase == 'repaired':
                    stages['repair'] = admin_stage('repair', work, state)
                    assert installed('old', editor, link, state) == generations['old']
                if phase == 'upgraded':
                    stages['upgrade'] = admin_stage('upgrade', work, state)
                    generations['new'] = installed('new', editor, link, state)
                    assert generations['new']['revision'] == spec['sourceRevision']
                    assert {name:generations['new']['images'][name] for name in EXES[1:]} == spec['packageExecutables']
                if phase == 'restarted' and update:
                    stages['repair-update'] = admin_stage('repair-update', work, state)
                    assert installed('new', editor, link, state) == generations['new']
                count = len(peer.uploads)
                ui = powershell('open', editor, profile, unchanged=count)
                pid = ui['editorPid']
                try:
                    if phase != 'installed':
                        previous = list(history.values())[-1]
                        assert snapshot(profile, media) == previous
                        assert powershell('inspect', editor, profile, pid, previous['clocks'][0])['workerPid'] == ui['workerPid']
                    if phase == 'repaired':
                        stages['blocked'] = admin_stage('blocked', work, state)
                        assert installed('old', editor, link, state) == generations['old']
                        alive = powershell('inspect', editor, profile, pid, previous['clocks'][0])
                        assert alive['workerPid'] == ui['workerPid']
                        ui['afterRefusal'] = alive
                    if phase == 'restarted':
                        history[phase] = snapshot(profile, media)
                    else:
                        history[phase] = transfer(profile, media, peer, count)
                finally:
                    value = history.get(phase, {})
                    clocks = value.get('clocks', [])
                    ui['quit'] = powershell('quit', editor, profile, pid, clocks[0] if clocks else None)
                assert ui['quit']['workerPid'] == ui['workerPid']
                assert snapshot(profile, media) == history[phase]
                sessions[phase] = ui
                if phase == 'repaired' and guarded:
                    stages['blocked-worker'], sessions['standalone'] = standalone_refusal(
                        editor, profile, media, link, work, state, generations['old'], history[phase])
                    assert peer.uploads == PHOTOS[:2]
            stages['uninstall'] = admin_stage('uninstall', work, state)
            assert not link.exists() and not editor.parent.exists()
            history['uninstalled'] = snapshot(profile, media)
            assert history['uninstalled'] == history['restarted'] and peer.uploads == PHOTOS
        finally:
            peer.shutdown()
            serving.join()
    return dict(**identity, sourceRevision=spec['sourceRevision'], sha256=spec['packageExecutables'],
                architecture=platform.machine(), standardUser=True, sessions=sessions, stages=stages,
                generations=generations, profile=str(profile), history=history,
                uploadedSha256=[hashlib.sha256(body).hexdigest() for body in peer.uploads])


def verify_standalone(result):
    evidence = result['sessions']['standalone']
    receipt = result['stages']['blocked-worker']
    old = result['generations']['old']
    before = evidence['before']
    assert before == evidence['after']
    assert before['startedUtc'] and type(before['workerPid']) is int and before['workerPid'] > 0
    assert before['session'] == result['session'] and before['userSid'] == result['userSid']
    assert before['profile'] == result['profile']
    assert PureWindowsPath(before['worker']) == PureWindowsPath(old['entry']['target']).parent/EXES[2]
    for key in ('workerPidBefore', 'workerPidAfter'):
        assert type(receipt[key]) is int and receipt[key] == before['workerPid']
    assert receipt['exitCode'] == 1603
    assert receipt['refusal'] == 'Quit the Rust prototype in every session before changing this installation.'
    assert receipt['eventProvider'] == result['stages']['blocked']['eventProvider']
    assert evidence['inventory'] == WORKER_INVENTORY
    assert type(evidence['stopExit']) is int and evidence['stopExit'] == 0
    assert evidence['installed'] == old
    assert evidence['history'] == evidence['afterStop'] == result['history']['repaired']


def verify_images(inputs, old, new):
    # A UI-only or Linux-only change can leave either or both Windows binaries identical.
    # Require both exact manifests. Historical runs without these pins retain the original test.
    if 'candidateImages' in inputs:
        assert 'candidate_msi_pair.py' in inputs['msiBuildInputs']
        assert inputs['candidateImages'] == {'old': old['images'], 'new': new['images']}
        assert set(old['images']) == set(new['images']) == set(EXES)
        assert all(new['images'][name] == inputs['files']['app/'+name] for name in EXES[1:])
    else:
        assert old['images'][EXES[1]] != new['images'][EXES[1]] and old['images'][EXES[2]] != new['images'][EXES[2]]


def verify_inventory(ui, count):
    """Reconstruct the localized row, allowing an optional zero deletion count."""
    english = ('uploaded', 'downloaded', 'unchanged', 'pending', 'deleted', 'failed')
    german = ('hochgeladen', 'heruntergeladen', 'unverändert', 'ausstehend', 'gelöscht', 'fehlgeschlagen')
    labels = {'Last scan': english, 'Letzter Durchlauf': german}
    assert ui.get('scanHeading') in labels
    counts = (0, 0, count, 0, 0, 0)
    for words, key in ((english, 'inventory'), (labels[ui['scanHeading']], 'overview')):
        fields = [f'{n} {name}' for n, name in zip(counts, words, strict=True)]
        if ' deleted  ·  ' not in ui['inventory']:
            del fields[4]
        assert ui[key] == '  ·  '.join(fields)


def verify(inputs, desktop, result):
    """Validate phase evidence and asset identities again after the guest is stopped."""
    assert result['explorerPid'] == desktop['explorer'] and result['userSid'] == desktop['sid']
    assert result['session'] == desktop['session'] and result['sourceRevision'] == inputs['revision']
    old, new = (result['generations'][key] for key in ('old', 'new'))
    assert old['productCode'] != new['productCode'] and old['revision'] != new['revision']
    assert new['revision'] == inputs['revision']
    assert result['sha256'] == {name:new['images'][name] for name in EXES[1:]}
    verify_images(inputs, old, new)
    for generation in (old, new):
        entry = generation['entry']
        assert entry['path'] == result['shortcut'] and entry['productCode'] == generation['productCode']
        assert PureWindowsPath(entry['target']).name == EXES[0]
    assert old['entry']['target'] == new['entry']['target']
    update = 'old.msi' in inputs['msiBuildInputs']
    phases = (*STAGES[:-1], 'repair-update', 'uninstall') if update else STAGES
    paired = 'candidate_msi_pair.py' in inputs['msiBuildInputs']
    guarded = paired and 'upload_new_stop.py' in inputs['msiBuildInputs']
    assert ('standalone' in result['sessions']) == guarded
    if guarded:
        phases = ('install', 'repair', 'blocked', 'blocked-worker', 'upgrade', 'repair-update', 'uninstall')
    assert set(result['stages']) == set(phases)
    if guarded:
        verify_standalone(result)
    for stage in phases:
        receipt = result['stages'][stage]
        assert receipt['stage'] == stage and receipt['actorSid'] == 'S-1-5-18'
        assert (receipt['exitCode'] != 0) == (stage in ('blocked', 'blocked-worker'))
        if stage == 'uninstall':
            assert not receipt['files']
        else:
            images = new['images'] if stage in ('upgrade', 'repair-update') else old['images']
            assert all(receipt['files'][name].lower() == digest for name, digest in images.items())
    history = result['history']
    assert history['uninstalled'] == history['restarted'] == history['upgraded']
    assert result['uploadedSha256'] == [hashlib.sha256(body).hexdigest() for body in PHOTOS]
    for count, phase in enumerate(('installed','repaired','upgraded','restarted')):
        ui, snapshot = result['sessions'][phase], history[phase]
        if 'scanHeading' in ui or 'overview' in ui:
            verify_inventory(ui, count)
        else:
            # Original English-only receipts did not include a separate visible row.
            assert ui['inventory'] == f'0 uploaded  ·  0 downloaded  ·  {count} unchanged  ·  0 pending  ·  0 failed'
        assert ui['profile'] == result['profile'] and ui['session'] == desktop['session']
        directory = PureWindowsPath(new['entry']['target']).parent
        assert PureWindowsPath(ui['editor']) == directory/EXES[1] and PureWindowsPath(ui['worker']) == directory/EXES[2]
        closed = ui['quit']
        assert closed['quit'] and closed['editorPid'] == ui['editorPid'] and closed['workerPid'] == ui['workerPid']
        assert len(snapshot['clocks']) == 1 and snapshot['clocks'][0] in closed['clockLabel']
        n = min(count + 1, len(PHOTOS))
        assert [row[1:5] for row in snapshot['rows']] == [[name, f'msi-photo-{i+1}', 0, 0] for i, name in enumerate(NAMES[:n])]
        assert snapshot['databaseId'] == history['installed']['databaseId'] != 0
        assert snapshot['configSha256'] == history['installed']['configSha256']
        for i, name in enumerate(NAMES[:n]):
            assert snapshot['originals'][name][0] and snapshot['originals'][name][1] == result['uploadedSha256'][i]
    for left, right in [('installed','repaired'), ('repaired','upgraded')]:
        before, after = history[left], history[right]
        assert after['rows'][:-1] == before['rows'] and after['clocks'][0] > before['clocks'][0]
        assert all(after['originals'][name] == info for name, info in before['originals'].items())
    kept = result['sessions']['repaired']
    assert kept['editorPid'] == kept['afterRefusal']['editorPid'] and kept['workerPid'] == kept['afterRefusal']['workerPid']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if (sys.platform != 'win32' or platform.machine().upper() != 'AMD64' or ctypes.windll.shell32.IsUserAnAdmin()
            or os.environ['USERNAME'].lower() != 'ifw-ui' or os.environ['COMPUTERNAME'].upper() != 'IFW-DESKTOP-QA'):
        parser.error('Run in the disposable standard-user x64 desktop.')
    expected = Path(os.environ['ProgramW6432'])/'Immich Folder Watch Rust Prototype'/EXES[1]
    spec = read_json(HERE/'manifest.json')
    assert args.editor == expected and spec['mode'] == 'prototype-msi'
    assert args.output.parent == Path(r'C:\ifw-ui')
    if Path('C:/ifw-runtime/prototype-msi/service-portable.json').is_file():
        report = runpy.run_path(str(HERE/'service_migration_portable.py'))['user_trial'](args.output.parent, spec)
    elif Path('C:/ifw-runtime/prototype-msi/service-successor.json').is_file():
        report = runpy.run_path(str(HERE/'service_migration_candidate.py'))['user_trial'](args.output.parent, spec)
    elif Path('C:/ifw-runtime/prototype-msi/legacy-service.msi').is_file():
        report = runpy.run_path(str(HERE/'service_migration.py'))['user_trial'](globals(), args.output.parent, spec)
    elif Path('C:/ifw-runtime/prototype-msi/old.msi').is_file():
        report = trial(expected, args.output.parent, spec, update=True)
    elif Path('C:/ifw-runtime/prototype-msi/NativeEventLog.wxs').is_file():
        report = runpy.run_path(str(HERE/'prototype_msi_events.py'))['user_trial'](globals(), expected, args.output.parent, spec)
    else:
        report = trial(expected, args.output.parent, spec)
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')


if __name__ == '__main__':
    main()

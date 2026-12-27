"""Observe a single installed transfer on each side of the optional MSI reboot."""
import argparse
import ctypes
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import runpy
import sys
import threading

if not __debug__:
    raise RuntimeError('The reboot observer requires assertions.')

HERE = Path(__file__).resolve().parent
USER = runpy.run_path(str(HERE/'prototype_msi_user.py'))
WORK = Path('C:/ifw-ui')
STATE = Path('C:/ifw-runtime/msi-state')
FIRST = WORK/'msi-reboot-before.json'
MEDIA = WORK/'MSI test photos'
EXES, PHOTOS, NAMES = (USER[k] for k in ('EXES', 'PHOTOS', 'NAMES'))
snapshot, read, shell = (USER[k] for k in ('snapshot', 'read_json', 'powershell'))


def admin_result(name):
    def poll():
        for path in (STATE/'error.txt', STATE.parent/'msi-task-error.txt'):
            if path.exists():
                raise RuntimeError('Protected MSI observer failed. Preserve the private diagnostic.')
        path = STATE/(name+'.json')
        return read(path) if path.is_file() else None
    row = USER['wait_for'](poll, 300, 'Missing protected receipt for ' + name)
    assert row['stage'] == name and row['actorSid'] == 'S-1-5-18'
    return row


def transfer(editor, profile, peer, previous):
    index = int(previous is not None)
    ui = shell('open', editor, profile, unchanged=index)
    pid = ui['editorPid']
    current = None
    try:
        if previous:
            assert not peer.uploads and snapshot(profile, MEDIA) == previous
            check = shell('inspect', editor, profile, pid, previous['clocks'][0])
            assert check['workerPid'] == ui['workerPid']
        (MEDIA/NAMES[index]).write_bytes(PHOTOS[index])
        def committed():
            if peer.uploads != [PHOTOS[index]]:
                return None
            value = snapshot(profile, MEDIA)
            expected = [[name, f'msi-photo-{i+1}', 0, 0] for i, name in enumerate(NAMES[:index+1])]
            if [r[1:5] for r in value['rows']] == expected and len(value['clocks']) == 1:
                return value
            return None
        current = USER['wait_for'](committed, 90, 'One exact new upload expected')
    finally:
        ui['quit'] = shell('quit', editor, profile, pid, current['clocks'][0] if current else None)
    assert snapshot(profile, MEDIA) == current and peer.uploads == [PHOTOS[index]]
    return ui, current


def observe(editor, spec, resume):
    """Reuse the original profile and loopback endpoint across a real Windows restart."""
    profile = Path(os.environ['LOCALAPPDATA'])/'immich-folder-watch-prototype'
    identity = shell('identity', editor, profile)
    link = Path(identity['shortcut'])
    stages = {}
    report = dict(**identity, stages=stages, profile=str(profile), architecture=platform.machine(),
                  sourceRevision=spec['sourceRevision'], sha256=spec['packageExecutables'],
                  msiReboot=True, standardUser=True, phase='after' if resume else 'before')
    previous, port = None, 0
    if resume:
        first = read(FIRST)
        assert first['restartRequired'] is True and first['userSid'] == identity['userSid']
        assert first['stages']['upgrade'] == read(STATE/'upgrade.json')
        report['before'] = first
        port = first['peerPort']
        assert 1024 <= port <= 65535
        stages['resume'] = admin_result('resume')
        assert stages['resume']['boot'] > first['stages']['upgrade']['boot']
        previous = first['history']
        report['priorToLaunch'] = snapshot(profile, MEDIA)
        assert report['priorToLaunch'] == previous
    else:
        (WORK/'msi-install.request').touch(exist_ok=False)
        stages['install'] = USER['admin_stage']('install', WORK, STATE)
    report['generation'] = USER['installed']('new' if resume else 'old', editor, link, STATE)
    fixture = runpy.run_path(str(HERE/'worker_flow.py'))
    class Peer(fixture['Peer']):
        def accept_original(self, body):
            if body not in PHOTOS:
                return self.respond(400, {})
            self.server.uploads.append(body)
            return self.respond(201, {'id': 'msi-photo-' + str(PHOTOS.index(body)+1)})
    with ThreadingHTTPServer(('127.0.0.1', port), Peer) as peer:
        peer.uploads = []
        report['peerPort'] = peer.server_port
        serving = threading.Thread(target=peer.serve_forever)
        serving.start()
        try:
            if not resume:
                USER['prepare_profile'](editor.with_name(EXES[2]), profile, MEDIA, peer, fixture['KEY'])
            report['ui'], report['history'] = transfer(editor, profile, peer, previous)
        finally:
            peer.shutdown()
            serving.join()
        report['uploads'] = [hashlib.sha256(body).hexdigest() for body in peer.uploads]
    if resume:
        stages['uninstall'] = USER['admin_stage']('uninstall', WORK, STATE)
        assert not editor.parent.exists() and not link.exists()
    else:
        (WORK/'msi-upgrade.request').touch(exist_ok=False)
        stages['upgrade'] = admin_result('upgrade')
        report['restartRequired'] = stages['upgrade']['exitCode'] == 3010
    report['afterTransaction'] = snapshot(profile, MEDIA)
    assert report['afterTransaction'] == report['history']
    return report


def verify_phase(inputs, desktop, row, resume):
    assert inputs['trial'] == 'prototype-msi' and inputs['msiReboot'] is inputs['msiSystemUcrt'] is True
    assert row['msiReboot'] is row['standardUser'] is True and row['architecture'] == 'AMD64'
    assert row['phase'] == ('after' if resume else 'before') and row['sourceRevision'] == inputs['revision']
    assert row['sha256'] == {name: inputs['files']['app/'+name] for name in EXES[1:]}
    assert row['explorerPid'] == desktop['explorer'] and row['userSid'] == desktop['sid']
    assert row['session'] == desktop['session'] > 0 and desktop['logonCleanup'] is True
    assert type(desktop['boot']) is int and desktop['boot'] > 0
    assert set(row['stages']) == ({'resume', 'uninstall'} if resume else {'install', 'upgrade'})
    for name, stage in row['stages'].items():
        assert stage['stage'] == name and stage['actorSid'] == 'S-1-5-18' and stage['boot'] == desktop['boot']
        if name != 'resume':
            assert stage['exitCode'] == (3010 if name == 'upgrade' else 0)
    gen = row['generation']
    assert gen['images'] == inputs['candidateImages']['new' if resume else 'old']
    assert gen['entry']['path'] == row['shortcut'] and gen['entry']['productCode'] == gen['productCode']
    directory = PureWindowsPath(r'C:\Program Files\Immich Folder Watch Rust Prototype')
    assert PureWindowsPath(gen['entry']['target']) == directory/EXES[0]
    assert PureWindowsPath(row['profile']).name == 'immich-folder-watch-prototype'
    assert type(row['peerPort']) is int and 1024 <= row['peerPort'] <= 65535
    ui, history = row['ui'], row['history']
    USER['verify_inventory'](ui, int(resume))
    for observation in (ui, ui['quit']):
        assert observation['session'] == row['session'] and observation['profile'] == row['profile']
        for field, binary in [('editor', EXES[1]), ('worker', EXES[2])]:
            assert PureWindowsPath(observation[field]) == directory/binary
            assert observation[field+'Pid'] == ui[field+'Pid'] > 0
    assert ui['quit']['quit'] is True and history == row['afterTransaction']
    assert len(history['clocks']) == 1 and history['clocks'][0] in ui['quit']['clockLabel']
    count = 2 if resume else 1
    assert row['uploads'] == [hashlib.sha256(PHOTOS[count-1]).hexdigest()]
    assert history['databaseId'] > 0 and set(history['originals']) == set(NAMES[:count])
    assert [r[1:5] for r in history['rows']] == [[name, f'msi-photo-{i+1}', 0, 0]
                                                  for i, name in enumerate(NAMES[:count])]
    for i, name in enumerate(NAMES[:count]):
        identity, digest = history['originals'][name]
        assert identity > 0 and digest == hashlib.sha256(PHOTOS[i]).hexdigest()


def verify_before(inputs, desktop, result):
    """Validate the initial standard-account record before the host accepts a restart."""
    system = runpy.run_path(str(HERE/'prototype_msi_reboot.py'))
    verify_phase(inputs, desktop, result, False)
    old, new = result['generation']['revision'], inputs['revision']
    assert result['restartRequired'] is True and new in system['PREDECESSORS']
    assert old == system['PREDECESSORS'][new]
    for which, stage, revision in [('old', 'install', old), ('new', 'upgrade', new)]:
        version, digest = system['INSTALLERS'][revision]
        record = result['stages'][stage]
        assert record['msiSha256'] == inputs['msiBuildInputs'][which+'.msi'] == digest
        assert record['after'][which]['version'] == version
    system['require_restart'](result['stages']['upgrade'])


def verify(inputs, desktop, result):
    """Compare the second transfer with the first session and its retained SQLite rows."""
    verify_phase(inputs, desktop, result, True)
    first = result['before']
    assert first['restartRequired'] is True and desktop['boot'] > first['stages']['upgrade']['boot']
    assert result['generation']['revision'] == inputs['revision']
    USER['verify_images'](inputs, first['generation'], result['generation'])
    for name in ('shortcut', 'profile', 'peerPort', 'sourceRevision', 'userSid'):
        assert first[name] == result[name]
    before, after = first['history'], result['history']
    assert result['priorToLaunch'] == before and before['rows'] == after['rows'][:-1]
    assert before['originals'][NAMES[0]] == after['originals'][NAMES[0]]
    assert before['databaseId'] == after['databaseId'] and before['configSha256'] == after['configSha256']
    assert before['clocks'][0] < after['clocks'][0]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--resume', action='store_true')
    args = parser.parse_args()
    if (sys.platform != 'win32' or platform.machine() != 'AMD64' or ctypes.windll.shell32.IsUserAnAdmin()
            or os.environ['USERNAME'].lower() != 'ifw-ui' or os.environ['COMPUTERNAME'].upper() != 'IFW-DESKTOP-QA'):
        parser.error('Expected the disposable standard-user x64 desktop.')
    spec = read(HERE/'manifest.json')
    assert spec['mode'] == 'prototype-msi' and spec['msiReboot'] is spec['msiSystemUcrt'] is True
    assert args.editor == Path(os.environ['ProgramW6432'])/'Immich Folder Watch Rust Prototype'/EXES[1]
    assert args.output.parent == WORK and (args.output == FIRST) == (not args.resume)
    report = observe(args.editor, spec, args.resume)
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')

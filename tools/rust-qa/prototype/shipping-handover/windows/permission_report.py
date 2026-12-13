"""Exercise a single refused API permission per private Windows editor profile."""
import argparse
from contextlib import closing
import ctypes
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import runpy
import secrets
import sqlite3
import subprocess
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer

HERE = Path(__file__).resolve().parent
PROTO = HERE if (HERE / 'worker_flow.py').is_file() else HERE.parents[1]
PROBES = {
    'album.update': ('PATCH', '/api/albums/not-a-valid-id', 'Update albums'),
    'asset.download': ('GET', '/api/assets/not-a-valid-id/original', 'Download assets'),
    'asset.read': ('POST', '/api/search/metadata', 'Read assets'),
}
PHASES = ('optional', 'blocked', 'reopened')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def history(profile, photo):
    db_path = profile / 'active/sync-state.db'
    with closing(sqlite3.connect(db_path.as_uri() + '?mode=ro', uri=True)) as db:
        db.row_factory = sqlite3.Row
        row, = db.execute('SELECT rowid,source_path,relative_path,asset_id,last_synchronized_at_utc,'
                          'file_size,direction,status FROM sync_entries')
        (clock,), = db.execute('SELECT last_successful_sync_utc FROM sync_account_status')
    return dict(row=dict(row), clock=clock, fileId=str(photo.stat().st_ino), sha256=digest(photo))


def fixture(oracle, permission, gate, private_reply, delayed_key):
    method, path, _ = PROBES[permission]

    class Peer(oracle['Peer']):
        def wait_for_edit(self):
            waiting = gate / 'waiting'
            if not (gate / 'arm').exists() or waiting.exists():
                return True
            waiting.touch()
            deadline = time.monotonic() + 40
            while not (gate / 'resume').exists():
                if time.monotonic() >= deadline:
                    return False
                time.sleep(.05)
            return True

        def dispatch(self):
            key = self.headers.get('x-api-key')
            if key == delayed_key:
                return self.server.delayed_inspection(self, oracle['KEY'], gate, super().request)
            if (self.command, self.path) != (method, path) or key != oracle['KEY']:
                return super().request()
            body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
            if permission == 'asset.read' and json.loads(body) != {'isNotInAlbum': True, 'size': 1}:
                return self.respond(400, {})
            if not self.wait_for_edit():
                return self.respond(503, {})
            self.server.denials += 1
            return self.respond(403, {'message': private_reply})

        do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = dispatch

    return Peer


def observer_script():
    # Keep the shared observer off the Windows command line in both guest trials.
    controls = str(HERE / 'launch_controls.ps1').replace("'", "''")
    host = runpy.run_path(str(PROTO / 'windows_editor.py'))['EDITOR_HOST']
    # Restrict every shared keyboard event to the same top-level window as the clicks.
    original = 'public static bool Active(uint pid) {return Owner(GetForegroundWindow())==pid;}'
    if host.count(original) != 1:
        raise ValueError('The shared editor input guard changed. Review the permission observer.')
    host = host.replace(original, 'public static IntPtr PermissionTarget;\n'
                        '    public static bool Active(uint pid) {return Foreground(pid,PermissionTarget);}')
    return (host
            + f"\n. ([ScriptBlock]::Create([IO.File]::ReadAllText('{controls}')))\n"
            + (HERE / 'permission_report.ps1').read_text('ascii'))


def guest_trial(work, profile, folder, case, win, describe, *, permission='album.update', fresh=False):
    oracle = runpy.run_path(str(PROTO / 'worker_flow.py'))
    private_reply, delayed_key = secrets.token_hex(18), secrets.token_hex(10)
    gate = profile.parent / 'delayed-permission'
    gate.mkdir()
    method, path, operation = PROBES[permission]
    peer_class = fixture(oracle, permission, gate, private_reply, delayed_key)
    photo = folder / 'optional-permission.jpg'
    if fresh:
        photo.write_bytes(oracle['PHOTO'])
        original_id = str(photo.stat().st_ino)

    def safe(data):
        if any(value in data for value in (private_reply, oracle['KEY'], oracle['INVALID_KEY'], delayed_key)):
            raise RuntimeError('The observer received a private fixture value in an ordinary diagnostic') from None

    def source(state, recursive):
        item, = state['sources']
        assert item['path'] == str(folder) and item['mode'] == 'uploadAll'
        assert item['albumName'] == '' and item['includeSubdirectories'] == recursive
        assert not item['deleteAfterUpload']

    observer = observer_script()
    with ThreadingHTTPServer(('127.0.0.1', 0), peer_class) as peer:
        peer.denials, peer.rejected_key_requests, peer.uploads = 0, 0, []
        peer.delayed_requests = []
        if fresh:
            peer.delayed_inspection = runpy.run_path(str(PROTO / 'windows_live_apply.py'))['delayed_inspection']
        serving = threading.Thread(target=peer.serve_forever)
        serving.start()
        try:
            state = describe()
            state.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True,
                         apiKey=oracle['KEY'], localization=dict(state['localization'], language='en'),
                         sources=[dict(path=str(folder), mode='uploadAll', albumName='', extensions=['.jpg'],
                                       includeSubdirectories=False)])
            result = subprocess.run([work / win['WORKER'], '--profile', profile, 'save'], input=json.dumps(state),
                                    capture_output=True, encoding='utf-8', timeout=30, check=True)
            safe(result.stdout + result.stderr)
            initial = describe()
            source(initial, False)
            reports = {}
            for phase in PHASES:
                start = peer.denials
                env = dict(os.environ, IFW_EDITOR_PROFILE=str(profile), IFW_EDITOR_EXE=str(work / win['GUI']),
                           IFW_TEST_FOLDER=str(folder), IFW_PERMISSION_CASE=case, IFW_PERMISSION_PHASE=phase,
                           IFW_PRIVATE_REPLY_MARKER=private_reply, IFW_PRIVATE_KEY_MARKER=oracle['KEY'],
                           IFW_GATE_DIRECTORY=str(gate), IFW_PERMISSION_NAME=permission, IFW_OPERATION=operation,
                           IFW_HAS_PHOTO=str(int(fresh)), IFW_DELAYED_KEY=delayed_key, IFW_EDITOR_BAD=oracle['INVALID_KEY'])
                try:
                    reports[phase] = win['run_ps'](observer, env=env, timeout=160)
                except RuntimeError as error:
                    safe(str(error))
                    raise
                report = reports[phase]
                safe(json.dumps(report))
                assert report['quitExit'] == 0 and report['openedDetails'] and report['ninePassed']
                assert report['specificScopeAndCause'] == (case == 'fixed')
                if phase == 'blocked' and case == 'fixed':
                    assert report['lateScopeIgnored'] and report['keptWatcher']
                report['deniedHttpProbes'] = peer.denials - start
                assert report['deniedHttpProbes'] >= (1 if phase == 'reopened' else 2)
                state = describe()
                safe(json.dumps(state))
                source(state, True)
                report['configSha256'] = digest(profile / 'active/config.yaml')
                assert report['configSha256'] == state['revision']
                if fresh:
                    report['history'] = history(profile, photo)
                    assert report['history']['row']['source_path'] == str(folder)
                    assert report['history']['fileId'] == original_id and photo.read_bytes() == oracle['PHOTO']
                    assert peer.uploads == [oracle['PHOTO']]
                if phase == 'optional':
                    saved = state['revision']
                    assert saved != initial['revision']
                else:
                    assert state['revision'] == saved
                for log in (profile / 'active/activity').glob('*.log'):
                    safe(log.read_text(encoding='utf-8'))
            assert len({(r['editorPid'], r['editorStart']) for r in reports.values()}) == 3
            if not fresh:
                assert not peer.uploads
            return dict(permissionReport=case, phases=reports, optionalApplied=True, blockedDraftNotSaved=True,
                        redactedOutput=True, originalTransfers=len(peer.uploads), savedRevision=saved,
                        initialRevision=initial['revision'], replacementKeyDenials=peer.rejected_key_requests,
                        delayedProbes=peer.delayed_requests,
                        refusedProbe=dict(method=method, path=path, status=403, count=peer.denials))
        finally:
            peer.shutdown()
            serving.join()


def verify(inputs, desktop, result):
    photo = runpy.run_path(str(PROTO / 'worker_flow.py'))['PHOTO']
    assert result['packageSha256'] == inputs['packageSha256']
    if 'portableUpdate' in inputs:
        assert inputs['portableUpdate']['checkCleanupPermissions'] is True
        if PureWindowsPath(result['editor']) != PureWindowsPath(desktop['startupTarget']):
            raise ValueError('The permission trial used a different editor from the Windows sign-in shortcut.')
    runpy.run_path(str(HERE/'changed_url.py'))['verify'](result['changedUrl'], desktop['session'], photo)
    assert set(result['cases']) == set(PROBES)
    for permission, (method, path, operation) in PROBES.items():
        case = result['cases'][permission]
        assert case['permissionReport'] == 'fixed' and case['redactedOutput']
        assert case['optionalApplied'] and case['blockedDraftNotSaved'] and case['originalTransfers'] == 1
        assert case['replacementKeyDenials'] > 0 and ['GET', '/api/server/ping'] in case['delayedProbes']
        assert ['POST', '/api/assets'] in case['delayedProbes'] and [method, path] in case['delayedProbes']
        assert case['savedRevision'] != case['initialRevision']
        phases = case['phases']
        assert set(phases) == set(PHASES)
        refused = sum(r['deniedHttpProbes'] for r in phases.values())
        assert case['refusedProbe'] == dict(method=method, path=path, status=403, count=refused)
        assert len({(r['editorPid'], r['editorStart']) for r in phases.values()}) == 3
        assert phases['optional']['applyStatus'] == 'Configuration applied with permission warnings'
        blocked = phases['blocked']
        assert blocked['keptWatcher'] and blocked['watcherPid'] and blocked['watcherStart']
        assert blocked['lateScopeIgnored'] and blocked['lateKeyIgnored']
        original = phases['optional']['history']
        assert original['sha256'] == hashlib.sha256(photo).hexdigest() and int(original['fileId']) > 0
        row = original['row']
        assert row['asset_id'] == 'synthetic-photo-id' and row['relative_path'] == 'optional-permission.jpg'
        assert row['direction'] == row['status'] == 0 and row['file_size'] == len(photo)
        assert row['last_synchronized_at_utc'] == original['clock'] and original['clock']
        for stage, report in phases.items():
            required = stage == 'blocked'
            assert report['sessionId'] == desktop['session'] and report['quitExit'] == 0
            assert report['history'] == original and report['configSha256'] == case['savedRevision']
            assert report['deniedHttpProbes'] >= {'optional': 2, 'blocked': 3, 'reopened': 1}[stage]
            assert report['openedDetails'] and report['specificScopeAndCause'] and report['ninePassed']
            assert report['row'] == permission + ' · Failed'
            assert report['scope'] == ('Required' if required else 'Optional') + ' for these settings'
            assert report['reason'] == operation + ' is not permitted for this API key.'
            assert report['summary'] == ('Connection check failed' if required else 'Connection check passed with warnings')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if (platform.system() != 'Windows' or platform.machine().upper() != 'AMD64' or ctypes.windll.shell32.IsUserAnAdmin()
            or os.environ.get('USERNAME', '').lower() != 'ifw-ui' or os.environ.get('GITHUB_ACTIONS')):
        parser.error('Use the dedicated standard Windows x64 desktop.')
    win = runpy.run_path(str(PROTO / 'windows_guest.py'))
    editor = args.editor.resolve(strict=True)
    worker = editor.with_name(win['WORKER'])
    spec = json.loads((Path(HERE.anchor) / 'manifest.json').read_bytes())
    revision = editor.with_name('REVISION.txt').read_text('ascii').strip()
    digests = {exe.name: digest(exe) for exe in (editor, worker)}
    assert spec['mode'] == 'cleanup-permissions' or (
        spec['mode'] == 'three-folders' and spec['portableUpdate']['checkCleanupPermissions'] is True)
    assert spec['sourceRevision'] == revision
    assert editor.name == win['GUI'] and spec['packageExecutables'] == digests
    cases = {}
    for permission in PROBES:
        with tempfile.TemporaryDirectory(prefix='ifw-apply-') as name:
            area = Path(name).resolve()
            profile, folder = area / 'profile', area / 'inbox'
            folder.mkdir()

            def describe():
                return json.loads(subprocess.check_output([worker, '--profile', profile, 'describe'], timeout=20))

            cases[permission] = guest_trial(editor.parent, profile, folder, 'fixed', win, describe,
                                             permission=permission, fresh=True)
    with tempfile.TemporaryDirectory(prefix='ifw-changed-url-') as name:
        changed = runpy.run_path(str(HERE/'changed_url.py'))['observe'](
            Path(name).resolve(), editor, win, history, observer_script())
    result = dict(sourceRevision=revision, packageSha256=spec['packageSha256'], sha256=digests, editor=str(editor),
                  standardUser=True, architecture=platform.machine(), cases=cases, changedUrl=changed)
    args.output.write_text(json.dumps(result, separators=(',', ':')) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()

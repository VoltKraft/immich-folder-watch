"""Verify the denied album.update probe on a private Windows upload folder and mirror draft."""
import json
import os
from pathlib import Path
import runpy
import secrets
import subprocess
import threading
import time
from http.server import ThreadingHTTPServer

HERE = Path(__file__).resolve().parent


def guest_trial(work, profile, folder, case, win, describe):
    oracle = runpy.run_path(str(HERE / 'worker_flow.py'))
    private_reply = secrets.token_hex(18)
    gate = work / 'delayed-permission'
    gate.mkdir()

    class Peer(oracle['Peer']):
        def do_PATCH(self):
            if self.path != '/api/albums/not-a-valid-id':
                return self.request()
            self.rfile.read(int(self.headers.get('Content-Length', 0)))
            if self.headers.get('x-api-key') != oracle['KEY']:
                return self.respond(401, {})
            if (gate / 'arm').exists() and not (gate / 'waiting').exists():
                (gate / 'waiting').touch()
                deadline = time.monotonic() + 40
                while not (gate / 'resume').exists():
                    if time.monotonic() >= deadline:
                        return self.respond(503, {})
                    time.sleep(.05)
            self.server.denials += 1
            return self.respond(403, {'message': private_reply})

    def safe(data):
        if any(value in data for value in (private_reply, oracle['KEY'])):
            raise RuntimeError('The observer received a private fixture value in an ordinary diagnostic') from None

    def source(state, recursive):
        item, = state['sources']
        assert item['path'] == str(folder) and item['mode'] == 'uploadAll'
        assert item['albumName'] == '' and item['includeSubdirectories'] == recursive

    observer = (runpy.run_path(str(HERE / 'windows_editor.py'))['EDITOR_HOST']
                + (HERE / 'launch_controls.ps1').read_text('ascii')
                + (HERE / 'permission_report.ps1').read_text('ascii'))
    with ThreadingHTTPServer(('127.0.0.1', 0), Peer) as peer:
        peer.denials, peer.rejected_key_requests, peer.uploads = 0, 0, []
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
            for phase in ('optional', 'blocked', 'reopened'):
                start = peer.denials
                env = dict(os.environ, IFW_EDITOR_PROFILE=str(profile), IFW_EDITOR_EXE=str(work / win['GUI']),
                           IFW_TEST_FOLDER=str(folder), IFW_PERMISSION_CASE=case, IFW_PERMISSION_PHASE=phase,
                           IFW_PRIVATE_REPLY_MARKER=private_reply, IFW_PRIVATE_KEY_MARKER=oracle['KEY'],
                           IFW_GATE_DIRECTORY=str(gate))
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
                if phase == 'optional':
                    saved = state['revision']
                    assert saved != initial['revision']
                else:
                    assert state['revision'] == saved
                for log in (profile / 'active/activity').glob('*.log'):
                    safe(log.read_text(encoding='utf-8'))
            assert len({r['editorPid'] for r in reports.values()}) == 3 and not peer.uploads
            return dict(permissionReport=case, phases=reports, optionalApplied=True, blockedDraftNotSaved=True,
                        redactedOutput=True, originalTransfers=len(peer.uploads), savedRevision=saved,
                        refusedProbe=dict(method='PATCH', path='/api/albums/not-a-valid-id', status=403, count=peer.denials))
        finally:
            peer.shutdown()
            serving.join()

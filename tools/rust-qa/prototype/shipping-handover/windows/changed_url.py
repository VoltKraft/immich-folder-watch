"""Check a new server URL on the ordinary Windows desktop using two guest loopback ports."""
from contextlib import contextmanager
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import runpy
import secrets
import subprocess
import threading


REFUSAL = 'Enter the API key for the new server URL on the Connection tab.'
HERE = Path(__file__).resolve().parent
PROTO = HERE.parents[1]


@contextmanager
def listening(oracle, expected, gate):
    """Count even a TCP connection that closes without a request. Never retain header values."""
    class Endpoint(ThreadingHTTPServer):
        def get_request(self):
            accepted = super().get_request()
            if not (gate/'explicit').exists():
                self.early_connections += 1
            return accepted

    class Peer(oracle['Peer']):
        def dispatch(self):
            if not (gate/'explicit').exists():
                self.server.early_requests += 1
            if self.headers.get_all('x-api-key') != [expected]:
                self.server.wrong_key += 1
                return self.respond(401, {})
            # Only the test peer translates the explicitly supplied key for the shared fixture.
            self.headers.replace_header('x-api-key', oracle['KEY'])
            # Use a permission-only route. Uploads and background pings do not count as checks.
            if self.command == 'PATCH' and self.path == '/api/albums/not-a-valid-id':
                if (gate/'apply').exists():
                    self.server.after_apply += 1
                else:
                    self.server.before_apply += 1
            return super().request()

        do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = dispatch

    with Endpoint(('127.0.0.1', 0), Peer) as server:
        server.url = f'http://127.0.0.1:{server.server_port}/api'
        server.uploads = []
        server.early_connections = server.early_requests = server.wrong_key = 0
        server.before_apply = server.after_apply = 0
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        try:
            yield server
        finally:
            server.shutdown()
            thread.join()


def observe(area, editor, win, history, observer):
    oracle = runpy.run_path(str(PROTO/'worker_flow.py'))
    folder, profile = area/'inbox', area/'profile'
    folder.mkdir()
    (area/'probe.jpg').write_bytes(oracle['PHOTO'])
    requested = secrets.token_hex(18)
    worker = editor.with_name(win['WORKER'])

    def safe(text):
        if any(value in text for value in (requested, oracle['KEY'])):
            raise RuntimeError('Private credential in a URL trial diagnostic') from None

    def invoke(verb, draft=None):
        result = subprocess.run([worker, '--profile', profile, verb], input=json.dumps(draft) if draft else '',
                                encoding='utf-8', timeout=30, capture_output=True, check=True)
        safe(result.stdout + result.stderr)
        return json.loads(result.stdout)

    with listening(oracle, oracle['KEY'], area) as original, listening(oracle, requested, area) as replacement:
        state = invoke('describe')
        state.update(serverUrl=original.url, apiKey=oracle['KEY'], allowInsecureHttp=True, batchIntervalSeconds=1,
                     localization=dict(state['localization'], language='en'),
                     sources=[dict(path=str(folder), mode='uploadAll', albumName='', extensions=['.jpg'])])
        saved = invoke('save', state)
        env = dict(os.environ, IFW_EDITOR_PROFILE=str(profile), IFW_EDITOR_EXE=str(editor),
                   IFW_PERMISSION_PHASE='changed-url', IFW_TEST_FOLDER=str(folder), IFW_GATE_DIRECTORY=str(area),
                   IFW_SAVED_URL=original.url, IFW_NEW_URL=replacement.url, IFW_DELAYED_KEY=requested,
                   IFW_PRIVATE_KEY_MARKER=oracle['KEY'], IFW_PRIVATE_REPLY_MARKER=secrets.token_hex(18),
                   IFW_EDITOR_BAD=oracle['INVALID_KEY'])
        try:
            report = win['run_ps'](observer, env=env, timeout=160)
        except RuntimeError as error:
            safe(str(error))
            raise
        safe(json.dumps(report))
        applied = invoke('describe')
        if (saved['serverUrl'] != original.url or applied['serverUrl'] != replacement.url
                or not saved['hasApiKey'] or not applied['hasApiKey'] or applied['sources'] != saved['sources']
                or original.uploads or replacement.uploads != [oracle['PHOTO']]):
            raise RuntimeError('The URL trial used unexpected settings, bytes or upload destination.')
        result = dict(ui=report, savedUrl=original.url, appliedUrl=replacement.url, savedRevision=saved['revision'],
                      appliedRevision=applied['revision'], originalChecks=original.before_apply,
                      connectionsBeforeKey=replacement.early_connections, requestsBeforeKey=replacement.early_requests,
                      wrongCredentials=original.wrong_key + replacement.wrong_key,
                      explicitChecks=replacement.before_apply, applyProbes=replacement.after_apply,
                      originalUploads=len(original.uploads), replacementUploads=len(replacement.uploads),
                      history=history(profile, folder/'probe.jpg'))
        for log in (profile/'active/activity').glob('*.log'):
            safe(log.read_text(encoding='utf-8'))
        safe(json.dumps(result))
        return result


def verify(result, session, photo):
    ui = result['ui']
    if (ui['sessionId'] != session or not ui['editorPid'] or not ui['editorStart'] or ui['quitExit'] != 0
            or ui['refusal'] != REFUSAL or ui['check'] != 'Connection check passed'
            or ui['applyStatus'] != 'Connection verified and configuration applied'):
        raise ValueError('Missing the local refusal, explicit check or successful Apply in the original editor.')
    if (result['savedUrl'] == result['appliedUrl'] or result['savedRevision'] == result['appliedRevision']
            or result['connectionsBeforeKey'] != 0 or result['requestsBeforeKey'] != 0 or result['wrongCredentials'] != 0
            or min(result['originalChecks'], result['explicitChecks'], result['applyProbes']) < 1
            or result['originalUploads'] != 0 or result['replacementUploads'] != 1):
        raise ValueError('The two endpoints did not observe the expected request sequence.')
    for stage, name in (('before', 'saved'), ('applied', 'applied')):
        observation = ui[stage]
        if (observation['overviewUrl'] != result[name+'Url'] or observation['configSha256'] != result[name+'Revision']
                or not re.fullmatch(r'http://127\.0\.0\.1:[1-9][0-9]{0,4}/api', observation['overviewUrl'])
                or not re.fullmatch('[a-f0-9]{64}', observation['configSha256'])
                or not observation['watcherPid'] or not observation['watcherStart']):
            raise ValueError('Overview, watcher identity or saved URL revision differs from the private profile.')
    if (ui['refused'] != ui['before'] or ui['checked'] != ui['before']
            or all(ui['before'][key] == ui['applied'][key] for key in ('watcherPid', 'watcherStart'))):
        raise ValueError('The previous watcher and saved values must persist until Apply.')
    transfer = result['history']
    row = transfer['row']
    if (transfer['sha256'] != hashlib.sha256(photo).hexdigest() or int(transfer['fileId']) <= 0
            or row['relative_path'] != 'probe.jpg' or row['asset_id'] != 'synthetic-photo-id'
            or row['direction'] != 0 or row['status'] != 0 or row['file_size'] != len(photo)
            or not transfer['clock'] or row['last_synchronized_at_utc'] != transfer['clock']):
        raise ValueError('The new watcher did not commit the expected original.')

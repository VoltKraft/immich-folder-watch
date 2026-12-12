"""Replay signed .NET permission observations through a packaged worker and a private HTTP peer."""
import argparse
import base64
from collections import Counter, deque
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import threading

from worker_flow import KEY


SIGNED_OBSERVATIONS = '70223943bc4aed490f61ea2b2ed78c3b48f0891cc894c70620052d244e8d9448'
STATES = ['NotChecked', 'Checking', 'Passed', 'Warning', 'Failed']


class CheckedPeer(HTTPServer):
    invalid_request = False

    def handle_error(self, request, client_address):
        self.invalid_request = True
        super().handle_error(request, client_address)


class Replay(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self):
        call = self.server.calls.popleft()
        assert self.headers.get('x-api-key') == KEY
        assert (self.command, self.path) == (call['method'], '/api/' + call['path'])
        payload = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        if (call['contentType'] or '').startswith('multipart/form-data'):
            assert self.headers.get_content_type() == 'multipart/form-data'
            boundary = self.headers.get_param('boundary')
            assert boundary and payload == f'--{boundary}\r\n\r\n--{boundary}--\r\n'.encode()
            self.server.multipart += 1
        else:
            assert payload == base64.b64decode(call['bytes'])
            assert self.headers.get('Content-Type') == call['contentType']
        status = call['status']
        body = b'' if status == 204 else self.server.private_text
        self.send_response(status)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = respond


def compare(report, case):
    expected = case['answer']
    for left, right in [('url', 'UrlState'), ('apiKeyState', 'ApiKeyState')]:
        assert report[left] == STATES[expected[right]]
    for left, right in [('urlMessage', 'UrlMessage'), ('apiKeyMessage', 'ApiKeyMessage')]:
        assert report[left] == expected[right]
    assert report['ok'] == (not case['blocking'])
    rows = expected['PermissionResults']
    state = STATES[expected['PermissionsState']]
    if state == 'Passed' and any(r['State'] != 2 for r in rows):
        state = 'Warning'  # MainWindowViewModel.ApplyImmichCheckResult
    assert report['permissionsState'] == state
    for ours, reference in zip(report['permissions'], rows, strict=True):
        assert (ours['name'], ours['state'], ours['required']) == (
            reference['PermissionName'], STATES[reference['State']], reference['BlocksConfigVerification'])
        message = reference['Message']
        if ' check failed with HTTP ' in message:
            prefix = message.partition(': ')[0]
            body = 'No response body was returned.' if prefix.endswith(' HTTP 204') else 'Response details omitted.'
            message = f'{prefix}: {body}'
        assert ours['message'] == message, (case['permission'], case['status'], ours['name'], ours['message'], message)
    return state


def replay(worker, observations, home, peer):
    inputs = observations.read_bytes()
    assert hashlib.sha256(inputs).hexdigest() == SIGNED_OBSERVATIONS
    cases = [json.loads(line) for line in inputs.splitlines()]
    peer.private_text = secrets.token_hex(18).encode()
    peer.multipart = 0
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(home), XDG_DATA_HOME=str(home / 'data'), XDG_CONFIG_HOME=str(home / 'config'),
               XDG_STATE_HOME=str(home / 'state'), NO_PROXY='127.0.0.1')
    media = home / 'media'
    media.mkdir()
    args = [worker, '--profile', home / 'profile']
    base = json.loads(subprocess.check_output([*args, 'describe'], env=env))
    states = Counter()
    requests = skipped = 0
    for case in cases:
        # A synthetic in-process transport exception has no HTTP response to replay.
        if any(c['status'] == 0 for c in case['calls']):
            skipped += 1
            continue
        source = dict(path=str(media), mode='sync' if case['sync'] else 'uploadAll',
                      albumName='Private album' if case['albums'] else '', extensions=['.jpg'])
        draft = dict(base, apiKey=KEY, serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                     allowInsecureHttp=True, sources=[source])
        peer.calls = deque(case['calls'])
        attempt = subprocess.run([*args, 'check-draft'], env=env, input=json.dumps(draft).encode(),
                                 capture_output=True, timeout=30)
        assert not peer.invalid_request and not peer.calls
        assert all(s not in attempt.stdout + attempt.stderr for s in (KEY.encode(), peer.private_text))
        assert (attempt.returncode == 0) == (not case['blocking'])
        states[compare(json.loads(attempt.stdout), case)] += 1
        requests += len(case['calls'])
    return dict(observationsSha256=SIGNED_OBSERVATIONS, workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(),
                httpCases=sum(states.values()), requests=requests, emptyMultipartProbes=peer.multipart,
                permissionRows=10 * sum(states.values()), displayStates=states, transportExceptionCasesSkipped=skipped)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('observations', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as name, CheckedPeer(('127.0.0.1', 0), Replay) as peer:
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            print(json.dumps(replay(args.worker.resolve(strict=True), args.observations, Path(name), peer), indent=2))
        finally:
            peer.shutdown()
            thread.join()

"""Verify ordinary worker connection reports, including the decision returned by Apply."""
import argparse
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import secrets
import subprocess
import tempfile
import threading

from worker_flow import KEY, Peer


class PermissionPeer(Peer):
    def request(self):
        if self.path == self.server.refused_path:
            self.rfile.read(int(self.headers.get('Content-Length', 0)))
            self.server.refusals += 1
            return self.respond(self.server.status, {'detail': self.server.private_text})
        return super().request()

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = request


def trial(worker, home, peer):
    media = home / 'media'
    media.mkdir()
    profile = home / 'profile'
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(home), XDG_DATA_HOME=str(home / 'data'), XDG_CONFIG_HOME=str(home / 'config'),
               XDG_STATE_HOME=str(home / 'state'), NO_PROXY='127.0.0.1')
    peer.uploads = []
    peer.rejected_key_requests = peer.refusals = 0
    peer.private_text = secrets.token_hex(18)
    peer.refused_path = '/api/albums/not-a-valid-id'
    peer.status = 403

    def run(verb, draft=None, *, accepted=True):
        child = subprocess.run([worker, '--profile', profile, verb], env=env, text=True, capture_output=True,
                               input=json.dumps(draft), timeout=30)
        assert all(value not in child.stdout + child.stderr for value in (KEY, peer.private_text)), verb
        assert (child.returncode == 0) == accepted, verb
        return json.loads(child.stdout)

    def row(report):
        assert len(report['permissions']) == 10
        return next(r for r in report['permissions'] if r['name'] == 'album.update')

    source = dict(path=str(media), mode='uploadAll', albumName='', extensions=['.jpg'])
    initial = run('describe')
    proposed = dict(initial, serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True,
                    apiKey=KEY, sources=[source])
    saved = run('apply', proposed)
    optional = saved['accessCheck']
    assert optional['ok'] and optional['permissionsState'] == 'Warning' and not row(optional)['required']
    assert row(optional)['state'] == 'Failed' and 'not permitted' in row(optional)['message']
    assert run('check') == optional
    assert any('Connection check passed with warnings.' in line for line in run('describe')['activity'])
    configuration = profile / 'active/config.yaml'
    before = configuration.read_bytes()
    draft = dict(run('describe'), sources=[dict(source, mode='sync', albumName='Private album')])
    required = run('apply', draft, accepted=False)['accessCheck']
    assert not required['ok'] and row(required)['required'] and required['permissionsState'] == 'Failed'
    assert row(required)['message'] == row(optional)['message'] and configuration.read_bytes() == before
    assert run('check-draft', draft, accepted=False) == required

    peer.status = 405
    inconclusive = run('check-draft', draft)
    assert inconclusive['ok'] and row(inconclusive)['state'] == 'Warning'
    assert 'every required permission' in inconclusive['permissionsMessage']

    peer.status = 503
    unavailable = run('check-draft', draft, accepted=False)
    assert 'HTTP 503' in row(unavailable)['message']
    peer.refused_path = '/api/server/ping'
    unreachable = run('check', accepted=False)
    assert 'HTTP 503' in unreachable['urlMessage'] and unreachable['apiKeyState'] == 'NotChecked'
    assert unreachable['permissionsState'] == 'NotChecked' and all(r['state'] == 'NotChecked' for r in unreachable['permissions'])
    peer.refused_path, peer.status = '/api/albums', 401
    rejected = run('check', accepted=False)
    assert rejected['url'] == 'Passed' and rejected['apiKeyState'] == 'Failed'
    assert rejected['apiKeyMessage'] == 'Immich rejected the API key.' and rejected['permissionsState'] == 'NotChecked'
    assert configuration.read_bytes() == before and not peer.uploads
    return dict(optionalApply='accepted with warning', requiredApply='refused', requiredInconclusive='warning',
                returnedStatusWithoutResponseBody=503, rejectedKey=401, settingsPreserved=True,
                receivedOriginals=len(peer.uploads), privateResponseTextAbsent=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as name, ThreadingHTTPServer(('127.0.0.1', 0), PermissionPeer) as peer:
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            print(json.dumps(trial(args.worker.resolve(strict=True), Path(name), peer), indent=2))
        finally:
            peer.shutdown()
            thread.join()

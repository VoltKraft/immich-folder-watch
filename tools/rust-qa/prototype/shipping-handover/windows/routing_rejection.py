"""Check a real per-user Windows PAC setting with a valid unsaved connection draft."""
import argparse
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

HERE = Path(__file__).resolve().parent
PROTO = HERE if (HERE / 'windows_guest.py').is_file() else HERE.parents[1]
sys.path.insert(0, str(PROTO))
sys.path.insert(0, str(HERE if (HERE / 'windows_system_fixture.py').is_file() else PROTO.parent / 'realtime'))
import windows_guest
from windows_system_fixture import Connection, PacObserver


def trial(worker, home):
    windows_guest.preflight()
    proxy = Connection()
    original = proxy.settings()
    profile, media = home / 'profile', home / 'Folder'
    media.mkdir()
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    key = 'synthetic-Windows-PAC-test-key'

    def run(action, draft=None):
        proc = subprocess.run([worker,'--profile',profile,action],env=env,input=json.dumps(draft) if draft else '',
                              capture_output=True,encoding='utf-8',timeout=40)
        assert key not in proc.stdout + proc.stderr
        return proc

    def routing_error(message):
        assert 'HTTPS_PROXY' in message and 'automatic proxy script' in message, message

    with ThreadingHTTPServer(('127.0.0.1',0), PacObserver) as peer:
        peer.requests = []
        thread = threading.Thread(target=peer.serve_forever,daemon=True)
        thread.start()
        try:
            endpoint = f'http://127.0.0.1:{peer.server_port}'
            draft = json.loads(run('describe').stdout)
            draft.update(serverUrl=endpoint+'/api',allowInsecureHttp=True,apiKey=key,
                         sources=[dict(path=str(media),mode='uploadAll',extensions=['.jpg'])])
            saved = run('save',draft)
            saved.check_returncode()
            current = json.loads(saved.stdout)
            revision = current['revision']
            current['maxBatchSize'] += 1
            config = profile / 'active/config.yaml'
            before = config.read_bytes()
            settings = [5,None,None,endpoint+'/fixture.pac']
            proxy.settings(settings)
            assert [v or None for v in proxy.settings()] == settings
            checks = {}
            for verb in ('check-draft','apply','check'):
                case = run(verb,None if verb == 'check' else current)
                assert case.returncode != 0, verb
                if verb == 'check':
                    message = json.loads(case.stderr)['error']
                    routing_error(message)
                    checks[verb] = dict(exit=case.returncode,diagnostic=message)
                else:
                    response = json.loads(case.stdout)
                    report = response['accessCheck'] if verb == 'apply' else response
                    assert not report['ok'] and report['url'] == 'Failed' and report['apiKeyState'] == report['permissionsState'] == 'NotChecked',report
                    assert len(report['permissions']) == 10 and all(p['state']=='NotChecked' for p in report['permissions'])
                    routing_error(report['urlMessage'])
                    checks[verb] = dict(exit=case.returncode,report=report)
                assert config.read_bytes() == before and json.loads(run('describe').stdout)['revision'] == revision
        finally:
            try:
                proxy.settings(original)
                assert [v or None for v in proxy.settings()] == [v or None for v in original]
            finally:
                peer.shutdown()
                thread.join()
        assert all(r == ('GET',True,False) for r in peer.requests),peer.requests
        return dict(checks=checks,revision=revision,configSha256=hashlib.sha256(before).hexdigest(),
                    requests=peer.requests,proxyRestored=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker',type=Path)
    args=parser.parse_args()
    with tempfile.TemporaryDirectory(prefix='ifw-draft-routing-') as name:
        print(json.dumps(trial(args.worker.resolve(strict=True),Path(name)),indent=2))

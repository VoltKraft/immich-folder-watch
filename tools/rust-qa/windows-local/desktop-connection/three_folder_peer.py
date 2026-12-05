"""Verify the three Windows folder modes against a disposable Immich 3.4.2 instance."""
import argparse
import base64
from contextlib import closing, contextmanager
import email
from email import policy
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys
import time
from urllib.parse import urlsplit


PROTO = Path(__file__).resolve().parents[2]/'prototype'
sys.path.insert(0, str(PROTO))
sys.path.insert(0, str(PROTO/'shipping-handover/windows'))
from first_launch_peer import PREFIX, READY, line, save
from real_immich import SERVER, forward
from three_modes import PHASES, PHOTOS, Scenario, original


def memory_before_start():
    required = int(4.8 * 1024**3) + sum(SERVER['WINDOWS_FIXTURE_LIMITS_MIB'].values()) * 1024**2
    deadline = time.monotonic() + 90
    while True:
        available = int(next(row.split()[1] for row in Path('/proc/meminfo').read_text().splitlines()
                             if row.startswith('MemAvailable:'))) * 1024
        if available >= required:
            return available
        if time.monotonic() >= deadline:
            raise RuntimeError(f'The private Immich fixture needs {required} bytes available. Measured {available}.')
        time.sleep(1)


@contextmanager
def private_server(out):
    project = None
    try:
        with SERVER['disposable_server'](low_memory=True) as (work, api):
            project = json.loads((work/'compose.json').read_bytes())['name']
            yield work, api, project
    finally:
        if project is not None:
            label = 'label=com.docker.compose.project=' + project
            commands = {'containers': ['ps', '-aq'], 'volumes': ['volume', 'ls', '-q'],
                        'networks': ['network', 'ls', '-q']}
            left = {key: subprocess.check_output(['docker', *args, '--filter', label], text=True).splitlines()
                    for key, args in commands.items()}
            save(out/'cleanup.json', {'project': project, **left})
            assert not any(left.values()), left


def verify_transfers(snapshot, uploads, downloads):
    expected = []
    for name, row in snapshot['rows'].items():
        method = 'GET' if name.startswith('mirror-') else 'POST'
        expected.append((method, row['assetId'], name, row['sha256']))
    observed = [('POST', item['id'], item['name'], item['sha256']) for item in uploads]
    names = {row['assetId']: name for name, row in snapshot['rows'].items()}
    observed += [('GET', item['assetId'], names.get(item['assetId'], ''), item['sha256']) for item in downloads]
    assert sorted(observed) == sorted(expected), (observed, expected)


def uploaded_part(msg):
    body = base64.b64decode(msg['body'], validate=True)
    form = email.message_from_bytes(b'Content-Type: ' + msg['contentType'].encode('ascii') + b'\r\n\r\n' + body,
                                    policy=policy.default)
    return next(part for part in form.iter_parts() if part.get_param('name', header='content-disposition') == 'assetData')


def attempt(port, stream, inputs, out):
    available = memory_before_start()
    with private_server(out) as (work, api, project):
        token, (key,) = SERVER['create_api_keys'](api, SERVER['PERMISSIONS'])
        version = api.call('GET', '/server/version', headers={'x-api-key': key})
        assert [version[name] for name in ('major', 'minor', 'patch')] == [3, 4, 2]
        scenario = Scenario(api, token, key, work)
        assert not scenario.inventory()
        scenario.prepare()
        receipt = dict(sourceRevision=inputs['revision'], packageSha256=inputs['packageSha256'],
                       photoSha256=inputs['photoSha256'], serverImage=SERVER['SERVER'], version=version,
                       composeProject=project, containerLimitsMiB=SERVER['WINDOWS_FIXTURE_LIMITS_MIB'],
                       hostAvailableBeforeStart=available)
        save(out/'ready.json', receipt)
        port.sendall(b'IFW-IMMICH HOST-READY\n')
        origin = urlsplit(api.url)
        checks, uploads, downloads, requests = {}, [], [], []
        published = None
        while True:
            frame = line(stream)
            if frame == READY:
                save(out/'interrupted.json', dict(checks=checks, uploads=uploads, downloads=downloads))
                return False
            if not frame:
                continue
            if not frame.startswith(PREFIX):
                raise ValueError('Unexpected frame on the private Immich port.')
            msg = json.loads(frame[len(PREFIX):])
            if 'check' in msg:
                phase = PHASES[len(checks)]
                assert msg['check'] == phase
                snapshot = msg['snapshot']
                remote = scenario.verify(phase, snapshot)
                verify_transfers(snapshot, uploads, downloads)
                previous = list(checks.values())[-1] if checks else None
                if phase in ('stopped', 'paused', 'restart'):
                    assert len(uploads) == previous['uploadCount'] and len(downloads) == previous['downloadCount']
                checks[phase] = dict(remote=remote, local=snapshot, uploadCount=len(uploads),
                                     downloadCount=len(downloads), requests=len(requests))
                save(out/(phase+'.json'), checks[phase])
                if phase == 'restart':
                    assert published and len(uploads) == 3
                    save(out/'server.json', dict(receipt, checks=checks, publishedWhileStopped=published,
                                                 uploads=uploads, downloads=downloads, requests=requests))
                reply = {'verified': phase}
            elif msg == {'publishRemote': True}:
                assert tuple(checks) == ('initial','stopped') and published is None
                published = scenario.publish_paused()
                reply = {'assetId': published}
            else:
                posted_before = len(uploads)
                reply = forward(origin, key, msg, uploads)
                route = urlsplit(msg['path']).path
                requests.append([msg['method'], route, reply['status']])
                if len(uploads) > posted_before:
                    part = uploaded_part(msg)
                    result = json.loads(base64.b64decode(reply['body'], validate=True))
                    assert result['status'] == 'created' and reply['status'] == 201, result
                    uploads[-1].update(name=part.get_filename(), result=result['status'],
                                       sha256=hashlib.sha256(part.get_payload(decode=True)).hexdigest())
                if msg['method'] == 'GET' and route.endswith('/original') and reply['status'] == 200:
                    body = base64.b64decode(reply['body'], validate=True)
                    downloads.append(dict(assetId=route.split('/')[-2], sha256=hashlib.sha256(body).hexdigest(),
                                          bytes=len(body)))
            port.sendall(json.dumps(reply, separators=(',', ':')).encode() + b'\n')
            if 'restart' in checks:
                return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('socket', type=Path)
    parser.add_argument('evidence', type=Path, help='the installer output with inputs.json and the verified media')
    args = parser.parse_args()
    os.umask(0o077)
    inputs = json.loads((args.evidence/'inputs.json').read_bytes())
    assert inputs['trial'] == 'three-folders'
    for name in PHOTOS:
        data = (args.evidence/'media'/name).read_bytes()
        assert data == original(name) and hashlib.sha256(data).hexdigest() == inputs['photoSha256'][name]
    root = args.evidence/'immich'
    root.mkdir(exist_ok=False)

    def terminate(_signal, _frame):
        raise KeyboardInterrupt

    signal.signal(signal.SIGTERM, terminate)
    with closing(socket.socket(socket.AF_UNIX)) as port:
        port.settimeout(35*60)
        port.connect(str(args.socket))
        with port.makefile('rb') as stream:
            while line(stream) != READY:
                pass
            port.settimeout(600)
            for number in range(1,5):
                out = root/f'attempt-{number}'
                out.mkdir()
                try:
                    finished = attempt(port, stream, inputs, out)
                except EOFError:
                    raise
                except Exception as error:
                    save(out/'failed.json', dict(type=type(error).__name__, detail=str(error)))
                    port.sendall(b'{"error":"Private Immich verification failed"}\n')
                    finished = False
                    while line(stream) != READY:
                        pass
                if finished:
                    try:
                        while line(stream) != READY:
                            pass
                    except EOFError:
                        return
    raise RuntimeError('No complete three-folder session was observed.')


if __name__ == '__main__':
    main()

"""Prepare the Windows test DVD and verify its two desktop sessions against disposable Immich."""
import argparse
import base64
from contextlib import closing
import hashlib
import http.client
import json
from pathlib import Path
import re
import runpy
import select
import shutil
import socket
import subprocess
import tempfile
import time
from urllib.parse import urlsplit
from uuid import UUID
import zipfile

HERE = Path(__file__).resolve().parent
PROTO = HERE.parents[1]
MEDIA = runpy.run_path(str(PROTO / 'windows_media.py'))
SERVER = runpy.run_path(str(PROTO / 'immich_server.py'))
sha = MEDIA['digest']


def disc(package, output):
    output.mkdir()
    with tempfile.TemporaryDirectory(dir=output) as temp, zipfile.ZipFile(package) as bundle:
        root = Path(temp)
        prefix = 'immich-folder-watch-windows-x64/'
        revision = bundle.read(prefix + 'REVISION.txt').decode().strip()
        assert re.fullmatch('[a-f0-9]{40}', revision)
        checks = dict((line[66:], line[:64]) for line in bundle.read(prefix + 'SHA256SUMS').decode().splitlines())
        for exe in ('immich-folder-watch.exe', 'immich-folder-watch-worker.exe'):
            assert bundle.namelist().count(prefix + exe) == 1
            (root / exe).write_bytes(bundle.read(prefix + exe))
            assert sha(root / exe) == checks[exe]
        for src in (HERE / 'real_immich_guest.py', HERE / 'real_immich.ps1', HERE / 'launch_controls.ps1',
                    PROTO / 'windows_guest.py', PROTO / 'windows_editor.py',
                    PROTO.parent / 'realtime/windows_system_fixture.py', PROTO.parent / 'realtime/verify.py'):
            shutil.copyfile(src, root / src.name)
        (output / 'sample.png').write_bytes(SERVER['png']())
        shutil.copyfile(output / 'sample.png', root / 'sample.png')
        (root / 'run.ps1').write_text(MEDIA['BOOTSTRAP'].replace('windows_guest.py', 'real_immich_guest.py'), encoding='ascii')
        (root / 'run.cmd').write_bytes(b'@powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0run.ps1"\r\n')
        spec = dict(stage='real-immich', revision=revision, packageSha256=sha(package),
                    files={p.name: sha(p) for p in sorted(root.iterdir())})
        (root / 'inputs.json').write_text(json.dumps(spec))
        iso = output / 'inputs.iso'
        subprocess.run(['xorriso', '-as', 'mkisofs', '-quiet', '-iso-level', '3', '-J', '-R',
                        '-V', 'IFWIMMICH', '-o', iso.resolve(), root], check=True)
        spec['dvdSha256'] = sha(iso)
        (output / 'inputs.json').write_text(json.dumps(spec, indent=2) + '\n')


def inventory(api, key):
    headers = {'x-api-key': key}
    page = api.call('POST', '/search/metadata', {'page': 1, 'size': 100}, headers)['assets']
    assert page.get('nextPage') is None
    return page['items']


def verify(api, key, sample, snap):
    headers = {'x-api-key': key}
    asset, = inventory(api, key)
    asset_id = str(UUID(asset['id']))
    assert snap['assetId'] == asset_id and snap['filename'] == asset['originalFileName'] == 'windows-camera.png'
    album, = api.call('GET', '/albums', headers=headers)
    assert album['albumName'] == snap['album'] == 'Windows Camera'
    page = api.call('POST', '/search/metadata', {'albumIds': [album['id']], 'page': 1}, headers)['assets']
    assert page.get('nextPage') is None and [a['id'] for a in page['items']] == [asset_id]
    body = api.call('GET', '/assets/' + asset_id + '/original', headers=headers, raw=True)
    assert body == sample and snap['sha256'] == hashlib.sha256(body).hexdigest()
    return dict(assetId=asset_id, albumId=album['id'], albumName=album['albumName'],
                members=[asset_id], assetCount=1, originalBytes=len(body), sha256=snap['sha256'])


def forward(origin, key, msg, uploads):
    # This transport has one fixed upstream in the fixture's internal Docker network.
    path = msg['path']
    target = urlsplit(path)
    assert not (target.scheme or target.netloc or target.fragment)
    assert re.fullmatch(r'/api/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*', target.path)
    assert path.isascii() and all(32 < ord(c) < 127 for c in path)
    assert msg['method'] in ('GET', 'POST', 'PUT', 'PATCH', 'DELETE')
    data = base64.b64decode(msg['body'], validate=True)
    assert len(data) <= 65536
    headers = {'x-api-key': key} if msg['authenticated'] else {}
    if msg['contentType']:
        headers['Content-Type'] = msg['contentType']
    with closing(http.client.HTTPConnection(origin.hostname, origin.port, timeout=12)) as peer:
        peer.request(msg['method'], path, data, headers)
        response = peer.getresponse()
        raw = response.read(65537)
        assert len(raw) <= 65536
        if msg['method'] == 'POST' and path == '/api/assets' and b'windows-camera.png' in data:
            uploads.append({'status': response.status, 'id': json.loads(raw)['id']})
        return dict(status=response.status, contentType=response.getheader('Content-Type'), body=base64.b64encode(raw).decode())


def observe(work, out, spec, child, qmp, save, memory):
    sample = (out / 'sample.png').read_bytes()
    assert hashlib.sha256(sample).hexdigest() == spec['files']['sample.png']
    with SERVER['disposable_server']() as (_, api), closing(socket.socket(socket.AF_UNIX)) as port:
        _, (key,) = SERVER['create_api_keys'](api, SERVER['PERMISSIONS'])
        assert not inventory(api, key)
        version = api.call('GET', '/server/version', headers={'x-api-key': key})
        assert [version[k] for k in ('major', 'minor', 'patch')] == [3, 4, 2]
        port.connect(str(work / 'peer.sock'))
        origin = urlsplit(api.url)
        snapshots, uploads, requests = {}, [], []
        offset, buffer = 0, bytearray()
        deadline = time.monotonic() + 780
        next_sample = 0
        high_pressure = 0
        while child.poll() is None and time.monotonic() < deadline:
            if time.monotonic() >= next_sample:
                health = memory()
                high_pressure = high_pressure + 1 if health['some'] >= 6 or health['full'] >= 3 else 0
                assert health['availableMiB'] >= 2048 and high_pressure < 2, health
                next_sample = time.monotonic() + 4
            if select.select([port], [], [], .08)[0]:
                part = port.recv(32768)
                assert part, 'Guest serial connection closed'
                buffer.extend(part)
                assert len(buffer) <= 100000
                while b'\n' in buffer:
                    line, _, rest = buffer.partition(b'\n')
                    buffer = bytearray(rest)
                    if not line.strip():
                        continue
                    assert line.startswith(b'IFW-IMMICH ')
                    msg = json.loads(line[len(b'IFW-IMMICH '):])
                    if 'check' in msg:
                        phase = ['upload', 'restart'][len(snapshots)]
                        assert msg['check'] == phase
                        snapshots[phase] = verify(api, key, sample, msg['snapshot'])
                        reply = {'verified': phase}
                    else:
                        reply = forward(origin, key, msg, uploads)
                        requests.append([msg['method'], urlsplit(msg['path']).path, reply['status']])
                    port.sendall(json.dumps(reply, separators=(',', ':')).encode() + b'\n')
            with (work / 'serial.log').open('rb') as stream:
                stream.seek(offset)
                lines = stream.read().splitlines(keepends=True)
            for raw in lines:
                if not raw.endswith(b'\n'):
                    break
                offset += len(raw)
                if not raw.startswith(b'IFW-PROTOTYPE '):
                    continue
                receipt = json.loads(raw.split(b' ', 1)[1])
                assert receipt['status'] == 'passed', receipt.get('error', 'Guest trial failed')
                guest = receipt['result']
                assert guest['revision'] == spec['revision'] and guest['packageSha256'] == spec['packageSha256']
                assert guest['directRouteRestored'] and guest['preflight']['hasNetworkAdapter'] is False
                assert snapshots['upload'] == snapshots['restart']
                assert len(uploads) == 1 and uploads[0]['status'] in (200, 201) and uploads[0]['id'] == snapshots['restart']['assetId']
                assert all(row['snapshot']['assetId'] == uploads[0]['id'] for row in guest['observations'])
                qmp(work, 'system_powerdown')
                assert child.wait(timeout=120) == 0
                save(out / 'verified.json', dict(guest=guest, server=version, image=SERVER['SERVER'], inventories=snapshots,
                                                 transfers=uploads, requests=requests, guestMemoryMiB=2048, cleanShutdown=True))
                return
        raise TimeoutError('No terminal receipt from the isolated Windows desktop')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    disc(args.package, args.output)

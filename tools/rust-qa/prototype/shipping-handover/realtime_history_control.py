"""Check both relay directions of the signed-desktop trial with the packaged Rust Socket.IO client."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import socket
import socketserver
import subprocess
import tempfile
import time

from realtime_history import SERVER, Peer, bridge, create_api_keys, png, publish, server_bridge
from immich_server import await_download, watch_reports


def check(worker, directory):
    with server_bridge() as endpoint:
        def connect():
            stream = socket.socket(socket.AF_UNIX)
            stream.connect(str(endpoint))
            return stream

        with bridge(socketserver.ThreadingTCPServer, ('127.0.0.1', 0), connect) as (ip, port):
            peer = Peer(ip)
            peer.url = f'http://{ip}:{port}/api'
            token, (key,) = create_api_keys(peer, ['all'])
            headers = {'Authorization': 'Bearer ' + token}
            version = peer.call('GET', '/server/version', headers=headers)
            assert [version[k] for k in ('major', 'minor', 'patch')] == [3, 4, 2]
            album = peer.call('POST', '/albums', {'albumName': 'All-key relay control'}, headers)
            folder, profile = directory / 'receiver', directory / 'profile'
            folder.mkdir()
            env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
            env.update(HOME=str(directory), XDG_CONFIG_HOME=str(directory / 'config'), XDG_DATA_HOME=str(directory / 'data'))

            def call(verb, draft=None):
                proc = subprocess.run([worker, '--profile', profile, verb], env=env, text=True, capture_output=True,
                                      check=True, input=json.dumps(draft) if draft else None, timeout=20)
                assert key not in proc.stdout + proc.stderr and token not in proc.stdout + proc.stderr
                return json.loads(proc.stdout)

            config = call('describe')
            config.update(serverUrl=peer.url, apiKey=key, allowInsecureHttp=True, batchIntervalSeconds=120,
                          logging=dict(config['logging'], level='debug'),
                          sources=[dict(path=str(folder), mode='sync', albumName=album['albumName'], extensions=['.png'])])
            call('save', config)
            with watch_reports(worker, profile, env) as messages:
                initial, first = messages.get(timeout=15)
                assert first and first.get('failed') == 0 and not first['downloaded']
                deadline = time.monotonic() + 10
                while not any('Realtime connection established.' in line for line in call('describe')['activity']):
                    assert time.monotonic() < deadline, 'No authenticated Socket.IO connection through the relay'
                    time.sleep(.1)
                photo = directory / 'control.png'
                photo.write_bytes(png(hashlib.shake_256(b'all-key-relay-control').digest(300)))
                started = time.monotonic()
                asset = publish(peer, token, album['id'], photo)
                downloaded = await_download(messages, initial + 8)
                lines = [line for line in call('describe')['activity'] if 'Realtime' in line]
                assert any('Realtime connection established.' in line for line in lines), lines
                assert (folder / photo.name).read_bytes() == peer.call('GET', '/assets/' + asset + '/original',
                                                                      raw=True, headers=headers) == photo.read_bytes()
            return dict(server=version, image=SERVER, workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(),
                        allKey=True, loopbackUnixTcpRelay=True, history=lines, deliverySeconds=round(downloaded - started, 3),
                        secondsFromInitialInventory=round(downloaded - initial, 3),
                        assetId=asset, originalBytes=photo.stat().st_size, originalSha256=hashlib.sha256(photo.read_bytes()).hexdigest())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work:
        result = check(args.worker.resolve(strict=True), Path(work))
    with args.output.open('x') as out:
        json.dump(result, out, indent=2)
        out.write('\n')

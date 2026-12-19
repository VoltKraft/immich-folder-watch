"""Read the released desktop's file logger after real Socket.IO access and denial."""
from contextlib import closing, contextmanager
import errno
import hashlib
import json
from pathlib import Path
import re
import select
import shutil
import socket
import socketserver
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from immich_server import PERMISSIONS, SERVER, Peer, create_api_keys, disposable_server, png
from gnome_named_mirror import publish


@contextmanager
def bridge(server_kind, address, connect):
    """Relay the unmodified TCP bytes, including Socket.IO's WebSocket upgrade."""
    class Forward(socketserver.BaseRequestHandler):
        def handle(self):
            with closing(connect()) as remote:
                sockets = {self.request: remote, remote: self.request}
                try:
                    while sockets:
                        readable, _, _ = select.select(sockets.keys(), [], [], 80)
                        if not readable:
                            break
                        for source in readable:
                            block = source.recv(65536)
                            if block:
                                sockets[source].sendall(block)
                            else:
                                destination = sockets.pop(source)
                                try:
                                    destination.shutdown(socket.SHUT_WR)
                                except OSError as error:
                                    if error.errno != errno.ENOTCONN:
                                        raise
                except (BrokenPipeError, ConnectionResetError):
                    pass

    with server_kind(address, Forward) as server:
        server.daemon_threads = True
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            yield server.server_address
        finally:
            server.shutdown()
            thread.join()


@contextmanager
def server_bridge():
    with disposable_server(low_memory=True) as (area, peer):
        fixed = urlsplit(peer.url)
        path = area / 'immich.sock'
        with bridge(socketserver.ThreadingUnixStreamServer, str(path),
                    lambda: socket.create_connection((fixed.hostname, fixed.port), timeout=80)):
            yield path


def connect_origin():
    stream = socket.socket(socket.AF_UNIX)
    stream.connect('/immich.sock')
    return stream


def log_lines(folder):
    return [line for p in sorted(folder.glob('immich-folder-watch-[0-9]*.log'))
            for line in p.read_text(encoding='utf-8').splitlines()]


def run_case(root, profile, media, launch, peer, token, key, case):
    from session import wait_for
    mirror, logs = media / (case + '-mirror'), media / (case + '-logs')
    mirror.mkdir()
    logs.mkdir()
    profile.mkdir(mode=0o700, parents=True, exist_ok=True)
    assert not list(profile.iterdir())
    headers = {'Authorization': 'Bearer ' + token}
    album = peer.call('POST', '/albums', {'albumName': case}, headers)['id']
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'config'
        writer = ['/worker', '--profile', path]
        draft = json.loads(subprocess.check_output([*writer, 'describe']))
        draft.update(serverUrl=peer.url, apiKey=key, allowInsecureHttp=True, batchIntervalSeconds=120,
                     logging=dict(draft['logging'], target='file', logDirectory=str(logs), level='debug'),
                     sources=[dict(path=str(mirror), mode='sync', albumName=case, extensions=['.png'])])
        subprocess.run([*writer, 'save'], input=json.dumps(draft), text=True, capture_output=True, check=True)
        shutil.copyfile(path / 'active/config.yaml', profile / 'config.yaml')
    with launch(profile, media):
        wait_for(lambda: any('Folder watcher started' in line for line in log_lines(logs)), 18,
                 'The signed worker did not log its initial start')
        wait_for(lambda: any('ImmichRealtimeClient:' in line for line in log_lines(logs)), 20,
                 'The release did not start its realtime client')
        # A scoped key can leave ConnectAsync pending until shutdown. Publish independently of that outcome.
        time.sleep(2)
        before_publication = len(log_lines(logs))
        photo = root / (case + '.png')
        photo.write_bytes(png(hashlib.shake_256(case.encode()).digest(300)))
        local = mirror / photo.name
        assert not local.exists()
        started = time.monotonic()
        asset = publish(peer, token, album, photo)
        body = photo.read_bytes()
        wait_for(lambda: local.is_file() and local.read_bytes() == body, 35, 'No matching downloaded photo')
        elapsed = round(time.monotonic() - started, 3)
        before_quit = len(log_lines(logs))
    assert peer.call('GET', '/assets/' + asset + '/original', headers=headers, raw=True) == local.read_bytes() == body
    members = peer.call('POST', '/search/metadata', {'albumIds': [album], 'page': 1}, headers)['assets']['items']
    assert [a['id'] for a in members] == [asset]
    with closing(sqlite3.connect((profile / 'sync-state.db').as_uri() + '?mode=ro', uri=True)) as db:
        assert db.execute('SELECT asset_id FROM sync_entries').fetchall() == [(asset,)]
    log = log_lines(logs)
    assert not any(key in line or token in line for line in log)
    records = []
    for index, line in enumerate(log):
        matched = re.search(r'\[(\w+)\] [\w.]+\.ImmichRealtimeClient: (.+)', line)
        if matched:
            stage = 'beforePublication' if index < before_publication else 'watching' if index < before_quit else 'shutdown'
            records.append(dict(level=matched[1], message=matched[2], stage=stage))
    assert records
    return dict(assetId=asset, albumId=album, filename=photo.name, originalBytes=len(body),
                originalSha256=hashlib.sha256(body).hexdigest(), deliverySeconds=elapsed,
                fileLoggingLevel='debug', realtime=records,
                logs={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in logs.glob('immich-folder-watch-[0-9]*.log')})


def trial(root, profile, launch):
    media = root / 'media'
    media.mkdir()
    with bridge(socketserver.ThreadingTCPServer, ('127.0.0.1', 0), connect_origin) as (ip, port):
        peer = Peer(ip)
        peer.url = f'http://{ip}:{port}/api'
        token, keys = create_api_keys(peer, PERMISSIONS, ['all'])
        version = peer.call('GET', '/server/version', headers={'Authorization': 'Bearer ' + token})
        assert [version[k] for k in ('major', 'minor', 'patch')] == [3, 4, 2]
        results = {}
        for case, key in zip(('scoped', 'all'), keys, strict=True):
            results[case] = run_case(root, profile, media, launch, peer, token, key, case)
            profile.rename(profile.with_name('finished-' + case))
    return dict(server=version, image=SERVER, scopedPermissions=PERMISSIONS, cases=results)

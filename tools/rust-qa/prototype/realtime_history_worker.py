"""Read a portable worker's saved realtime history after a private Socket.IO session."""
import argparse
from collections import Counter
from contextlib import contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import tempfile
import threading
from urllib.parse import parse_qs, urlsplit

from connection_status import watching

KEY = 'qa-realtime-only-private-key'
DETAIL = 'qa-private-realtime-payload'
SID = 'qa-private-engine-session'
UNAVAILABLE = 'Realtime connection unavailable. Periodic synchronization remains active.'
CONNECTED = 'Realtime connection established.'
DISCONNECTED = 'Realtime connection disconnected.'
EVENT = 'Realtime event received.'
CASES = [('warning', 'rejected'), ('warning', 'server-ended'), ('debug', 'server-ended'),
         ('information', 'local-stop'), ('debug', 'local-stop')]
CONTROLS = {'e2b012b05c21100b903a8967507e39e25e52693f', '9b4e8e5d23a86ac45a86b7da9bbf857dcb5aad98'}


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, body, status=200):
        data = body.encode() if isinstance(body, str) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        peer = self.server
        address = urlsplit(self.path)
        query = parse_qs(address.query)
        if self.headers.get('x-api-key') != KEY:
            return self.reply({}, 401)
        if address.path == '/api/socket.io/' and query == {'EIO': ['4'], 'transport': ['websocket']}:
            peer.counts['modernRouteRefused'] += 1
            return self.reply({}, 404)
        if address.path == '/socket.io/' and query == {'EIO': ['4'], 'transport': ['polling']}:
            peer.counts['engineOpened'] += 1
            return self.reply('0' + json.dumps(dict(sid=SID, upgrades=[], pingInterval=20000, pingTimeout=10000)))
        if address.path == '/socket.io/' and query == {'EIO': ['4'], 'transport': ['polling'], 'sid': [SID]}:
            index = peer.counts['polls']
            peer.counts['polls'] += 1
            if peer.scenario == 'rejected':
                if index == 0:
                    return self.reply('44' + json.dumps({'message': DETAIL}))
            elif index == 0:
                return self.reply('40' + json.dumps({'sid': 'joined-private-namespace'}))
            elif index == 1:
                if peer.scenario == 'server-ended':
                    # Immich 3.4.2 acknowledges a scoped key, sends an error event
                    # and then ends the namespace. The payload must stay private.
                    return self.reply('42' + json.dumps(['error', {'message': DETAIL}]) + '\x1e41')
                return self.reply('42' + json.dumps([DETAIL, {}]) + '\x1e42' + json.dumps(['on_album_update', {'id': DETAIL}]))
            elif index == 2:
                # The subsequent GET proves the worker handled the preceding packet.
                # Hold the GET while the watcher's normal Stop sends the disconnect POST.
                peer.finished.set()
                peer.closed.wait(15)
                self.close_connection = True
                return
        if address.path == '/api/server/ping':
            return self.reply({'res': 'pong'})
        if address.path == '/api/albums':
            return self.reply([{'id': 'album', 'albumName': 'Empty test album'}])
        return self.reply({}, 404)

    def do_POST(self):
        peer = self.server
        body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        address = urlsplit(self.path)
        if self.headers.get('x-api-key') != KEY:
            return self.reply({}, 401)
        if address.path == '/api/search/metadata':
            return self.reply({'assets': {'items': [], 'nextPage': None}})
        if address.path == '/socket.io/' and parse_qs(address.query).get('sid') == [SID]:
            if body == b'40':
                peer.counts['namespaceJoins'] += 1
                return self.reply('ok')
            if peer.scenario == 'rejected' and body == b'1':
                peer.counts['rejectedSessionClosed'] += 1
                self.reply('ok')
                peer.finished.set()
                return
            if peer.scenario != 'rejected' and body == b'41':
                peer.counts['localStopReceived'] += 1
                self.reply('ok')
                peer.closed.set()
                return
        return self.reply({}, 404)


@contextmanager
def receiver(scenario):
    with ThreadingHTTPServer(('127.0.0.1', 0), Peer) as peer:
        peer.scenario = scenario
        peer.counts = Counter()
        peer.finished = threading.Event()
        peer.closed = threading.Event()
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            yield peer
        finally:
            peer.shutdown()
            thread.join()


def expected(previous, level, scenario):
    if level == 'warning':
        return [] if previous else [('Warning', UNAVAILABLE)]
    if previous:
        entries = [('Information', UNAVAILABLE)]
        if level == 'debug':
            entries.append(('Debug', CONNECTED))
        if scenario == 'server-ended':
            entries.append(('Information', UNAVAILABLE))
        return entries
    entries = [('Information', CONNECTED)]
    if scenario == 'server-ended':
        return [*entries, ('Warning', UNAVAILABLE)]
    if level == 'debug':
        entries.append(('Debug', EVENT))
    return [*entries, ('Information', DISCONNECTED)]


def check_lines(lines, wanted, url):
    records = []
    for line in lines:
        assert not any(private in line for private in (KEY, DETAIL, SID, url, 'joined-private-namespace')), 'Private value in history'
        match = re.search(r' \[(\w+)\] Worker: (Realtime .+)$', line)
        if match:
            records.append(match.groups())
    assert records == wanted, (records, wanted)
    return records


def trial(worker, area, previous, level, scenario):
    profile, folder, logs = (area / name for name in ('profile', 'folder', 'logs'))
    folder.mkdir(parents=True)
    logs.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1', HOME=str(area), XDG_CONFIG_HOME=str(area/'config'), XDG_DATA_HOME=str(area/'data'))
    if os.name == 'nt':
        for name in ('LOCALAPPDATA', 'APPDATA'):
            directory = area/name
            directory.mkdir()
            env[name] = str(directory)
    cmd = [str(worker), '--profile', str(profile)]

    def call(verb, data=None):
        proc = subprocess.run([*cmd, verb], env=env, input=json.dumps(data) if data else None,
                              encoding='utf-8', capture_output=True, check=True, timeout=20)
        return json.loads(proc.stdout)

    refused = scenario == 'rejected'
    with receiver(scenario) as peer:
        url = f'http://127.0.0.1:{peer.server_port}/api'
        draft = call('describe')
        draft.update(serverUrl=url, apiKey=KEY, allowInsecureHttp=True, batchIntervalSeconds=180,
                     sources=[dict(path=str(folder), mode='sync', albumName='Empty test album', extensions=['.jpg'])],
                     logging=dict(draft['logging'], target='file', logDirectory=str(logs), level=level))
        assert call('save', draft)['logging']['level'] == level
        with watching(cmd, env, queue.Queue()) as process:
            assert peer.finished.wait(15), ('Peer did not observe the completed session', dict(peer.counts), process.poll())
        assert peer.counts == dict(modernRouteRefused=1, engineOpened=1, namespaceJoins=1, polls=1 if refused else 3,
                                   **({'rejectedSessionClosed': 1} if refused else {'localStopReceived': 1})), peer.counts
        assert call('describe')['logging']['level'] == level
        wanted = expected(previous, level, scenario)
        history = check_lines(call('logs')['activity'] or [], wanted, url)
        copies = {}
        for name, directory in [('profile', profile/'active/activity'), ('fileTarget', logs)]:
            files = sorted(directory.glob('*.log'))
            lines = [line for path in files for line in path.read_text(encoding='utf-8').splitlines()]
            check_lines(lines, wanted, url)
            if wanted:
                assert files
            copies[name] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
        return dict(level=level, scenario=scenario, peer=dict(peer.counts),
                    stopCode=process.returncode, reopenedActivity=history, checkedLogs=copies)


def observe(worker, previous):
    worker = worker.resolve(strict=True)
    revision = worker.with_name('REVISION.txt').read_text().strip()
    assert previous == (revision in CONTROLS)
    with tempfile.TemporaryDirectory() as tmp:
        cases = [trial(worker, Path(tmp)/(level + '-' + scenario), previous, level, scenario)
                 for level, scenario in CASES]
    assert not Path(tmp).exists()
    with worker.open('rb') as binary:
        sha = hashlib.file_digest(binary, 'sha256').hexdigest()
    return dict(case='realtime-history', sourceRevision=revision, workerSha256=sha, previous=previous,
                cases=cases, tempRemoved=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous', action='store_true', help='check an archived uncorrected worker')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    result = observe(args.worker, args.previous)
    encoded = json.dumps(result, indent=2) + '\n'
    if args.output:
        args.output.write_text(encoded, encoding='utf-8')
    else:
        print(encoded, end='')


if __name__ == '__main__':
    main()

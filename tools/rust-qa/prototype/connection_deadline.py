"""Observe header deadlines and transport errors in the native worker's background monitor."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import subprocess
import tempfile
import threading
import time

from connection_status import KEY, ROUTES, watching


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        peer = self.server
        index = len(peer.calls)
        peer.calls.append((self.path, self.headers.get('x-api-key') == KEY, time.monotonic()))
        if index >= len(peer.expected):
            # A long check can make the next timer tick due immediately.
            peer.release.wait(165)
        elif peer.case == 'fallback-timeout' and index < 2:
            self.send_response(404)
            self.end_headers()
        elif peer.case != 'transport':
            peer.release.wait(165)
        # Closing without sending headers simulates a transport error.


def trial(worker, area, case):
    media = area / case
    media.mkdir()
    argv = [str(worker), '--profile', str(area / (case + '-profile'))]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'

    def call(verb, data=None):
        run = subprocess.run([*argv, verb], env=env, input=json.dumps(data) if data else None,
                             text=True, capture_output=True, check=True, timeout=20)
        return json.loads(run.stdout)

    with ThreadingHTTPServer(('127.0.0.1', 0), Peer) as peer:
        peer.case = case
        peer.expected = ROUTES[:1] if case == 'ping-timeout' else ROUTES
        peer.calls = []
        peer.release = threading.Event()
        server = threading.Thread(target=peer.serve_forever)
        server.start()
        try:
            draft = call('describe')
            draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY, allowInsecureHttp=True,
                         sources=[dict(mode='uploadAll', path=str(media), extensions=['.jpg'])])
            draft['logging'].update(level='debug', target='file', logDirectory=str(area / (case + '-logs')))
            call('save', draft)
            rows = queue.Queue()
            with watching(argv, env, rows):
                assert rows.get(timeout=155) == {'serverReachable': False}
                failed_at = time.monotonic()
            assert rows.get(timeout=2) is None
        finally:
            peer.release.set()
            peer.shutdown()
            server.join()
        routes = [path for path, authenticated, _ in peer.calls if authenticated]
        assert len(routes) == len(peer.calls) and routes[:len(peer.expected)] == peer.expected, routes
        assert routes[len(peer.expected):] in ([], [ROUTES[0]]), routes
        elapsed = failed_at - peer.calls[len(peer.expected) - 1][2]
        if case != 'transport':
            assert 115 <= elapsed < 150, elapsed

    saved = call('logs')['activity']
    lines = [line.split(' Worker: ', 1)[1] for line in saved if ' Worker: ' in line]
    if case == 'ping-timeout':
        expected = ['Immich server ping failed. The request to server/ping timed out.']
        levels = ['Debug']
    elif case == 'fallback-timeout':
        expected = ['Immich ping endpoint server/ping was not found.',
                    'Immich ping endpoint server-info/ping was not found.',
                    'Immich fallback connectivity check failed for endpoint server-info (The Immich request timed out).',
                    'Immich server ping failed.']
        levels = ['Debug', 'Debug', 'Error', 'Debug']
    else:
        expected = ['Ping check failed for endpoint server/ping (The connection to Immich failed).',
                    'Ping check failed for endpoint server-info/ping (The connection to Immich failed).',
                    'Immich fallback connectivity check failed for endpoint server-info (The connection to Immich failed).',
                    'Immich server ping failed.']
        levels = ['Warning', 'Warning', 'Error', 'Debug']
    probes = [line for line in lines if line.startswith(('Ping check', 'Immich'))]
    assert probes == expected, probes
    for level, message in zip(levels, expected, strict=True):
        assert sum(f'[{level}] Worker: {message}' in line for line in saved) == 1
    assert not call('describe')['lastSuccessfulSync']
    return dict(case=case, routes=routes, secondsFromFinalRequest=round(elapsed, 2), history=probes, levels=levels)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    cases = ('ping-timeout', 'fallback-timeout', 'transport')
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=len(cases)) as pool:
        results = list(pool.map(lambda case: trial(worker, Path(tmp), case), cases))
    result = dict(sourceRevision=(worker.parent / 'REVISION.txt').read_text().strip(),
                  workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(), cases=results)
    with args.output.open('x') as out:
        json.dump(result, out, indent=2)
        out.write('\n')


if __name__ == '__main__':
    main()

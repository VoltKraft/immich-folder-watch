"""Check persisted background reachability events and their log levels on a native packaged worker."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import re
import sqlite3
import subprocess
import tempfile
import threading
import time

from connection_status import KEY, ROUTES, watching


# The URL prefix and response fields are synthetic private data that must not appear in logs.
PRIVATE_PREFIX = '/qa-url-prefix-private'
BODY_MARKER = 'private-test-response-detail'
HEADER_MARKER = 'private-test-response-header'
BODY = json.dumps({'internal':BODY_MARKER,'detail':KEY,'path':'/hidden/customer-photo.jpg'}).encode()
LEVELS = ('debug', 'information', 'warning', 'error', 'none')
CYCLES = ((200,), (503,503,503), (404,404,200), (503,200))
OUTCOMES = (True, False, True, True)
MESSAGES = (
    (('information', 'Immich connectivity verified using endpoint server/ping.'),),
    (('warning', 'Ping check failed for endpoint server/ping with HTTP 503.'),
     ('warning', 'Ping check failed for endpoint server-info/ping with HTTP 503.'),
     ('error', 'Immich fallback connectivity check failed for endpoint server-info with HTTP 503.'),
     ('debug', 'Immich server ping failed.')),
    (('debug', 'Immich ping endpoint server/ping was not found.'),
     ('debug', 'Immich ping endpoint server-info/ping was not found.'),
     ('information', 'Immich connectivity verified using fallback endpoint server-info.')),
    (('warning', 'Ping check failed for endpoint server/ping with HTTP 503.'),
     ('information', 'Immich connectivity verified using endpoint server-info/ping.')),
)


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def do_GET(self):
        route = self.path.removeprefix(PRIVATE_PREFIX)
        valid = self.path.startswith(PRIVATE_PREFIX + '/') and self.headers.get('x-api-key') == KEY
        with self.server.lock:
            observed = self.server.calls
            if (not valid or len(observed) >= len(self.server.expected)
                    or route != self.server.expected[len(observed)][0]):
                code = 400
            else:
                code = self.server.expected[len(observed)][1]
            observed.append((route,code,valid))
        self.send_response(code)
        self.send_header('X-Private-Peer-Detail',HEADER_MARKER)
        self.send_header('Content-Length',str(len(BODY)))
        self.end_headers()
        self.wfile.write(BODY)


@contextmanager
def receiver():
    with ThreadingHTTPServer(('127.0.0.1',0),Peer) as peer:
        peer.expected = []
        peer.calls = []
        peer.lock = threading.Lock()
        server = threading.Thread(target=peer.serve_forever)
        server.start()
        try:
            yield peer
        finally:
            peer.shutdown()
            server.join()


def log_lines(folder):
    files = sorted(folder.glob('*.log'))
    return [line for path in files for line in path.read_text(encoding='utf-8').splitlines()]


def check_history(lines, expected, private_values):
    raw = '\n'.join(lines)
    assert all(value not in raw for value in private_values), 'A synthetic private value appeared in the log'
    observed = []
    for line in lines:
        record = re.search(r' \[(\w+)\] Worker: (.+)$',line)
        if record:
            level, message = record.groups()
            if message not in ('Settings saved.','Folder monitoring started.','Folder monitoring stopped.'):
                observed.append((level.lower(),message))
    assert observed == expected, (observed,expected)
    return observed


def trial(worker, area, level, previous):
    folder, profile, logs = area/'empty-media', area/'profile', area/'file-logs'
    folder.mkdir()
    logs.mkdir()
    argv = [str(worker), '--profile', str(profile)]
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1', HOME=str(area), XDG_CONFIG_HOME=str(area/'config'), XDG_DATA_HOME=str(area/'data'))

    def call(verb, data=None):
        output = subprocess.run([*argv,verb], env=env, input=json.dumps(data) if data else None, text=True,
                                encoding='utf-8', capture_output=True, check=True, timeout=20)
        return json.loads(output.stdout)

    with receiver() as peer:
        server = f'http://127.0.0.1:{peer.server_port}{PRIVATE_PREFIX}/api'
        private = (KEY,PRIVATE_PREFIX,BODY_MARKER,HEADER_MARKER,'/hidden/customer-photo.jpg',server)
        draft = call('describe')
        draft.update(serverUrl=server, allowInsecureHttp=True, apiKey=KEY, batchIntervalSeconds=180,
                     sources=[dict(path=str(folder),mode='uploadAll',extensions=['.jpg'])],
                     logging=dict(draft['logging'],target='file',logDirectory=str(logs),level=level))
        saved = call('save',draft)
        assert saved['logging']['target'] == 'file' and saved['logging']['level'] == level
        observations = []
        trace = []
        for statuses in CYCLES:
            trace.extend(zip(ROUTES,statuses))
        # A fresh watch process runs one more ordinary ping on the very same profile.
        peer.expected = [*trace,(ROUTES[0],200)]
        started = time.monotonic()
        rows = queue.Queue()
        with watching(argv,env,rows) as proc:
            count = 0
            for statuses,expected in zip(CYCLES,OUTCOMES):
                row = rows.get(timeout=45)
                count += len(statuses)
                assert row == {'serverReachable':expected}, row
                assert peer.calls == [(route,code,True) for route,code in trace[:count]], peer.calls
                observations.append(dict(reachable=expected,elapsedSeconds=round(time.monotonic()-started,3)))
        first_logs = call('logs')
        expected = [(rank,message) for group in MESSAGES for rank,message in group if LEVELS.index(rank) >= LEVELS.index(level)]
        if previous:
            expected = []
        first_activity = first_logs['activity'] or []
        check_history(first_activity,expected,private)
        assert not call('describe')['lastSuccessfulSync']

        restarted_rows = queue.Queue()
        with watching(argv,env,restarted_rows) as restarted:
            assert restarted.pid != proc.pid and restarted_rows.get(timeout=15) == {'serverReachable':True}
        assert peer.calls == [(route,code,True) for route,code in peer.expected]
        report = call('logs')
        activity = report['activity'] or []
        assert activity[:len(first_activity)] == first_activity
        final = list(expected)
        if not previous and level in ('debug','information'):
            final.extend(MESSAGES[0])
        external = log_lines(logs)
        internal = log_lines(profile/'active/activity')
        for lines in (activity,internal,external):
            check_history(lines,final,private)
            if level in ('debug','information'):
                assert sum(line.endswith('Folder monitoring started.') for line in lines) == 2, lines
                assert sum(line.endswith('Folder monitoring stopped.') for line in lines) == 2, lines
        if final:
            assert external and internal
        with closing(sqlite3.connect((profile/'active/sync-state.db').as_uri()+'?mode=ro',uri=True)) as db:
            assert db.execute('SELECT count(*) FROM sync_entries').fetchone() == (0,)
            assert db.execute('SELECT count(*) FROM sync_account_status').fetchone() == (0,)
        assert list(folder.iterdir()) == [] and not call('describe')['lastSuccessfulSync']
        return dict(level=level, firstPid=proc.pid, reopenedPid=restarted.pid, stopCodes=[proc.returncode,restarted.returncode],
                    live=observations, routes=[dict(route=route,status=code,authenticated=auth) for route,code,auth in peer.calls],
                    messagesBeforeRestart=expected, messagesAfterRestart=final, externalLogLines=len(external),
                    privateLogLines=len(internal), restartedActivity=activity, externalFiles=[p.name for p in sorted(logs.glob('*.log'))])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous',action='store_true',help='observe the 8a37872 live-only connection status')
    parser.add_argument('--level',choices=LEVELS,help='run just one log level')
    parser.add_argument('--output',type=Path)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    levels = (args.level,) if args.level else LEVELS
    with tempfile.TemporaryDirectory(prefix='ifw-connection-history-') as name, ThreadPoolExecutor(max_workers=len(levels)) as pool:
        jobs = []
        for level in levels:
            area = Path(name).resolve()/level
            area.mkdir()
            jobs.append(pool.submit(trial, worker, area, level, args.previous))
        cases = [job.result() for job in jobs]
    assert not Path(name).exists()
    with worker.open('rb') as binary:
        digest = hashlib.file_digest(binary,'sha256').hexdigest()
    result = dict(sourceRevision=worker.with_name('REVISION.txt').read_text().strip(), workerSha256=digest,
                  previous=args.previous, cases=cases, tempRemoved=True)
    text = json.dumps(result,indent=2)+'\n'
    if args.output:
        args.output.write_text(text,encoding='utf-8')
    else:
        print(text,end='')


if __name__ == '__main__':
    main()

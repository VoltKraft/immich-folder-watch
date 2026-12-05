"""Observe the ping socket while a stop request waits for an acknowledged in-flight upload."""
import argparse
import base64
from contextlib import closing
from email import policy
from email.parser import BytesParser
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import select
import sqlite3
import subprocess
import tempfile
import threading
import time

from connection_status import KEY, ROUTES


PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Wl6PEkAAAAASUVORK5CYII=')
ASSET_ID = 'ae5568a6-0163-46df-901a-e11e65dc55cf'


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def reply(self, status, value):
        body = json.dumps(value).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.server.requests.append(['GET',self.path])
        if self.path != ROUTES[0] or self.headers.get('x-api-key') != KEY:
            return self.reply(403,{})
        self.server.ping_started.set()
        try:
            while not self.server.answer_ping.is_set():
                if select.select([self.connection],[],[],0.05)[0]:
                    received = self.connection.recv(1)
                    self.server.closure = 'EOF' if not received else 'unexpected request bytes'
                    self.server.ping_closed.set()
                    return
            self.reply(200,{})
        except ConnectionResetError:
            self.server.closure = 'TCP reset'
            self.server.ping_closed.set()

    def do_POST(self):
        self.server.requests.append(['POST',self.path])
        if self.path!='/api/assets' or self.headers.get('x-api-key') != KEY:
            return self.reply(403,{})
        length = int(self.headers['Content-Length'])
        body = self.rfile.read(length)
        message = BytesParser(policy=policy.default).parsebytes(
            b'Content-Type: '+self.headers['Content-Type'].encode()+b'\r\n\r\n'+body)
        parts = [p for p in message.iter_parts() if p.get_param('name',header='content-disposition')=='assetData']
        part, = parts
        assert len(body) == length and part.get_payload(decode=True) == PNG
        self.server.upload = dict(multipartBytes=len(body), originalBytes=len(PNG), sha256=hashlib.sha256(PNG).hexdigest())
        self.server.body_received.set()
        if not self.server.accept_upload.wait(timeout=45):
            return self.reply(503,{})
        self.reply(201,{'id':ASSET_ID,'status':'created'})


def database(profile):
    path = (profile/'active/sync-state.db').as_uri()+'?mode=ro'
    with closing(sqlite3.connect(path,uri=True)) as db:
        rows = db.execute('SELECT rowid,relative_path,asset_id,file_size,status,direction FROM sync_entries').fetchall()
        clocks = [r[0] for r in db.execute('SELECT last_successful_sync_utc FROM sync_account_status')]
        return rows, clocks


def trial(worker, area, previous):
    profile, media, logs = area/'profile', area/'media', area/'logs'
    media.mkdir()
    logs.mkdir()
    local = media/'pending-ack.png'
    local.write_bytes(PNG)
    original = local.stat()
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1', HOME=str(area), XDG_CONFIG_HOME=str(area/'config'), XDG_DATA_HOME=str(area/'data'))
    argv = [str(worker),'--profile',str(profile)]

    def call(verb, draft=None):
        output = subprocess.run([*argv,verb],env=env,input=json.dumps(draft) if draft else None,
                                capture_output=True,text=True,encoding='utf-8',timeout=20,check=True)
        return json.loads(output.stdout)

    with ThreadingHTTPServer(('127.0.0.1',0),Peer) as peer:
        peer.body_received, peer.ping_started, peer.ping_closed = threading.Event(),threading.Event(),threading.Event()
        peer.answer_ping, peer.accept_upload = threading.Event(),threading.Event()
        peer.requests = []
        peer.closure = None
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            draft = call('describe')
            draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api',allowInsecureHttp=True,apiKey=KEY,
                         batchIntervalSeconds=180,maxBatchSize=1,sources=[dict(mode='uploadAll',path=str(media),albumName='',extensions=['.png'])],
                         logging=dict(draft['logging'],target='file',level='debug',logDirectory=str(logs)))
            call('save',draft)
            with subprocess.Popen([*argv,'watch','--connection-status'],env=env,stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,encoding='utf-8') as proc:
                status = queue.Queue()
                def receive():
                    for line in proc.stdout:
                        row = json.loads(line)
                        if 'serverReachable' in row:
                            status.put(row['serverReachable'])
                reader = threading.Thread(target=receive)
                reader.start()
                try:
                    assert peer.ping_started.wait(timeout=12) and peer.body_received.wait(timeout=12)
                    assert database(profile) == ([],[]) and status.empty()
                    started = time.monotonic()
                    proc.stdin.write('stop\n')
                    proc.stdin.flush()
                    published = []
                    if previous:
                        assert not peer.ping_closed.wait(timeout=2), peer.closure
                        # A real status from the old worker proves it still consumed this reply after Stop.
                        peer.answer_ping.set()
                        published.append(status.get(timeout=8))
                        assert published == [True]
                    else:
                        assert peer.ping_closed.wait(timeout=8), 'The monitor still has an open HTTP connection after Stop'
                        assert peer.closure in ('EOF','TCP reset'), peer.closure
                        assert status.empty()
                    elapsed = time.monotonic()-started
                    assert proc.poll() is None and not peer.accept_upload.is_set()
                    assert database(profile) == ([],[])
                    peer.accept_upload.set()
                    assert proc.wait(timeout=15)==0, proc.stderr.read()
                finally:
                    peer.answer_ping.set()
                    peer.accept_upload.set()
                    if proc.poll() is None:
                        proc.kill()
                        proc.wait(timeout=10)
                    reader.join(timeout=5)
                assert not reader.is_alive() and status.empty()
            rows, clocks = database(profile)
            assert len(clocks)==1 and len(rows)==1 and list(rows[0][1:])==[local.name,ASSET_ID,len(PNG),0,0]
            assert local.read_bytes()==PNG and os.path.samestat(local.stat(),original)
            activity = call('logs')['activity']
            file_lines = [line for p in sorted(logs.glob('*.log')) for line in p.read_text(encoding='utf-8').splitlines()]
            for lines in (activity,file_lines):
                assert sum('Upload succeeded for' in line and ASSET_ID in line for line in lines)==1
                assert not any('ping' in line or 'connectivity' in line or 'server-info' in line for line in lines), lines
                assert all(KEY not in line for line in lines)
            reopened = call('scan')
            assert reopened['unchanged']==1 and not any(reopened[k] for k in ('uploaded','downloaded','pending','failed'))
            assert database(profile)==(rows,clocks)
            assert sorted(peer.requests)==sorted([['GET',ROUTES[0]],['POST','/api/assets']]),peer.requests
            return dict(pid=proc.pid, stopwatchSeconds=round(elapsed,3), pingSocketWhileUploadResponseHeld=peer.closure,
                        statusAfterStop=published, upload=peer.upload, requests=peer.requests,
                        watchExit=proc.returncode, mappings=rows, accountClock=clocks[0], activity=activity,
                        fileLogLines=len(file_lines), unchangedAfterRestart=reopened['unchanged'])
        finally:
            peer.answer_ping.set()
            peer.accept_upload.set()
            peer.shutdown()
            thread.join()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker',type=Path)
    parser.add_argument('--previous',action='store_true',help='observe late ping publication on 8a37872')
    parser.add_argument('--output',type=Path)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='ifw-connection-stop-') as name:
        result = trial(worker,Path(name).resolve(),args.previous)
    assert not Path(name).exists()
    with worker.open('rb') as binary:
        digest = hashlib.file_digest(binary,'sha256').hexdigest()
    result.update(sourceRevision=worker.with_name('REVISION.txt').read_text().strip(),workerSha256=digest,
                  previous=args.previous,tempRemoved=True)
    text = json.dumps(result,indent=2)+'\n'
    if args.output:
        args.output.write_text(text,encoding='utf-8')
    else:
        print(text,end='')


if __name__ == '__main__':
    main()

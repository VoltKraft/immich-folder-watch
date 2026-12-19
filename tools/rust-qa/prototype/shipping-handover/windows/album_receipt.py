"""Exercise the packaged worker when an album upload succeeds without a usable asset ID."""
from contextlib import closing
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import threading

FLOW = runpy.run_path(str(Path(__file__).resolve().parents[2]/'worker_flow.py'))
WATCH = runpy.run_path(str(Path(__file__).resolve().parents[2]/'upload_new_stop.py'))
ID = 'synthetic-photo-id'
ALBUM = 'Album with a missing upload ID'


class Album(FLOW['Peer']):
    def respond(self, code, data):
        if self.command == 'POST' and self.path == '/api/assets' and code == 201:
            if len(self.server.uploads) == 1:
                return super().respond(201, {'status':'created'})
            assert self.server.release_duplicate.wait(35)
            return super().respond(200, {'id':ID,'status':'duplicate'})
        if self.command == 'GET' and self.path == '/api/albums':
            return super().respond(200, [{'id':'album-id','albumName':ALBUM}])
        if self.command == 'GET' and self.path == '/api/assets/'+ID+'/original':
            self.server.original_reads += 1
        return super().respond(code,data)

    def do_PUT(self):
        assert self.headers.get('x-api-key') == FLOW['KEY'] and self.path == '/api/albums/album-id/assets'
        assert json.loads(self.rfile.read(int(self.headers['Content-Length']))) == {'ids':[ID]}
        self.server.assigned.append(ID)
        self.respond(200,[{'id':ID,'success':True}])


def case(worker, root, cleanup):
    profile, media = root/'profile', root/'media'
    media.mkdir(parents=True)
    photo = media/'album-original.jpg'
    data = b'album member with a delayed asset ID\n'

    def run(command, draft=None, fail=False):
        result = subprocess.run([worker,'--profile',profile,command], input=json.dumps(draft) if draft else '',
                                text=True,capture_output=True,timeout=45)
        assert FLOW['KEY'] not in result.stdout+result.stderr
        assert (result.returncode != 0) == fail, (command,result.returncode,result.stdout,result.stderr)
        return json.loads(result.stdout)

    def rows():
        with closing(sqlite3.connect((profile/'active/sync-state.db').as_uri()+'?mode=ro',uri=True)) as db:
            return dict(mappings=db.execute('SELECT asset_id,album_name FROM sync_entries').fetchall(),
                        clocks=db.execute('SELECT last_successful_sync_utc FROM sync_account_status').fetchall())

    with ThreadingHTTPServer(('127.0.0.1',0),Album) as peer:
        peer.uploads, peer.assigned, peer.original_reads = [], [], 0
        peer.release_duplicate = threading.Event()
        thread = threading.Thread(target=peer.serve_forever,daemon=True)
        thread.start()
        try:
            run('save',dict(run('describe'),serverUrl=f'http://127.0.0.1:{peer.server_port}/api',
                            allowInsecureHttp=True,apiKey=FLOW['KEY'],maxAttempts=2,baseDelayMilliseconds=300,batchIntervalSeconds=1,
                            sources=[dict(path=str(media),mode='uploadAll',extensions=['.jpg'],albumName=ALBUM,deleteAfterUpload=cleanup)]))
            with WATCH['monitoring']([worker,'--profile',profile],os.environ.copy()) as (watcher,reports):
                WATCH['wait_report'](reports,lambda r: r['failed'] == r['pending'] == 0,timeout=35)
                photo.write_bytes(data)
                identity = photo.stat().st_ino
                first = WATCH['wait_report'](reports,lambda r: r['failed'] == 1,timeout=35)
                assert first['pending'] == 1 and not first['uploaded'] and rows() == {'mappings':[],'clocks':[]},first
                assert photo.stat().st_ino == identity and photo.read_bytes() == data and peer.uploads[:1] == [data]
                assert peer.assigned == [] and peer.original_reads == 0
                peer.release_duplicate.set()
                second = WATCH['wait_report'](reports,lambda r: r['uploaded'] == 1,timeout=35)
                assert WATCH['stop'](watcher) == 0
            assert second['uploaded'] == 1 and not second['failed'] and peer.uploads == [data,data]
            final = rows()
            assert final['clocks'] == [(second['lastSuccessfulSync'],)] and peer.assigned == [ID]
            if cleanup:
                assert not photo.exists() and peer.original_reads == 1 and not final['mappings']
            else:
                assert photo.stat().st_ino == identity and photo.read_bytes() == data and not peer.original_reads
                assert final['mappings'] == [(ID,ALBUM)]
            third = run('scan')
            assert not third['uploaded'] and not third['failed'] and len(peer.uploads) == 2
            return dict(cleanup=cleanup, missingIdRefused=True, retryInSameWorker=True, assetId=ID, albumAssignments=len(peer.assigned),
                        originalReads=peer.original_reads, lastSuccessfulSync=second['lastSuccessfulSync'], duplicateReceipts=1)
        finally:
            peer.release_duplicate.set()
            peer.shutdown()
            thread.join(5)


def verify(worker, root):
    return [case(worker,root/name,cleanup) for name,cleanup in [('keep',False),('cleanup',True)]]

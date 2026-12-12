"""Exercise a withheld or incomplete reply after real Immich has stored an upload."""
import argparse
from contextlib import closing, contextmanager
import email
from email import policy
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import threading
from urllib.parse import urlsplit

from immich_server import PERMISSIONS, SERVER, create_api_keys, disposable_server, png
from upload_new_stop import monitoring, wait_report


class ReplyGate(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def forward(self):
        gate = self.server
        if self.headers.get('x-api-key') != gate.key or not self.path.startswith('/api/'):
            self.send_error(403)
            return
        if self.path.startswith('/api/socket.io') or self.command == 'DELETE':
            if self.command == 'DELETE':
                gate.deletions.append(self.path)
            self.send_error(403)
            return
        size = int(self.headers.get('Content-Length', 0))
        assert 0 <= size <= 1024 * 1024
        body = self.rfile.read(size)
        headers = {'x-api-key': gate.key}
        if 'Content-Type' in self.headers:
            headers['Content-Type'] = self.headers['Content-Type']
        with closing(http.client.HTTPConnection(gate.target.hostname, gate.target.port, timeout=20)) as upstream:
            upstream.request(self.command, self.path, body, headers)
            response = upstream.getresponse()
            status, content_type = response.status, response.getheader('Content-Type')
            reply = response.read(2 * 1024 * 1024 + 1)
            assert len(reply) <= 2 * 1024 * 1024
        if self.command == 'POST' and self.path == '/api/assets':
            multipart = email.message_from_bytes(b'Content-Type: ' + headers['Content-Type'].encode() +
                                                 b'\r\n\r\n' + body, policy=policy.default)
            media, = [part for part in multipart.iter_parts()
                      if part.get_param('name', header='content-disposition') == 'assetData']
            digest = hashlib.sha256(media.get_payload(decode=True)).hexdigest()
            event = dict(httpStatus=status, filename=media.get_filename(), originalSha256=digest)
            if 200 <= status < 300:
                data = json.loads(reply)
                event.update(id=data['id'], status=data['status'])
            gate.posts.append(event)
            if event.get('status') == 'created' and not gate.accepted.is_set():
                gate.accepted.set()
                assert gate.release.wait(60), 'Upload observer did not release its first reply'
                if gate.omit_id:
                    reply = b'{"status":"created"}'
                else:
                    self.close_connection = True
                    return
            elif event.get('status') == 'duplicate' and gate.omit_id:
                assert gate.release_duplicate.wait(45), 'Duplicate reply observer timed out'
        self.send_response(status)
        if content_type:
            self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = forward


@contextmanager
def gated_peer(peer, key, omit_id):
    with ThreadingHTTPServer(('127.0.0.1', 0), ReplyGate) as gate:
        gate.key, gate.target, gate.omit_id = key, urlsplit(peer.url), omit_id
        gate.accepted, gate.release, gate.release_duplicate = (threading.Event() for _ in range(3))
        gate.posts, gate.deletions = [], []
        serving = threading.Thread(target=gate.serve_forever)
        serving.start()
        try:
            yield gate
        finally:
            gate.release.set()
            gate.release_duplicate.set()
            gate.shutdown()
            serving.join()


def stored(profile):
    path = (profile / 'active/sync-state.db').as_uri()
    with closing(sqlite3.connect(path + '?mode=ro', uri=True)) as db:
        assert db.execute('PRAGMA integrity_check').fetchone() == ('ok',)
        return (db.execute('SELECT relative_path, asset_id FROM sync_entries ORDER BY rowid').fetchall(),
                db.execute('SELECT account_scope, last_successful_sync_utc FROM sync_account_status ORDER BY rowid').fetchall())


def trial(worker, root, peer, key, mode, cleanup, omit_id=False):
    case = mode + ('-delete' if cleanup else '') + ('-missing-id' if omit_id else '')
    profile, media = root / ('profile-' + case), root / ('media-' + case)
    media.mkdir()
    photo = media / (case + '.png')
    original = png()
    digest = hashlib.sha256(original).hexdigest()
    headers = {'x-api-key': key}
    album = peer.call('POST', '/albums', {'albumName': case}, headers)['id']
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(root), XDG_CONFIG_HOME=str(root / 'config'), XDG_DATA_HOME=str(root / 'data'))
    cmd = [worker, '--profile', profile]

    def run(verb, draft=None):
        result = subprocess.run([*cmd, verb], env=env, input=json.dumps(draft) if draft else None,
                                text=True, capture_output=True, timeout=45, check=True)
        assert key not in result.stdout + result.stderr
        return json.loads(result.stdout)

    def assets(**filters):
        result = peer.call('POST', '/search/metadata', dict(page=1, **filters), headers)['assets']
        assert result.get('nextPage') is None
        return [item['id'] for item in result['items'] if item['originalFileName'] == photo.name]

    with gated_peer(peer, key, omit_id) as gate:
        run('save', dict(run('describe'), serverUrl=f'http://127.0.0.1:{gate.server_port}/api',
                         allowInsecureHttp=True, apiKey=key, batchIntervalSeconds=1,
                         fileReadyTimeoutSeconds=2, maxAttempts=2 if omit_id else 1, baseDelayMilliseconds=250,
                         sources=[dict(path=str(media), mode=mode, albumName=case,
                                       extensions=['.png'], deleteAfterUpload=cleanup)]))
        with monitoring(cmd, env) as (watcher, reports):
            wait_report(reports, lambda r: r['pending'] == r['failed'] == 0)
            before = stored(profile)
            assert not before[0] and not assets()
            photo.write_bytes(original)
            identity = photo.stat()
            assert gate.accepted.wait(35), (case, gate.posts)
            created, = [p for p in gate.posts if p.get('status') == 'created']
            asset = created['id']
            assert created['httpStatus'] == 201 and created['originalSha256'] == digest
            assert assets() == [asset] and not assets(albumIds=[album])
            assert peer.call('GET', '/assets/' + asset + '/original', headers=headers, raw=True) == original
            assert os.path.samestat(identity, photo.stat()) and photo.read_bytes() == original
            assert watcher.poll() is None and stored(profile) == before
            if omit_id:
                # The account clock, mapping and the local inbox file must survive the refused reply.
                gate.release.set()
                refused = wait_report(reports, lambda r: r['failed'] > 0)
                assert refused['pending'] == 1 and not refused['uploaded'], (case, refused)
                assert stored(profile) == before and photo.read_bytes() == original
                gate.release_duplicate.set()
                retried = wait_report(reports, lambda r: r['uploaded'] == 1)
                watcher.stdin.write('stop\n')
                watcher.stdin.flush()
                assert watcher.wait(timeout=10) == 0
            else:
                watcher.kill()
                assert watcher.wait(timeout=8) == -9
                gate.release.set()
        if not omit_id:
            assert stored(profile) == before and os.path.samestat(identity, photo.stat()) and photo.read_bytes() == original
            retried = run('scan')
        assert retried['uploaded'] == 1 and not retried['failed'] and not retried['pending'], (case, retried)
        accepted = [p for p in gate.posts if 'status' in p]
        assert [(p['httpStatus'], p['status'], p['id']) for p in accepted] == [
            (201, 'created', asset), (200, 'duplicate', asset)]
        assert all(p['originalSha256'] == digest and p['filename'] == photo.name for p in gate.posts)
        assert assets() == assets(albumIds=[album]) == [asset]
        assert peer.call('GET', '/assets/' + asset + '/original', headers=headers, raw=True) == original
        if cleanup:
            assert not photo.exists()
        else:
            assert os.path.samestat(identity, photo.stat()) and photo.read_bytes() == original
        after = stored(profile)
        assert after[0] == ([] if cleanup else [(photo.name, asset)])
        assert len(after[1]) == 1 and after[1][0][1] == retried['lastSuccessfulSync']
        posts = list(gate.posts)
        final = run('scan')
        assert not any(final[k] for k in ('uploaded', 'failed', 'pending', 'downloaded'))
        assert posts == gate.posts and not gate.deletions and after == stored(profile)
        return dict(case=case, posts=posts, assetId=asset, originalSha256=digest,
                    interruptedBy='missingId' if omit_id else 'processKill',
                    localStateUnchangedBeforeRetry=True, finalScan=final, remoteAssets=1,
                    recoveredClock=after[1][0][1], originalRemovedAfterVerification=cleanup)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--missing-id-only', action='store_true', help='run only the incomplete-response comparison')
    args = parser.parse_args()
    binary = args.worker.resolve(strict=True)
    with disposable_server() as (root, peer):
        _, (key,) = create_api_keys(peer, PERMISSIONS)
        version = peer.call('GET', '/server/version', headers={'x-api-key': key})
        cases = [] if args.missing_id_only else [
            trial(binary, root, peer, key, mode, cleanup) for mode, cleanup in
            [('uploadAll', False), ('uploadNew', False), ('sync', False), ('uploadAll', True)]]
        cases.append(trial(binary, root, peer, key, 'uploadAll', True, omit_id=True))
    with binary.open('rb') as exe:
        worker_sha = hashlib.file_digest(exe, 'sha256').hexdigest()
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open('x') as out:
        json.dump(dict(server=version, image=SERVER, workerSha256=worker_sha, cases=cases), out, indent=2)
        out.write('\n')


if __name__ == '__main__':
    main()

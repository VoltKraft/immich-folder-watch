"""Compare stdin EOF with losing both editor pipes during an uploadNew request."""
import argparse
from contextlib import contextmanager
from email import policy
from email.parser import BytesParser
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import tempfile
import threading
import zlib

from connection_stop import KEY, ROUTES, Peer, database


def pixel(value):
    """Make distinct one-pixel greyscale PNGs without external image inputs."""
    def chunk(tag, data):
        return (len(data).to_bytes(4, 'big') + tag + data +
                zlib.crc32(tag + data).to_bytes(4, 'big'))

    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', b'\0\0\0\1\0\0\0\1\x08\0\0\0\0')
            + chunk(b'IDAT', zlib.compress(bytes([0, value]))) + chunk(b'IEND', b''))


EXISTING, FIRST, LATE = 'existing.png', 'held.png', 'late.png'
FILES = {name: pixel(n) for n, name in enumerate((EXISTING, FIRST, LATE))}
IDS = {FIRST: '5120d648-c202-45ac-8f83-f48d3aa90f16', LATE: 'b6927be8-2dd4-471d-a77b-a5aed51f4fc2'}
WATCH = ['watch', '--progress', '--connection-status', '--connection-details']


def original(content_type, body):
    """Identify a request by exact original bytes, independent of multipart metadata."""
    message = BytesParser(policy=policy.default).parsebytes(
        b'Content-Type: ' + content_type.encode() + b'\r\n\r\n' + body)
    parts = [p for p in message.iter_parts() if p.get_param('name', header='content-disposition') == 'assetData']
    if len(parts) == 1:
        data = parts[0].get_payload(decode=True)
        return next((name for name, payload in FILES.items() if payload == data), None)


class HeldUpload(Peer):
    """Use connection_stop's ping socket as an independent witness of worker Stop."""
    def do_POST(self):
        peer = self.server
        peer.requests.append(['POST', self.path])
        if self.path != '/api/assets' or self.headers.get('x-api-key') != KEY:
            return self.reply(403, {})
        body = self.rfile.read(int(self.headers['Content-Length']))
        name = original(self.headers['Content-Type'], body)
        peer.posts.append(name)
        if name not in IDS:
            return self.reply(400, {})
        if name == FIRST:
            peer.received.set()
            if not peer.release.wait(timeout=45):
                return self.reply(503, {})
        self.reply(201, {'id': IDS[name], 'status': 'created'})


@contextmanager
def serving():
    with ThreadingHTTPServer(('127.0.0.1', 0), HeldUpload) as peer:
        peer.requests, peer.posts = [], []
        peer.received, peer.release = threading.Event(), threading.Event()
        peer.ping_started, peer.ping_closed, peer.answer_ping = (threading.Event() for _ in range(3))
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            yield peer
        finally:
            peer.release.set()
            peer.answer_ping.set()
            peer.shutdown()
            thread.join()


def read_baseline(pipe, reports):
    # End the reader before closing stdout. A live readline can itself keep the
    # pipe open, hiding the broken return channel until the upload completes.
    for line in pipe:
        event = json.loads(line)
        if 'unchanged' in event and (event['failed'] or not event['pending']):
            reports.append(event)
            return


def held_watch(argv, env, media, profile, peer, disconnect, log_failure=False, close_stderr=False):
    with subprocess.Popen([*argv, *WATCH], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as proc:
        reports = []
        reader = threading.Thread(target=read_baseline, args=(proc.stdout, reports))
        reader.start()
        try:
            reader.join(timeout=15)
            assert not reader.is_alive() and len(reports) == 1, 'No initial inventory'
            initial, = reports
            counts = {k: initial[k] for k in ('uploaded', 'downloaded', 'failed', 'pending', 'unchanged')}
            assert counts == dict(uploaded=0, downloaded=0, failed=0, pending=0, unchanged=1), counts
            (media / FIRST).write_bytes(FILES[FIRST])
            assert peer.received.wait(15) and peer.ping_started.is_set(), 'No held upload and ping'
            assert not peer.ping_closed.is_set() and peer.posts == [FIRST]
            assert database(profile) == ([], [])
            late = media / LATE
            late.write_bytes(FILES[LATE])
            identity = late.stat()
            if log_failure:
                # This profile belongs to this run. Preserve its original log
                # directory while an ordinary file occupies the required name.
                log = profile / 'active/activity'
                saved = profile.parent / 'saved-activity'
                assert log.is_dir() and not saved.exists()
                log.rename(saved)
                log.write_bytes(b'private test marker')
            if close_stderr:
                proc.stderr.close()
            if disconnect:
                proc.stdout.close()
            proc.stdin.close()
            assert peer.ping_closed.wait(8) and peer.closure in ('EOF', 'TCP reset')
            assert proc.poll() is None and not peer.release.is_set() and database(profile) == ([], [])
            peer.release.set()
            exit_code = proc.wait(timeout=25)
            errors = b'' if close_stderr else proc.stderr.read()
            assert KEY.encode() not in errors
            diagnostic = b'The private activity log could not be updated.' in errors
            if log_failure:
                assert log.read_bytes() == b'private test marker'
                log.unlink()
                saved.rename(log)
                assert close_stderr or diagnostic, 'The control did not encounter the log failure'
            if not disconnect:
                summaries = [json.loads(line) for line in proc.stdout]
                assert any(s.get('uploaded') == 1 and not s['failed'] for s in summaries)
            assert os.path.samestat(identity, late.stat())
            return dict(pid=proc.pid, watchExit=exit_code, stderrBytes=None if close_stderr else len(errors),
                        stderrClosed=close_stderr, logBlocked=log_failure, logDiagnostic=diagnostic,
                        brokenPipe=b'broken pipe' in errors.lower(), stdoutClosed=disconnect,
                        stopBeforeReply=peer.closure, nativeWatchSources=initial['nativeWatchSources'])
        finally:
            peer.release.set()
            if proc.poll() is None:
                proc.kill()
                proc.wait(timeout=10)
            reader.join(timeout=5)


def snapshot(profile, peer):
    rows, clocks = database(profile)
    return dict(rows=sorted(rows), clocks=clocks, posts=peer.posts.copy())


def matches(state, names):
    rows = state['rows']
    return (state['posts'] == names and len(rows) == len(names)
            and len({r[0] for r in rows}) == len(names)
            and all(list(row[1:]) == [name, IDS[name], len(FILES[name]), 0, 0]
                    for row, name in zip(rows, names))
            and len(state['clocks']) == 1 and bool(state['clocks'][0]))


def verdict(result):
    """Require the late arrival exactly once, with the original first row and a stable second restart."""
    before, after, repeat = (result[k] for k in ('afterExit', 'firstRestart', 'secondRestart'))
    return (result['watchExit'] == 0 and matches(before, [FIRST]) and matches(after, [FIRST, LATE])
            and before['rows'][0] == after['rows'][0] and before['clocks'][0] < after['clocks'][0]
            and after == repeat and result['restartUploads'] == [1, 0])


def trial(worker, area, peer, disconnect, log_failure=False, close_stderr=False):
    profile, media = area / 'profile', area / 'media'
    media.mkdir()
    (media / EXISTING).write_bytes(FILES[EXISTING])
    argv = [str(worker), '--profile', str(profile)]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1', HOME=str(area), XDG_CONFIG_HOME=str(area / 'config'),
               XDG_DATA_HOME=str(area / 'data'), XDG_STATE_HOME=str(area / 'state'))

    def call(verb, draft=None):
        output = subprocess.run([*argv, verb], env=env, input=json.dumps(draft) if draft else '',
                                capture_output=True, text=True, encoding='utf-8', timeout=30, check=True)
        return json.loads(output.stdout)

    draft = call('describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True, apiKey=KEY,
                 batchIntervalSeconds=1, maxBatchSize=1, fileReadyTimeoutSeconds=5,
                 sources=[dict(mode='uploadNew', path=str(media), albumName='', extensions=['.png'])])
    assert call('save', draft)['sources'][0]['mode'] == 'uploadNew'
    result = held_watch(argv, env, media, profile, peer, disconnect, log_failure, close_stderr)
    result.update(afterExit=snapshot(profile, peer), restartUploads=[])
    for stage in ('firstRestart', 'secondRestart'):
        report = call('scan')
        assert not any(report[k] for k in ('failed', 'pending', 'downloaded'))
        result['restartUploads'].append(report['uploaded'])
        result[stage] = snapshot(profile, peer)
    assert {p.name: p.read_bytes() for p in media.iterdir()} == FILES
    assert sorted(peer.requests) == sorted([['GET', ROUTES[0]]] + [['POST', '/api/assets']] * len(peer.posts))
    result['passed'] = verdict(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--output', type=Path, help='New JSON file, default stdout')
    args = parser.parse_args()
    if not __debug__:
        parser.error('Assertions must be enabled')
    worker = args.worker.resolve(strict=True)
    result = dict(sourceRevision=worker.with_name('REVISION.txt').read_text().strip(),
                  watchArguments=WATCH, originals={n: hashlib.sha256(b).hexdigest() for n, b in FILES.items()})
    with worker.open('rb') as binary:
        result['workerSha256'] = hashlib.file_digest(binary, 'sha256').hexdigest()
    cases = {'stdinOnly': (False, False, False), 'bothPipes': (True, False, False),
             'logControl': (False, True, False), 'allPipes': (True, True, True)}
    for key, options in cases.items():
        with tempfile.TemporaryDirectory(prefix='ifw-disconnect-') as name, serving() as peer:
            result[key] = trial(worker, Path(name).resolve(), peer, *options)
        assert not Path(name).exists()
    result['tempRemoved'] = True
    result['passed'] = all(result[key]['passed'] for key in cases)
    text = json.dumps(result, indent=2) + '\n'
    if args.output:
        with args.output.open('x', encoding='utf-8') as output:
            output.write(text)
    else:
        print(text, end='')
    return 0 if result['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())

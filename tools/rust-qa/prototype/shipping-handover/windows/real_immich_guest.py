"""Exercise the ordinary Windows desktop against the host's disposable Immich via COM2."""
import base64
from contextlib import closing, nullcontext
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading

DISC = Path(__file__).resolve().parent
WIN = runpy.run_path(str(DISC / "windows_guest.py"))
PORT = r"""
$ErrorActionPreference='Stop'
$port=[IO.Ports.SerialPort]::new('COM2',115200,'None',8,'One')
$port.ReadTimeout=30000
$port.Open()
try {
    $port.WriteLine('')
    $port.WriteLine('IFW-IMMICH READY')
    [Console]::WriteLine('ready')
    while ($null -ne ($line=[Console]::ReadLine())) {
        $port.WriteLine('IFW-IMMICH '+$line)
        [Console]::WriteLine($port.ReadLine())
    }
} finally {$port.Dispose()}
"""
MARKER = 'private-windows-immich-trial'


class Relay(BaseHTTPRequestHandler):
    def log_message(self, *_):
        pass

    def forward(self):
        if self.command == 'POST' and self.path == self.server.publish_path:
            assert self.headers.get('Content-Length') == '0'
            reply = self.server.exchange({'publishRemote': True})
            assert reply['assetId']
            self.send_response(204)
            self.end_headers()
            return
        if not self.path.startswith('/api/'):
            self.send_error(404)
            return
        size = int(self.headers.get('Content-Length', 0))
        assert not self.headers.get('Transfer-Encoding') and 0 <= size <= 65536
        key = self.headers.get('x-api-key')
        assert key in (None, MARKER)
        raw = self.rfile.read(size)
        assert len(raw) == size
        reply = self.server.exchange(dict(method=self.command, path=self.path, authenticated=key == MARKER,
                                          contentType=self.headers.get('Content-Type'), body=base64.b64encode(raw).decode()))
        if hook := getattr(self.server, 'after_forward', None):
            hook(self.command, self.path, raw, reply)
        data = base64.b64decode(reply['body'], validate=True)
        self.send_response(reply['status'])
        self.send_header('Content-Length', str(len(data)))
        if reply['contentType']:
            self.send_header('Content-Type', reply['contentType'])
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = forward


def trial(work, server, spec):
    profile, folder = work / 'profile', work / 'Windows Camera'
    folder.mkdir()
    for exe in (WIN['GUI'], WIN['WORKER']):
        disc_name = 'previous-' + exe if spec.get('previous') and not spec.get('acceptedClock') else exe
        shutil.copyfile(DISC / disc_name, work / exe)
    def describe():
        return json.loads(subprocess.check_output([work / WIN['WORKER'], '--profile', profile, 'describe'], timeout=20))
    if spec.get('contrast'):
        assert not describe()['sources']
        (profile / 'active/config.yaml').write_text('localization: {language: en}\nwatch: {sources: []}\n')
        scenario = runpy.run_path(str(DISC / 'contrast.py'))
        return {'contrast': scenario['trial'](work, profile, spec['contrast'], WIN)}
    if spec.get('cleanupRetry') or spec.get('cleanupAlbums'):
        scenario = runpy.run_path(str(DISC / 'cleanup_retry_ntfs.py'))
        return scenario['guest_trial'](work / WIN['WORKER'], work, spec.get('cleanupRetry'), spec.get('cleanupAlbums'))
    if spec.get('acceptedClock'):
        scenario = runpy.run_path(str(DISC / 'accepted_clock_wpf.py'))
        return scenario['guest_trial'](work, profile, spec, WIN)
    if spec.get('permissionReport'):
        scenario = runpy.run_path(str(DISC / 'permission_report.py'))
        return scenario['guest_trial'](work, profile, folder, spec['permissionReport'], WIN, describe)
    if spec.get('keyDisplay') == 'imported':
        scenario = runpy.run_path(str(DISC / 'key_import.py'))
        return scenario['guest_trial'](work, profile, WIN['run_ps'], describe)
    assert not describe()['sources']
    config = profile / 'active/config.yaml'
    config.write_text('localization:\n  language: en\nwatch:\n  sources: []\n  batchIntervalSeconds: 1\n', encoding='utf-8')
    script = (runpy.run_path(str(DISC / 'windows_editor.py'))['EDITOR_HOST']
              + (DISC / 'launch_controls.ps1').read_text('ascii')
              + ((DISC / 'library_immich.ps1').read_text('ascii') if spec.get('library') else '')
              + (DISC / 'real_immich.ps1').read_text('ascii'))
    photo = folder / 'windows-camera.png'
    url = f'http://127.0.0.1:{server.server_port}/api'
    env = dict(os.environ, IFW_EDITOR_PROFILE=str(profile), IFW_EDITOR_EXE=str(work / WIN['GUI']),
               IFW_TRIAL_URL=url, IFW_TRIAL_KEY=MARKER, IFW_TRIAL_PHOTO=str(photo),
               IFW_TRIAL_SAMPLE=str(DISC / 'sample.png'))
    if spec.get('liveLogs'):
        scenario = runpy.run_path(str(DISC / 'live_activity.py'))
        return scenario['trial'](work, profile, folder, server, spec, env, WIN, describe)
    if spec.get('transferLogs'):
        scenario = runpy.run_path(str(DISC/'transfer_logs.py'))
        return scenario['guest_trial'](work, profile, server, spec, env, WIN, describe)
    if spec.get('keyDisplay'):
        scenario = runpy.run_path(str(DISC / 'key_display.py'))
        return scenario['guest_trial'](work, profile, url, spec['keyDisplay'], WIN['run_ps'], describe)
    if spec.get('scanRevision'):
        scenario = runpy.run_path(str(DISC / 'scan_revision.py'))
        return scenario['guest_trial'](work, profile, server, spec, env, WIN['run_ps'], describe)
    if spec.get('reservedAlbum') or spec.get('albumSeparators'):
        scenario = runpy.run_path(str(DISC / 'reserved_album_immich.py'))
        return scenario['guest_trial'](work, folder, profile, server, spec, env, WIN, describe)
    if spec.get('library'):
        scenario = runpy.run_path(str(DISC / 'library_immich.py'))
        return scenario['guest_trial'](profile, folder, server, spec, script, env, WIN['run_ps'], describe)
    observations = []
    for phase in ('upload', 'restart'):
        ui = WIN['run_ps'](script, env=dict(env, IFW_TRIAL_PHASE=phase), timeout=160)
        state = describe()
        source, = state['sources']
        assert state['serverUrl'] == url and state['hasApiKey'] and state['lastSuccessfulSync']
        assert source['path'] == str(folder) and source['albumName'] == folder.name and source['mode'] == 'uploadNew'
        with closing(sqlite3.connect((profile / 'active/sync-state.db').as_uri() + '?mode=ro', uri=True)) as db:
            row, = db.execute('SELECT relative_path,album_name,asset_id FROM sync_entries')
        assert row[:2] == (photo.name, folder.name)
        assert photo.read_bytes() == (DISC / 'sample.png').read_bytes() and ui['exit'] == 0
        snapshot = dict(assetId=row[2], album=row[1], filename=row[0], sha256=hashlib.sha256(photo.read_bytes()).hexdigest(),
                        fileId=photo.stat().st_ino, configRevision=state['revision'], clock=state['lastSuccessfulSync'])
        assert snapshot['sha256'] == spec['files']['sample.png'] and snapshot['fileId']
        assert server.exchange(dict(check=phase, snapshot=snapshot)) == {'verified': phase}
        observations.append(dict(ui=ui, snapshot=snapshot))
    first, again = observations
    assert again['snapshot'] == first['snapshot']
    assert all(again['ui'][k] != first['ui'][k] for k in ('editorPid', 'workerPid'))
    result = {'observations': observations}
    if spec.get('filenameCase'):
        scenario = runpy.run_path(str(DISC / 'filename_immich.py'))
        result['filenameObservations'] = scenario['guest_trial'](
            profile, folder, server, spec, script, env, WIN['run_ps'], describe, again['snapshot'])
        if spec['filenameCase'] == 'fixed':
            checks = {}
            for name, flags in [('reserved', []), ('new-album', ['--new-album']), ('original-path', ['--original-path'])]:
                native = subprocess.run([sys.executable, '-X', 'utf8', '-IB', DISC / 'filename_immich.py', work / WIN['WORKER'], *flags],
                                        cwd=work, capture_output=True, encoding='utf-8', errors='replace', timeout=150)
                if native.returncode == 0:
                    checks[name] = json.loads(native.stdout)
                else:
                    checks[name] = {'error': native.stderr[-4000:], 'stdout': native.stdout[-2000:], 'exit': native.returncode}
            result['filenameWorkerChecks'] = checks
    if spec.get('mirror'):
        env.update(IFW_TRIAL_PUBLISH=url.removesuffix('/api') + server.publish_path,
                   IFW_TRIAL_LOCAL=str(DISC / 'local-mirror.png'), IFW_TRIAL_NESTED=str(DISC / 'nested-local.png'),
                   IFW_TRIAL_SCOPE='hints' if spec['scopeHints'] else 'checkbox')
        mirror = []
        for phase in ('mirror', 'mirror-restart'):
            ui = WIN['run_ps'](script, env=dict(env, IFW_TRIAL_PHASE=phase), timeout=160)
            state = describe()
            source, = state['sources']
            assert source['mode'] == 'sync' and source['path'] == str(folder) and source['albumName'] == folder.name
            with closing(sqlite3.connect((profile / 'active/sync-state.db').as_uri() + '?mode=ro', uri=True)) as db:
                rows = db.execute('SELECT relative_path,album_name,asset_id,direction,status FROM sync_entries').fetchall()
            assert len(rows) == 3
            files = {}
            for name, album, asset_id, direction, status in rows:
                assert name in ('windows-camera.png', 'remote-camera.png', 'local-mirror.png') and name not in files
                assert album == folder.name and direction == int(name == 'remote-camera.png') and status == 0
                local = folder / name
                files[name] = dict(assetId=asset_id, album=album, direction=direction, fileId=local.stat().st_ino,
                                   sha256=hashlib.sha256(local.read_bytes()).hexdigest())
            assert {p.name for p in folder.iterdir()} == set(files) | {'Nested'}
            ignored, = (folder / 'Nested').iterdir()
            assert ignored.name == 'nested-local.png' and ignored.read_bytes() == (DISC / 'nested-local.png').read_bytes()
            assert len(set(f['fileId'] for f in files.values())) == 3 and all(f['fileId'] for f in files.values())
            assert files[photo.name]['fileId'] == first['snapshot']['fileId']
            assert files['local-mirror.png']['sha256'] == spec['files']['local-mirror.png']
            assert state['lastSuccessfulSync'] > first['snapshot']['clock'] and state['revision'] != first['snapshot']['configRevision']
            snapshot = dict(files=files, configRevision=state['revision'], clock=state['lastSuccessfulSync'],
                            ignored=dict(name=ignored.name, fileId=ignored.stat().st_ino, sha256=spec['files'][ignored.name]))
            assert server.exchange(dict(check=phase, snapshot=snapshot)) == {'verified': phase}
            mirror.append(dict(ui=ui, snapshot=snapshot))
        assert mirror[0]['snapshot'] == mirror[1]['snapshot']
        assert all(mirror[0]['ui'][k] != mirror[1]['ui'][k] for k in ('editorPid', 'workerPid'))
        result['mirrorObservations'] = mirror
    return result


def main():
    report = dict(preflight=WIN['preflight']())
    sys.path.insert(0, str(DISC))
    connection = runpy.run_path(str(DISC / 'windows_system_fixture.py'))['Connection']()
    old = connection.settings()
    spec = json.loads((DISC / 'inputs.json').read_bytes())
    for name, digest in spec['files'].items():
        with (DISC / name).open('rb') as stream:
            assert hashlib.file_digest(stream, 'sha256').hexdigest() == digest
    # The WPF copy reconnects to its original loopback peer and saved port.
    # A second listener here could reuse that port on Windows.
    own_peer = (spec.get('contrast') or spec.get('keyDisplay') == 'imported' or spec.get('permissionReport')
                or spec.get('acceptedClock') or spec.get('cleanupRetry') or spec.get('cleanupAlbums'))
    relay = nullcontext(None) if own_peer else ThreadingHTTPServer(('127.0.0.1', 0), Relay)
    with relay as server, tempfile.TemporaryDirectory() as work, subprocess.Popen([*WIN['PS'], PORT], text=True,
            encoding='ascii', stdin=subprocess.PIPE, stdout=subprocess.PIPE) as pipe:
        assert pipe.stdout.readline().strip() == 'ready'
        lock = threading.Lock()
        def exchange(frame):
            with lock:
                pipe.stdin.write(json.dumps(frame, separators=(',', ':')) + '\n')
                pipe.stdin.flush()
                return json.loads(pipe.stdout.readline())
        if server is not None:
            server.exchange = exchange
            server.publish_path = '/test/publish/' + secrets.token_hex(16) if spec.get('mirror') else None
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
        try:
            connection.settings([1, None, None, None])
            report.update(trial(Path(work), server, spec))
        finally:
            if server is not None:
                server.shutdown()
                thread.join()
            pipe.stdin.close()
            connection.settings(old)
            assert [v or None for v in connection.settings()] == [v or None for v in old]
    report.update(revision=spec['revision'], packageSha256=spec['packageSha256'], directRouteRestored=True)
    if spec.get('contrast'):
        # The standard Server account may lack the local shutdown privilege.
        # Leave time for the terminal serial receipt before an allowed OS-initiated shutdown.
        stopped = subprocess.run(['shutdown.exe','/s','/t','12','/d','p:0:0'], capture_output=True, timeout=8)
        report['contrast']['guestShutdownScheduled'] = stopped.returncode == 0
    print(json.dumps(report))


if __name__ == '__main__':
    main()

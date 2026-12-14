"""Exercise the ordinary Windows desktop against an isolated Immich over a serial relay."""
import argparse
import base64
from contextlib import closing, contextmanager, nullcontext
import ctypes
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import platform
import runpy
import secrets
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

DISC = Path(__file__).resolve().parent
PROTOTYPE = DISC if (DISC / "windows_guest.py").is_file() else DISC.parents[1]
WIN = runpy.run_path(str(PROTOTYPE / "windows_guest.py"))
PORT = r"""
$ErrorActionPreference='Stop'
$port=[IO.Ports.SerialPort]::new('@SERIAL_PORT@',115200,'None',8,'One')
$port.ReadTimeout=30000
$port.Open()
try {
    $port.WriteLine('')
    $port.WriteLine('IFW-IMMICH READY')
    @HOST_HANDSHAKE@
    [Console]::WriteLine('ready')
    while ($null -ne ($line=[Console]::ReadLine())) {
        @REPLY_TIMEOUT@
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
        coding = None
        if transform := getattr(self.server, 'encode_metadata', None):
            coding, data = transform(self.command, self.path, self.headers, reply['status'], data)
        self.send_response(reply['status'])
        self.send_header('Content-Length', str(len(data)))
        if coding:
            self.send_header('Content-Encoding', coding)
        if reply['contentType']:
            self.send_header('Content-Type', reply['contentType'])
        self.end_headers()
        self.wfile.write(data)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = forward


def first_launch(server, profile, folder, photo, sample, sample_digest, url, describe, observe):
    observations = []
    for phase in ('upload', 'restart'):
        ui = observe(phase)
        state = describe()
        source, = state['sources']
        assert state['serverUrl'] == url and state['hasApiKey'] and state['lastSuccessfulSync']
        assert source['path'] == str(folder) and source['albumName'] == folder.name and source['mode'] == 'uploadNew'
        with closing(sqlite3.connect((profile / 'active/sync-state.db').as_uri() + '?mode=ro', uri=True)) as db:
            row, = db.execute('SELECT relative_path,album_name,asset_id,direction,status FROM sync_entries')
            (clock,), = db.execute('SELECT last_successful_sync_utc FROM sync_account_status')
        assert row[:2] == (photo.name, folder.name) and row[3:] == (0, 0)
        assert clock == state['lastSuccessfulSync']
        assert photo.read_bytes() == sample.read_bytes() and ui['exit'] == 0
        snapshot = dict(assetId=row[2], album=row[1], filename=row[0], sha256=hashlib.sha256(photo.read_bytes()).hexdigest(),
                        fileId=photo.stat().st_ino, configRevision=state['revision'], clock=state['lastSuccessfulSync'])
        if url.startswith('https://'):
            assert state['allowInsecureHttp'] is False and ui['httpOff'] is True
            snapshot.update(allowInsecureHttp=False, serverUrl=url)
        assert snapshot['sha256'] == sample_digest and snapshot['fileId']
        assert server.exchange(dict(check=phase, snapshot=snapshot)) == {'verified': phase}
        observations.append(dict(ui=ui, snapshot=snapshot))
    first, again = observations
    assert again['snapshot'] == first['snapshot']
    assert all(again['ui'][k] != first['ui'][k] for k in ('editorPid', 'workerPid'))
    return observations


def mirror_observations(server, profile, folder, photo, first, disk, digests, describe, observe):
    """Compare both stopped NTFS inventories with the private server and the original upload."""
    mirror = []
    for phase in ('mirror', 'mirror-restart'):
        ui = observe(phase)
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
        assert ignored.name == 'nested-local.png' and ignored.read_bytes() == (disk / 'nested-local.png').read_bytes()
        assert len(set(f['fileId'] for f in files.values())) == 3 and all(f['fileId'] for f in files.values())
        assert files[photo.name]['fileId'] == first['snapshot']['fileId']
        assert files['local-mirror.png']['sha256'] == digests['local-mirror.png']
        assert state['lastSuccessfulSync'] > first['snapshot']['clock'] and state['revision'] != first['snapshot']['configRevision']
        snapshot = dict(files=files, configRevision=state['revision'], clock=state['lastSuccessfulSync'],
                        ignored=dict(name=ignored.name, fileId=ignored.stat().st_ino, sha256=digests[ignored.name]))
        assert server.exchange(dict(check=phase, snapshot=snapshot)) == {'verified': phase}
        mirror.append(dict(ui=ui, snapshot=snapshot))
    assert mirror[0]['snapshot'] == mirror[1]['snapshot']
    assert all(mirror[0]['ui'][k] != mirror[1]['ui'][k] for k in ('editorPid', 'workerPid'))
    return mirror


def trial(work, server, spec):
    profile, folder = work / 'profile', work / 'Windows Camera'
    folder.mkdir()
    previous = spec.get('previous') and not spec.get('acceptedClock')
    for exe in (WIN['GUI'], WIN['WORKER']):
        disc_name = 'previous-' + exe if previous else exe
        shutil.copyfile(DISC / disc_name, work / exe)
    if spec.get('acceptedClock') or spec.get('keyDisplay') == 'imported':
        # This DVD copies just the binaries. Retain the package revision beside
        # them so the imported-profile observer can identify historical labels.
        pair = spec['previous'] if previous else spec
        with (work / 'REVISION.txt').open('x', encoding='ascii') as marker:
            marker.write(pair['revision'])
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
    def observe(phase):
        return WIN['run_ps'](script, env=dict(env, IFW_TRIAL_PHASE=phase), timeout=160)

    observations = first_launch(server, profile, folder, photo, DISC / 'sample.png', spec['files']['sample.png'],
                                url, describe, observe)
    first, again = observations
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
        result['mirrorObservations'] = mirror_observations(
            server, profile, folder, photo, first, DISC, spec['files'], describe, observe)
    return result


@contextmanager
def bridge(*, fresh=False, own_peer=False, mirror=False, prepare_listener=None, listen_port=0):
    handshake = """
    $port.ReadTimeout=420000
    if ($port.ReadLine().TrimEnd([char]13) -cne 'IFW-IMMICH HOST-READY') {
        throw 'Missing isolated Immich host acknowledgement'
    }
    $port.ReadTimeout=30000
    """ if fresh else ''
    timeout = """
        $frame = $line | ConvertFrom-Json
        $port.ReadTimeout = if ($null -ne $frame.PSObject.Properties['check']) {90000} else {30000}
    """ if fresh else ''
    if fresh and mirror:
        # The publish request waits for the other desktop. The final acknowledgement
        # also covers GNOME's cold restart, while normal API responses stay bounded.
        timeout += """
        if ($frame.publishRemote) { $port.ReadTimeout=110000 }
        if ($frame.check -eq 'mirror-restart') { $port.ReadTimeout=180000 }
        """
    script = (PORT.replace('@SERIAL_PORT@', 'COM3' if fresh else 'COM2')
              .replace('@HOST_HANDSHAKE@', handshake).replace('@REPLY_TIMEOUT@', timeout))
    relay = nullcontext(None) if own_peer else ThreadingHTTPServer(('127.0.0.1', listen_port), Relay)
    with relay as server, subprocess.Popen([*WIN['PS'], script], text=True,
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
            server.publish_path = '/test/publish/' + secrets.token_hex(16) if mirror else None
            if prepare_listener:
                prepare_listener(server)
            thread = threading.Thread(target=server.serve_forever)
            thread.start()
        try:
            yield server
        finally:
            if server is not None:
                server.shutdown()
                thread.join()
            pipe.stdin.close()


def legacy_main():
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
    with bridge(own_peer=own_peer, mirror=spec.get('mirror')) as server, tempfile.TemporaryDirectory() as work:
        try:
            connection.settings([1, None, None, None])
            report.update(trial(Path(work), server, spec))
        finally:
            connection.settings(old)
            assert [v or None for v in connection.settings()] == [v or None for v in old]
    report.update(revision=spec['revision'], packageSha256=spec['packageSha256'], directRouteRestored=True)
    if spec.get('contrast'):
        # The standard Server account may lack the local shutdown privilege.
        # Leave time for the terminal serial receipt before an allowed OS-initiated shutdown.
        stopped = subprocess.run(['shutdown.exe','/s','/t','12','/d','p:0:0'], capture_output=True, timeout=8)
        report['contrast']['guestShutdownScheduled'] = stopped.returncode == 0
    print(json.dumps(report))


def fresh_main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('editor', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if (sys.platform != 'win32' or platform.machine().upper() != 'AMD64' or ctypes.windll.shell32.IsUserAnAdmin()
            or os.environ.get('USERNAME', '').lower() != 'ifw-ui'):
        parser.error('Use the fresh x64 test desktop as its standard ifw-ui user.')
    editor = args.editor.resolve(strict=True)
    worker = editor.with_name(WIN['WORKER'])
    disk = Path(DISC.anchor)
    spec = json.loads((disk / 'manifest.json').read_bytes())
    revision = editor.with_name('REVISION.txt').read_text(encoding='ascii').strip()
    digests = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (editor, worker)}
    assert spec['mode'] in ('real-immich', 'real-immich-https', 'paired-desktops') and spec['sourceRevision'] == revision
    assert digests == spec['packageExecutables']
    sample = disk / 'sample.png'
    sample_digest = spec['files'][sample.name]
    assert hashlib.sha256(sample.read_bytes()).hexdigest() == sample_digest
    tls = (runpy.run_path(str(DISC/'https_first.py'))['HttpsTrial'](disk, spec)
           if spec['mode'] == 'real-immich-https' else None)
    paired = spec['mode'] == 'paired-desktops'
    if paired:
        for name in ('local-mirror.png', 'nested-local.png'):
            assert hashlib.sha256((disk / name).read_bytes()).hexdigest() == spec['files'][name]
    with bridge(fresh=True, mirror=paired, prepare_listener=tls.listener if tls else None) as server, tempfile.TemporaryDirectory(prefix='ifw-immich-ui-') as name:
        work = Path(name).resolve()
        profile, folder = work / 'profile', work / 'Windows Camera'
        folder.mkdir()
        if tls:
            local = work/'Local App Data'
            local.mkdir()
            profile = local/'immich-folder-watch-prototype'
        else:
            profile.mkdir()
            assert not list(profile.iterdir())
        photo = folder / 'windows-camera.png'
        origin = 'https://localhost' if tls else 'http://127.0.0.1'
        url = f'{origin}:{server.server_port}/api'
        helpers = runpy.run_path(str(PROTOTYPE / 'windows_editor.py'))
        # A first launch refuses to claim a nonempty directory. Keep the harness's
        # stderr redirection beside the profile until the desktop has initialized it.
        controls = (DISC / 'launch_controls.ps1').read_text(encoding='ascii')
        if paired:
            controls += (DISC / 'real_immich_pair.ps1').read_text(encoding='utf-8')
        if tls:
            host = helpers['EDITOR_INPUT'] + """
$proc=Start-Process -PassThru -FilePath $env:IFW_EDITOR_EXE -RedirectStandardError $env:IFW_FIRST_STDERR
$identity=Get-Process -Id $proc.Id
$heldProcess=$identity.Handle
"""
            controls += (DISC/'https_first.ps1').read_text('utf-8')
        else:
            host = helpers['EDITOR_HOST']
            original_log = "Join-Path $env:IFW_EDITOR_PROFILE 'desktop-test-stderr.txt'"
            assert host.count(original_log) == 1
            host = host.replace(original_log, "$env:IFW_FIRST_STDERR")
        body = (DISC / 'first_immich_controls.ps1').read_text(encoding='utf-8')
        script = work / 'observe.ps1'
        script.write_text("$ErrorActionPreference='Stop'\n[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)\n"
                          + host + controls + body, encoding='utf-8-sig')
        env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
        env.update(NO_PROXY='localhost,127.0.0.1', IFW_EDITOR_PROFILE=str(profile), IFW_EDITOR_EXE=str(editor),
                   IFW_TRIAL_URL=url, IFW_TRIAL_KEY=MARKER, IFW_TRIAL_PHOTO=str(photo), IFW_TRIAL_SAMPLE=str(sample))
        if tls:
            env.update(LOCALAPPDATA=str(local))

        def describe():
            return json.loads(subprocess.check_output([worker, '--profile', profile, 'describe'], env=env, timeout=30))

        def observe(phase):
            command = ['powershell.exe','-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',script]
            phase_env = dict(env, IFW_TRIAL_PHASE=phase, IFW_FIRST_STDERR=str(work / (phase + '.err')))
            if tls and phase == 'upload':
                return tls.observe_upload(command, phase_env, server, profile, describe)
            run = subprocess.run(command, env=phase_env, capture_output=True, encoding='utf-8', errors='replace', timeout=230 if phase == 'mirror' else 150)
            if run.returncode:
                progress = ''
                if phase == 'mirror':
                    inbound = (folder / 'remote-camera.png').is_file()
                    outbound = (folder / 'local-mirror.png').is_file()
                    progress = f' (incoming present={inbound}, outgoing staged={outbound})'
                raise RuntimeError(f'{phase} editor observation failed{progress}: {run.stderr[-2600:]}'.replace(MARKER,'[masked]'))
            return json.loads(run.stdout)

        with tls.user_trust(work, env) if tls else nullcontext():
            observations = first_launch(server, profile, folder, photo, sample, sample_digest, url, describe, observe)
            if paired:
                # Let UI Automation read Last scan before the local change
                # triggers a follow-up inventory and replaces the counts.
                transfer = threading.Event()

                def pace_inventory(method, path, raw, reply):
                    if method == 'GET' and path == '/api/albums' and transfer.is_set():
                        transfer.clear()
                        time.sleep(2)
                    if 200 <= reply['status'] < 300 and (
                        (method == 'GET' and path.endswith('/original'))
                        or (method == 'POST' and path == '/api/assets')
                    ):
                        transfer.set()

                server.after_forward = pace_inventory
                env.update(IFW_TRIAL_PUBLISH=url.removesuffix('/api') + server.publish_path,
                           IFW_TRIAL_LOCAL=str(disk/'local-mirror.png'), IFW_TRIAL_NESTED=str(disk/'nested-local.png'))
                mirror = mirror_observations(server, profile, folder, photo, observations[0],
                                             disk, spec['files'], describe, observe)
    result = dict(sourceRevision=revision, packageSha256=spec['packageSha256'], sha256=digests,
                  standardUser=True, architecture=platform.machine(), observations=observations)
    if paired:
        result['mirrorObservations'] = mirror
    if tls:
        result['tls'] = tls.finish()
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    if len(sys.argv) == 1:
        legacy_main()
    else:
        fresh_main()

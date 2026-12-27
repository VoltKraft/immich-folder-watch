"""Observe a pending manual scan and a stable retry in one paused Windows editor."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from hashlib import sha256
from http.server import ThreadingHTTPServer
import json
from pathlib import Path, PureWindowsPath
import re
import runpy
import sqlite3
import subprocess
import threading

HERE = Path(__file__).resolve().parent
QA = HERE.parents[1]
WARNING = 'Synchronization needs attention. Open Overview for details.'
COMPLETE = 'Your requested scan has finished.'
EN = 'scan ended with pending or failed files'
DE = 'Der Scan endete mit ausstehenden oder fehlgeschlagenen Dateiübertragungen.'
PENDING = '0 uploaded  ·  0 downloaded  ·  0 unchanged  ·  1 pending  ·  0 failed'
GERMAN = '0 hochgeladen  ·  0 heruntergeladen  ·  0 unverändert  ·  1 ausstehend  ·  0 fehlgeschlagen'
UPLOADED = '1 uploaded  ·  0 downloaded  ·  0 unchanged  ·  0 pending  ·  0 failed'
EMPTY = '0 uploaded  ·  0 downloaded  ·  0 unchanged  ·  0 pending  ·  0 failed'
NAME = 'still-writing.jpg'


def verify(report, login):
    """Check original UI text and observed Shell displays independently of the worker."""
    phases = report['phases']
    initial = phases['prepare']
    assert initial['watcherPid'] > 0 and initial['summary'] == EMPTY
    assert initial['editorPid'] > 0 and initial['window'] and initial['session'] == login['session'] > 0
    assert PureWindowsPath(initial['editor']) == PureWindowsPath(login['startupTarget'])
    for name in ('prepare', 'pending', 'languages', 'retry'):
        stage = phases[name]
        for field in ('editorPid', 'window', 'session', 'editor'):
            assert stage[field] == initial[field]
        assert stage['workerCount'] == 0
    english = dict(errorHeading='Sync error', reason=EN, heading='Last scan', summary=PENDING)
    german = dict(errorHeading='Synchronisationsfehler', reason=DE, heading='Letzter Durchlauf', summary=GERMAN)
    assert phases['pending']['overview'] == english
    assert phases['languages']['german'] == german and phases['languages']['englishAgain'] == english
    for change in ('toGerman', 'toEnglish'):
        assert phases['languages'][change] == ['Collapsed', 'Expanded', 'Collapsed', 'Expanded']
    assert phases['languages']['reloadedWhilePaused'] is True
    assert phases['retry']['summary'] == UPLOADED and report['quitExit'] == 0
    for name, body in [('pending', WARNING), ('retry', COMPLETE)]:
        popup = phases[name]['popup']
        assert popup['message'] == body and popup['pid'] > 0 and popup['hwnd']
        assert popup['surface'] in ('visible Shell accessibility element', 'visible Shell balloon')
        # Older receipts predate the per-sweep Shell process inventory.
        if popup.keys() & {'initialOwners', 'observedOwners', 'sweeps'}:
            assert popup['sweeps'] > 0 and popup['pid'] in popup['observedOwners']
            assert all(pid > 0 for pid in popup['initialOwners'] + popup['observedOwners'])
    # Only NIN_BALLOONSHOW measures displays. Explorer can queue or suppress submissions.
    assert report['shown'] == dict(prepare=0, pending=1, languages=1, retry=2, quit=2)
    assert report['switches'] == {'master': 'On', 'dnd': 'Off'}
    assert report['restored'] == report['before'] and set(report['before']) == {'master', 'dnd'}
    assert report['unchangedHistory'] is True and report['configFileId'] > 0
    assert re.fullmatch('[0-9a-f]{64}', report['unchangedConfigSha256'])
    assert report['uploadsBeforeRetry'] == 0 and report['uploadHashes'] == [report['originalSha256']]
    assert re.fullmatch('[0-9a-f]{64}', report['originalSha256'])
    assert report['row'] == [NAME, report['originalSha256'], report['size'], 0, 0]
    assert report['size'] > report['initialBytes'] > 0 and report['fileId'] > 0 and report['clock']


@contextmanager
def still_writing(photo, seed):
    stopped = threading.Event()

    def append():
        with photo.open('ab', buffering=0) as stream:
            while not stopped.wait(.05):
                stream.write(b'.')

    with photo.open('xb') as stream:
        stream.write(seed)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future = pool.submit(append)
        try:
            yield
        finally:
            stopped.set()
            future.result()


def observe(exe, run, env, proxy_type, history):
    # The caller has checked the disposable console user, package and private root.
    flow = runpy.run_path(str(QA/'worker_flow.py'))
    media, profile = run/'media', run/'paused'
    media.mkdir()
    photo = media/NAME
    worker = exe.with_name('immich-folder-watch-worker.exe')
    script = run/'pending.ps1'
    script.write_text('\n'.join([runpy.run_path(str(QA/'windows_editor.py'))['EDITOR_INPUT'],
                                 runpy.run_path(str(QA/'windows_tray.py'))['TRAY_NATIVE'],
                                 *((HERE/name).read_text('utf-8') for name in (
                                     'launch_controls.ps1', 'settings_controls.ps1',
                                     'notification_surface.ps1', 'pending_scan.ps1'))]), encoding='utf-8-sig')
    settings = run/'switches.ps1'
    settings.write_text("$ErrorActionPreference='Stop'\n" + (HERE/'notification_settings.ps1').read_text('ascii'),
                        encoding='utf-8-sig')

    def powershell(file, **extra):
        data = subprocess.check_output(['powershell.exe', '-NoProfile', '-NonInteractive', '-ExecutionPolicy',
                                        'Bypass', '-File', file], env=dict(env, **extra), cwd=run, timeout=85)
        return json.loads(data.decode('utf-8-sig'))

    class UploadPeer(flow['Peer']):
        def accept_original(self, original):
            self.server.upload_receipt = {'id': sha256(original).hexdigest()}
            return super().accept_original(original)

    def call(action, draft=None):
        output = subprocess.run([worker, '--profile', profile, action], check=True, capture_output=True,
                                input=json.dumps(draft) if draft else '', encoding='utf-8', timeout=20, env=trial)
        return json.loads(output.stdout)

    with ThreadingHTTPServer(('127.0.0.1', 0), UploadPeer) as peer, \
            ThreadingHTTPServer(('127.0.0.1', 0), proxy_type) as proxy:
        peer.uploads, peer.rejected_key_requests = [], 0
        proxy.log = run/'paused-requests.txt'
        trial = dict(env, HTTPS_PROXY=f'http://127.0.0.1:{proxy.server_port}', NO_PROXY='127.0.0.1',
                     IFW_OBSERVE_NOTIFICATION='1')
        for server in (peer, proxy):
            threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            draft = call('describe')
            draft['localization']['language'] = 'en'
            draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=flow['KEY'],
                         allowInsecureHttp=True, fileReadyTimeoutSeconds=3, maxBatchSize=1,
                         sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])])
            assert call('save', draft)['fileReadyTimeoutSeconds'] == 3
            switches = powershell(settings, IFW_NOTICE_RESTORE='')
            try:
                result = editor(exe, profile, photo, run, trial, history, peer, flow, powershell, script)
            finally:
                restored = powershell(settings, IFW_NOTICE_RESTORE=json.dumps(switches['before']))
                assert restored['after'] == switches['before']
        finally:
            peer.shutdown()
            proxy.shutdown()
    result.update(before=switches['before'], switches=switches['after'], restored=restored['after'])
    return result


def notification_counts(log):
    lines = log.read_text('utf-8', errors='replace').splitlines()
    counts = {state: lines.count('Explorer notification: ' + state)
              for state in ('shown', 'hidden', 'timed out')}
    counts['rejected'] = lines.count('Explorer did not accept a desktop notification.')
    return counts


def editor(exe, profile, photo, run, trial, history, peer, flow, powershell, script):
    config, database = profile/'active/config.yaml', profile/'active/sync-state.db'
    identity, saved = config.stat().st_ino, config.read_bytes()
    log = run/'stderr'
    phases, shown = {}, {}

    def callbacks(name):
        counts = notification_counts(log)
        assert not counts['rejected']
        shown[name] = counts['shown']

    def phase(name):
        assert app.poll() is None
        try:
            obs = powershell(script, IFW_EDITOR_PID=str(app.pid), IFW_SCAN_PHASE=name,
                             IFW_NOTICE_GUI=str(exe), IFW_NOTICE_TEST_KEY=flow['KEY'],
                             IFW_NOTICE_MEDIA=str(photo), IFW_NOTICE_AREA=str(run))
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError(f'{name} observation failed. Explorer callbacks {notification_counts(log)}') from exc
        assert obs['editorPid'] == app.pid
        if name in ('pending', 'retry'):
            assert obs['popup']['pid'] in obs['popup']['observedOwners']
        phases[name] = obs
        callbacks(name)
        assert config.stat().st_ino == identity and config.read_bytes() == saved

    with log.open('xb') as stderr:
        app = subprocess.Popen([exe, '--profile', profile], cwd=run, env=trial,
                               stdout=subprocess.DEVNULL, stderr=stderr)
        try:
            phase('prepare')
            baseline = history(database)
            assert not baseline['sync_entries'] and not peer.uploads
            with still_writing(photo, flow['PHOTO']):
                phase('pending')
            original, file_id = photo.read_bytes(), photo.stat().st_ino
            assert not peer.uploads and history(database) == baseline
            phase('languages')
            uploads_before = len(peer.uploads)
            assert uploads_before == 0 and history(database) == baseline
            phase('retry')
            code = app.wait(timeout=15)
        finally:
            if app.poll() is None:
                app.kill()
                app.wait(timeout=10)
    callbacks('quit')
    assert photo.read_bytes() == original and photo.stat().st_ino == file_id
    assert config.stat().st_ino == identity and config.read_bytes() == saved
    assert peer.uploads == [original]
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as db:
        row, = db.execute('SELECT relative_path,asset_id,file_size,direction,status,account_scope FROM sync_entries')
        clock, = db.execute('SELECT last_successful_sync_utc,account_scope FROM sync_account_status')
        assert row[-1] == clock[-1]
    result = dict(phases=phases, shown=shown, quitExit=code, unchangedHistory=True, configFileId=identity,
                  unchangedConfigSha256=sha256(saved).hexdigest(), uploadsBeforeRetry=uploads_before,
                  originalSha256=sha256(original).hexdigest(), initialBytes=len(flow['PHOTO']), size=len(original),
                  uploadHashes=[sha256(body).hexdigest() for body in peer.uploads], fileId=file_id,
                  row=list(row[:-1]), clock=clock[0])
    assert flow['KEY'] not in json.dumps(result)
    return result

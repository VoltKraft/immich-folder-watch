"""Private IFW-DESKTOP-QA only. Keep the upload reply pending until Windows ends this login."""
import ctypes
from email import policy
from email.parser import BytesParser
from hashlib import sha256
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import select
import shutil
import socket
import stat
import subprocess
import sys
import threading
import time
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from session_end import GUI, WORKER, MODE, check_package, encode, require
from editor_disconnect import FIRST, LATE, FILES, IDS
from connection_stop import Peer, KEY, database
from product_ime import READS, PROBES, is_probe, verify_peer

WORK = Path('C:/ifw-ui')
AREA = WORK/'session-end'
PROFILE, MEDIA = AREA/'profile', AREA/'media'
EDITOR = WORK/'app'/GUI
CONFIG = PROFILE/'active/config.yaml'
LEDGER = AREA/'accepted.png'
HELD = AREA/'held.json'
SENT = AREA/'sign-out.json'
OUT = WORK/'result-1.json'


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def persist(path, data):
    with path.open('xb') as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def file_record(name):
    """NTFS ChangeTime also detects an edit which restores the previous LastWriteTime."""
    import msvcrt
    path = MEDIA/name
    with path.open('rb') as stream:
        info = (ctypes.c_int64 * 5)()
        handle = ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno()))
        if not ctypes.windll.kernel32.GetFileInformationByHandleEx(handle, 0, info, ctypes.sizeof(info)):
            raise ctypes.WinError()
        data = stream.read()
        current = path.stat()
        require(current.st_nlink == 1 and data == FILES[name] and info[4] & stat.FILE_ATTRIBUTE_READONLY,
                'Expected one unchanged read-only photo.')
        return dict(fileId=current.st_ino, created=info[0], written=info[2], changed=info[3],
                    readOnly=True, links=current.st_nlink, size=len(data), sha256=sha256(data).hexdigest())


def add(name):
    path = MEDIA/name
    persist(path, FILES[name])
    path.chmod(stat.S_IREAD)
    return file_record(name)


def db():
    rows, clocks = database(PROFILE)
    return dict(rows=[list(row) for row in sorted(rows)], clocks=clocks)


def parse_upload(content_type, body):
    message = BytesParser(policy=policy.default).parsebytes(
        b'Content-Type: '+content_type.encode()+b'\r\n\r\n'+body)
    assets = [part for part in message.iter_parts() if part.get_param('name', header='content-disposition') == 'assetData']
    require(len(assets) == 1, 'Expected one original.')
    name = assets[0].get_filename()
    data = assets[0].get_payload(decode=True)
    require(name in IDS and data == FILES[name], 'Unexpected original bytes or filename.')
    return name, data


class Receiver(Peer):
    def dispatch(self):
        peer = self.server
        try:
            require(self.headers.get_all('x-api-key') == [KEY] and 'Transfer-Encoding' not in self.headers,
                    'Unexpected credentials or framing.')
            length, = self.headers.get_all('Content-Length', ['0'])
            length = int(length)
            require(0 <= length < 65536, 'Unexpected request size.')
            body = self.rfile.read(length)
            require(len(body) == length, 'Incomplete request.')
            route = f'{self.command} {self.path}'
            types = self.headers.get_all('Content-Type', [])
            if route in READS and not body:
                return self.reply(200, json.loads(READS[route]))
            if is_probe(route, body, types):
                with peer.lock:
                    peer.probes.append(route)
                    if route == tuple(PROBES)[-1]:
                        peer.checked.set()
                if route == 'POST /api/search/metadata':
                    return self.reply(200, {'assets': {'items': []}})
                return self.reply(400, {})
            require(route == 'POST /api/assets' and len(types) == 1, 'Unexpected request.')
            name, data = parse_upload(types[0], body)
            with peer.lock:
                event = dict(name=name, id=IDS[name], sha256=sha256(data).hexdigest())
                if peer.initial:
                    require(name == FIRST and not peer.posts, 'Expected the first upload only.')
                    persist(LEDGER, data)
                    peer.posts.append(dict(event, result='accepted'))
                    peer.upload = self.connection
                    peer.accepted.set()
                else:
                    if name == FIRST:
                        require(LEDGER.read_bytes() == data and len(peer.posts) == 1, 'Unexpected retry.')
                        outcome = 'duplicate'
                    else:
                        require(len(peer.posts) == 2, 'Unexpected late upload.')
                        persist(AREA/'new.png', data)
                        outcome = 'created'
                    peer.posts.append(dict(event, result=outcome))
            if peer.initial:
                # The guest session will end. Never deliver a success or error reply on this connection.
                peer.finished.wait(180)
                return
            self.reply(200 if outcome == 'duplicate' else 201, dict(id=IDS[name], status=outcome))
        except Exception:
            peer.failed.set()
            raise

    do_GET = do_POST = do_DELETE = do_PUT = do_PATCH = dispatch

    def log_error(self, *_):
        pass


def start(port, posts):
    peer = ThreadingHTTPServer(('127.0.0.1', port), Receiver)
    peer.initial, peer.posts = not posts, list(posts)
    peer.probes, peer.checked = [], threading.Event()
    peer.lock = threading.Lock()
    peer.accepted, peer.failed, peer.finished = (threading.Event() for _ in range(3))
    threading.Thread(target=peer.serve_forever, daemon=True).start()
    return peer


def access_report(peer):
    require(peer.checked.wait(30), 'Missing saved permission checks.')
    with peer.lock:
        report = dict(permissionProbes=peer.probes.copy(), unexpectedRequests=int(peer.failed.is_set()))
    verify_peer(report)
    return report


def pending(peer, app):
    # Only the exception type and frame numbers may leave the guest.
    # Keep each refusal on a distinct line for the host's failure record.
    require(app.poll() is None, 'The editor exited before sign-out.')
    require(not peer.failed.is_set(), 'The peer rejected an upload.')
    require(len(peer.posts) == 1, 'Expected exactly one accepted original.')
    readable, _, exceptional = select.select([peer.upload], [], [peer.upload], 0)
    require(not exceptional, 'Exceptional socket state before sign-out.')
    if readable:
        # A reset raises here. Never consume or report any request bytes.
        extra = peer.upload.recv(1, socket.MSG_PEEK)
        require(extra, 'The client closed the upload connection.')
        raise ValueError('Additional bytes after the upload body.')


def live_upload(app, peer, observer, fingerprint):
    """Keep the original watch handle across the launch of the guest logoff command."""
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    kernel.OpenProcess.restype = ctypes.c_void_p
    handle = ctypes.c_void_p(kernel.OpenProcess(0x101000, False, observer['worker']))
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        times = [ctypes.c_uint64() for _ in range(4)]
        require(kernel.GetProcessTimes(handle, *(ctypes.byref(t) for t in times))
                and times[0].value == observer['workerStarted'], 'Different watcher lifetime.')
        pending(peer, app)
        print('HELD '+fingerprint, flush=True)
        # The console launches shutdown.exe /l before sending its PID.
        pid = int(sys.stdin.readline())
        pending(peer, app)
        require(pid > 0 and kernel.WaitForSingleObject(handle, 0) == 258, 'The original watcher already exited.')
        persist(SENT, encode(dict(commandPid=pid, heldSha256=fingerprint, openAfterRequest=True,
                                  editor=app.pid, worker=observer['worker'], workerStarted=times[0].value)))
        print('WITNESSED', flush=True)
    finally:
        kernel.CloseHandle(handle)


def environment():
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(NO_PROXY='127.0.0.1', LOCALAPPDATA=str(AREA/'local'))
    return env


def worker(verb, draft=None):
    cmd = [EDITOR.with_name(WORKER), '--profile', PROFILE, verb]
    result = subprocess.run(cmd, env=environment(), cwd=AREA, timeout=40, capture_output=True, check=True,
                            input=encode(draft) if draft is not None else b'', creationflags=subprocess.CREATE_NO_WINDOW)
    return json.loads(result.stdout)


def editor():
    return subprocess.Popen([EDITOR, '--profile', PROFILE], cwd=AREA, env=environment(),
                            stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                            creationflags=subprocess.CREATE_NO_WINDOW)


def ui(app, action, hwnd):
    result = subprocess.run(['powershell.exe','-NoProfile','-NonInteractive','-File',HERE/'no_tray.ps1',
                             str(app.pid), str(hwnd), action], cwd=AREA, timeout=40, capture_output=True,
                            check=True, creationflags=subprocess.CREATE_NO_WINDOW)
    return result.stdout.decode('utf-8-sig').strip()


def pair(app, run_ps):
    env = dict(os.environ, IFW_EDITOR_PID=str(app.pid), IFW_PROFILE=str(PROFILE))
    data = run_ps(r"""
    $owner=Get-Process -Id ([int]$env:IFW_EDITOR_PID)
    $null=$owner.Handle
    $end=[DateTime]::UtcNow.AddSeconds(30)
    do {
        $rows=@(Get-CimInstance Win32_Process -Filter "Name='immich-folder-watch.exe' OR Name='immich-folder-watch-worker.exe'")
        $owner.Refresh()
        if ($owner.HasExited) { throw 'Editor exited before the window appeared.' }
        if ($rows.Count -eq 2 -and $owner.MainWindowHandle -ne [IntPtr]::Zero) { break }
        Start-Sleep -Milliseconds 250
    } while ([DateTime]::UtcNow -lt $end)
    $app=@($rows | Where-Object ProcessId -eq ([int]$env:IFW_EDITOR_PID))
    $child=@($rows | Where-Object ParentProcessId -eq ([int]$env:IFW_EDITOR_PID))
    $session=[Diagnostics.Process]::GetCurrentProcess().SessionId
    if($rows.Count -ne 2 -or $app.Count -ne 1 -or $child.Count -ne 1 -or
       $app[0].ExecutablePath -ine 'C:\ifw-ui\app\immich-folder-watch.exe' -or
       $child[0].ExecutablePath -ine 'C:\ifw-ui\app\immich-folder-watch-worker.exe' -or
       $app[0].SessionId -ne $session -or $child[0].SessionId -ne $session -or
       -not $app[0].CommandLine.Contains($env:IFW_PROFILE) -or -not $child[0].CommandLine.Contains($env:IFW_PROFILE) -or
       $child[0].CommandLine -notmatch '\s"?watch"?(?:\s|$)'){throw 'Expected one profile watcher.'}
    $watch=Get-Process -Id $child[0].ProcessId
    @{editor=$owner.Id;worker=$watch.Id;parent=$child[0].ParentProcessId;session=$session;profileMatched=$true
      editorStarted=$owner.StartTime.ToUniversalTime().ToFileTimeUtc()
      workerStarted=$watch.StartTime.ToUniversalTime().ToFileTimeUtc()
      hwnd=$owner.MainWindowHandle.ToInt64()} | ConvertTo-Json -Compress
    """, env=env, timeout=40)
    require(data['hwnd'] and app.poll() is None, 'Expected a visible editor.')
    data['visibleQuit'] = ui(app, 'Inspect', data['hwnd'])
    return data


def begin(login, run_ps, revision):
    AREA.mkdir()
    MEDIA.mkdir()
    (AREA/'local').mkdir()
    peer = start(0, [])
    draft = worker('describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY, allowInsecureHttp=True,
                 localization=dict(draft['localization'], language='en'), maxBatchSize=1, batchIntervalSeconds=1,
                 sources=[dict(path=str(MEDIA), albumName='', mode='uploadAll', extensions=['.png'])])
    worker('save', draft)
    app = editor()
    # Inspect the idle editor and its watcher before starting the upload.
    # Neither CIM nor UI Automation should delay the live socket observation.
    observer = pair(app, run_ps)
    access = access_report(peer)
    require(not peer.posts and not peer.failed.is_set(), 'Unexpected traffic before file creation.')
    first = add(FIRST)
    require(peer.accepted.wait(65), 'No full upload received.')
    pending(peer, app)
    held = dict(revision=revision, login=login, app=observer, port=peer.server_port, access=access,
                file=first, posts=peer.posts.copy(), db=db(), config=digest(CONFIG))
    require(held['db'] == dict(rows=[], clocks=[]) and file_record(FIRST) == first
            and LEDGER.read_bytes() == FILES[FIRST], 'Unexpected committed upload.')
    persist(HELD, encode(held))
    live_upload(app, peer, observer, digest(HELD))
    time.sleep(120)
    raise RuntimeError('The session did not end.')


def wait_rows(count, app, peer):
    deadline = time.monotonic()+70
    while time.monotonic() < deadline and app.poll() is None and not peer.failed.is_set():
        observation = db()
        if len(observation['rows']) == count and observation['clocks']:
            return observation
        time.sleep(.15)
    raise RuntimeError('The expected upload mapping did not arrive.')


def resume(login, run_ps, revision):
    held = json.loads(HELD.read_bytes())
    sent = json.loads(SENT.read_bytes())
    require(held['revision'] == revision and sent['heldSha256'] == digest(HELD) and login['sid'] == held['login']['sid']
            and login['logonId'] != held['login']['logonId'], 'Expected the second login of the original user.')
    report = dict(held=held, heldSha256=digest(HELD), signOut=sent, firstLogin=held['login'], secondLogin=login,
                  beforeRestart=file_record(FIRST), beforeDb=db(), configBefore=digest(CONFIG))
    require(LEDGER.read_bytes() == FILES[FIRST] and report['beforeRestart'] == held['file']
            and report['configBefore'] == held['config'] and report['beforeDb'] == held['db'],
            'The original or its pending state changed during sign-out.')
    peer = start(held['port'], held['posts'])
    try:
        report['restoredPort'] = peer.server_port
        app = editor()
        report['recovered'] = wait_rows(1, app, peer)
        report['restarted'] = pair(app, run_ps)
        report['access'] = access_report(peer)
        report['late'] = add(LATE)
        wait_rows(2, app, peer)
        require(ui(app, 'Invoke', report['restarted']['hwnd']) == 'Quit', 'Expected ordinary Quit.')
        report.update(quitExit=app.wait(timeout=30), afterQuit=file_record(FIRST), afterQuitDb=db(),
                      processesAfterQuit=run_ps("""ConvertTo-Json -Compress -InputObject @(
                      Get-Process -Name immich-folder-watch,immich-folder-watch-worker -ErrorAction SilentlyContinue |
                      Select-Object -ExpandProperty Id)"""))
        report['posts'] = peer.posts.copy()
        scan = worker('scan')
        report.update(scan={k:scan[k] for k in ('uploaded','downloaded','unchanged','pending','failed')},
                      afterScan=file_record(FIRST), lateAfterScan=file_record(LATE), configAfter=digest(CONFIG),
                      afterScanDb=db(), scanPosts=peer.posts[len(report['posts']):])
        require(not peer.failed.is_set() and (AREA/'new.png').read_bytes() == FILES[LATE], 'Invalid peer traffic.')
    finally:
        peer.shutdown()
        peer.server_close()
    for name in (FIRST, LATE):
        (MEDIA/name).chmod(stat.S_IWRITE)
    shutil.rmtree(AREA)
    report['profilesRemoved'] = not AREA.exists()
    return report


def main():
    require(sys.platform == 'win32' and sys.flags.isolated and __debug__ and not OUT.exists()
            and Path(sys.executable) == Path('C:/ifw-runtime/python.exe'), 'Private embedded console only.')
    guest = runpy.run_path(str(HERE/'windows_guest.py'))
    guest['preflight']()
    job = json.loads((HERE/'manifest.json').read_bytes())
    hashes = {name:digest(EDITOR.parent/name) for name in (GUI, WORKER)}
    revision = job['sourceRevision']
    check_package(revision, job['packageSha256'], hashes)
    require(job['mode'] == MODE and job['packageExecutables'] == hashes
            and EDITOR.with_name('REVISION.txt').read_text('ascii').strip() == revision, 'Unexpected package.')
    native = runpy.run_path(str(HERE/'console_win32.py'))
    api = native['Desktop']()
    login = json.loads(sys.stdin.readline())
    login['console'] = api.context()
    require(native['ordinary_console'](login['console'], 'Default')
            and api.window(api.shell())['pid'] == login['explorer']
            and login['session'] == login['console']['session'] and login['beforeProcesses'] == [],
            'Expected the clean standard console.')
    if not AREA.exists():
        begin(login, guest['run_ps'], revision)
    else:
        report = resume(login, guest['run_ps'], revision)
        report.update(standardUser=True, architecture='AMD64', sourceRevision=revision, sha256=hashes,
                      packageSha256=job['packageSha256'])
        persist(OUT, encode(report))


if __name__ == '__main__':
    try:
        main()
    except Exception as error:
        print('FAILED '+type(error).__name__+' '+','.join(f'{Path(f.filename).name}:{f.lineno}'
              for f in traceback.extract_tb(error.__traceback__)[-5:]), flush=True)
        sys.exit(1)

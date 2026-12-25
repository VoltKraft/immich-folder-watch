"""Standard-account workers on one live NTFS import, using the existing RDP session."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import subprocess
import threading
import time

WORK = Path('C:/ifw-ui')
HERE = Path(__file__).resolve().parent
WORKER = WORK/'Portable Rust Service/immich-folder-watch-worker.exe'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def session(pid):
    value = ctypes.c_uint32()
    if not ctypes.windll.kernel32.ProcessIdToSessionId(pid, ctypes.byref(value)):
        raise ctypes.WinError()
    return value.value


def active(session_id):
    wts = ctypes.windll.wtsapi32
    data, length = ctypes.c_void_p(), ctypes.c_uint32()
    if not wts.WTSQuerySessionInformationW(None, session_id, 8, ctypes.byref(data), ctypes.byref(length)):
        raise ctypes.WinError()
    try:
        if length.value != 4 or ctypes.c_uint32.from_address(data.value).value != 0:
            raise RuntimeError('A service test session is no longer active.')
    finally:
        wts.WTSFreeMemory(data)


def probe_lock(path):
    """Probe byte zero non-blockingly. Never hold a test lock across a product launch."""
    import msvcrt
    kernel = ctypes.WinDLL('kernel32', use_last_error=True)
    with path.open('rb') as stream:
        info = os.fstat(stream.fileno())
        assert info.st_size == 0 and info.st_nlink == 1 and info.st_ino
        handle = ctypes.c_void_p(msvcrt.get_osfhandle(stream.fileno()))
        if kernel.LockFile(handle, 0, 0, 1, 0):
            if not kernel.UnlockFile(handle, 0, 0, 1, 0):
                raise ctypes.WinError(ctypes.get_last_error())
            code = 0
        else:
            code = ctypes.get_last_error()
            if code != 33:  # ERROR_LOCK_VIOLATION, not a sharing or access error
                raise ctypes.WinError(code)
        return f'{info.st_dev:x}:{info.st_ino:x}', code


def initial_report(report):
    if (type(report.get('unchanged')) is not int or report['unchanged'] < 1
            or any(report[key] != 0 for key in ('pending', 'uploaded', 'downloaded', 'failed'))):
        raise ValueError('Missing clean inventory on the imported profile.')
    return report['unchanged']


class Participant:
    def __init__(self, remote):
        if (os.name != 'nt' or os.environ['COMPUTERNAME'].upper() != 'IFW-DESKTOP-QA'
                or os.environ['USERNAME'].lower() != 'ifw-ui' or ctypes.windll.shell32.IsUserAnAdmin()
                or HERE != Path('C:/ifw-runtime/prototype-msi')):
            raise RuntimeError('Expected the disposable standard account and protected observer.')
        response = json.loads((WORK/'service-rdp-response.json').read_bytes())
        self.nonce = response['nonce']
        assert re.fullmatch('[a-f0-9]{32}', self.nonce)
        proof = response['remote']
        self.sessions = proof['consoleSession'], proof['session']
        self.session = session(os.getpid())
        assert self.sessions[0] != self.sessions[1] and self.sessions[int(remote)] == self.session
        local = Path(os.environ['LOCALAPPDATA'])
        self.profile = local/'immich-folder-watch-imported'
        self.registry = local/'immich-folder-watch-imports'
        self.paths = (self.registry/'import-transfers.lock', self.profile/'active/writer.lock')
        self.env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
        self.env['NO_PROXY'] = '127.0.0.1'
        self.argv = [WORKER, '--profile', self.profile, 'watch']

    def bind(self):
        receipt = json.loads((HERE/'portable-package.json').read_bytes())
        assert (WORKER.parent/'REVISION.txt').read_text().strip() == receipt['revision']
        assert digest(WORKER) == receipt['entries'][WORKER.name]
        self.ids = [probe_lock(path)[0] for path in self.paths]
        assert self.ids[0] != self.ids[1]
        return dict(profile=str(self.profile), selection=digest(self.registry/'installed-profile-v1.json'),
                    revision=receipt['revision'], workerSha256=receipt['entries'][WORKER.name],
                    observerSha256=digest(Path(__file__)), locks=self.ids)

    def check(self, held):
        for sid in self.sessions:
            active(sid)
        names, status = zip(*(probe_lock(path) for path in self.paths))
        if list(names) != self.ids or status != ((33, 33) if held else (0, 0)):
            raise RuntimeError('Unexpected import or NTFS writer lock identity or state.')
        return list(status)

    def path(self, tag):
        return WORK/f'service-writer-{tag}.json'

    def send(self, tag, body):
        path = self.path(tag)
        with path.with_suffix('.partial').open('x', encoding='utf-8') as stream:
            json.dump(dict(nonce=self.nonce, body=body), stream)
        path.with_suffix('.partial').rename(path)

    def receive(self, tag, timeout=60):
        end = time.monotonic() + timeout
        path = self.path(tag)
        while not path.is_file():
            if self.path('failed').exists():
                error = json.loads(self.path('failed').read_bytes())['body']
                if re.fullmatch(r'[A-Za-z]+:[0-9]+(:[a-f0-9]{64})?', error):
                    raise RuntimeError(f'Worker handover failed at {tag} ({error}).')
                raise RuntimeError('Invalid peer failure record.')
            if time.monotonic() >= end:
                raise RuntimeError(f'Missing worker handover phase {tag}.')
            time.sleep(.1)
        message = json.loads(path.read_bytes())
        assert message['nonce'] == self.nonce
        return message['body']

    def identity(self, proc):
        assert session(proc.pid) == self.session
        return dict(pid=proc.pid, session=self.session)

    def held(self, proc, report):
        item = self.identity(proc)
        item.update(unchanged=initial_report(report), held=self.check(True))
        assert proc.poll() is None
        return item

    def refuse(self):
        before = self.check(True)
        with subprocess.Popen(self.argv, env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE) as proc:
            try:
                item = self.identity(proc)
                # Keep stdin open: an admitted watcher cannot exit successfully on EOF.
                code = proc.wait(timeout=25)
                out, err = proc.communicate(timeout=5)
            finally:
                if proc.poll() is None:
                    proc.kill()
            try:
                busy = json.loads(err) == {'error': 'operation would block'}
            except (ValueError, UnicodeError):
                busy = False
            if code != 1 or out or not busy:
                # The guest transcript must never contain a raw worker response.
                self.refusal_digest = hashlib.sha256(err).hexdigest()
                raise RuntimeError(f'Missing transfer lock refusal (exit {code}, stderr SHA-256 {self.refusal_digest}).')
        return dict(item, exit=code, busy=True, before=before, after=self.check(True))

    def peer(self):
        self.receive('first', 550)
        binding = self.bind()
        self.send('refused', self.refuse())
        self.receive('released', 210)
        self.check(False)
        with subprocess.Popen(self.argv, env=self.env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL) as proc:
            try:
                lines = queue.Queue()
                def read():
                    for line in proc.stdout:
                        lines.put(line)
                    lines.put(None)
                reader = threading.Thread(target=read, daemon=True)
                reader.start()
                deadline = time.monotonic() + 90
                while True:
                    report = json.loads(lines.get(timeout=max(0, deadline - time.monotonic())))
                    if report['unchanged'] or report['uploaded'] or report['downloaded'] or report['failed']:
                        break
                holder = self.held(proc, report)
                self.send('held', holder)
                self.receive('tested')
                assert self.held(proc, report) == holder
                proc.stdin.write(b'stop\n')
                proc.stdin.flush()
                assert proc.wait(timeout=25) == 0
                reader.join(timeout=5)
                assert not reader.is_alive()
            finally:
                if proc.poll() is None:
                    proc.kill()
        assert self.bind() == binding
        self.send('stopped', dict(binding=binding, holder=holder, exit=proc.returncode, released=self.check(False)))


class Console(Participant):
    def __init__(self, editor, destination):
        super().__init__(False)
        assert editor == WORKER.with_name('immich-folder-watch.exe') and destination == self.profile
        self.evidence = {}

    def opened(self, phase, proc, report):
        if phase == 'upload':
            self.evidence['binding'] = self.bind()
        holder = self.held(proc, report)
        if phase == 'upload':
            self.send('first', True)
            self.evidence['rdpDenied'] = self.receive('refused')
            assert self.held(proc, report) == holder
        self.evidence[phase] = holder

    def stopped(self, phase, proc):
        holder = self.evidence[phase]
        assert holder['pid'] == proc.pid and proc.returncode == 0
        holder.update(exit=proc.returncode, released=self.check(False))
        assert self.bind() == self.evidence['binding']

    def takeover(self):
        self.send('released', True)
        holder = self.receive('held', 110)
        self.evidence['consoleDenied'] = self.refuse()
        self.send('tested', True)
        stopped = self.receive('stopped')
        assert stopped['holder'] == holder and stopped['binding'] == self.evidence['binding']
        assert stopped['exit'] == 0 and stopped['released'] == self.check(False)
        self.evidence['rdp'] = dict(holder, exit=stopped['exit'], released=stopped['released'])


if __name__ == '__main__':
    participant = Participant(True)
    try:
        participant.peer()
    except Exception as error:
        code = f'{type(error).__name__}:{getattr(error, "winerror", None) or 0}'
        if hasattr(participant, 'refusal_digest'):
            code += ':' + participant.refusal_digest
        participant.send('failed', code)
        raise SystemExit(1) from None

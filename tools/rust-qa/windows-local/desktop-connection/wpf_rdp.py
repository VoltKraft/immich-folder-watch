"""One fixed console-WPF/RDP-worker exchange in a freshly provisioned QA guest."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import runpy
import shutil
import stat
import subprocess
import threading
import time

HERE = Path(__file__).resolve().parent
COMMON = runpy.run_path(str(HERE/'service_rdp_workers.py'))
WORK, digest, session, active = (COMMON[key] for key in ('WORK', 'digest', 'session', 'active'))
WORKER = WORK/'app/immich-folder-watch-worker.exe'
WPF = Path('C:/Program Files/Immich Folder Watch/bin/ImmichFolderWatch.exe')
PHOTO = b'\xff\xd8cross-session Rust upload after WPF Quit\xff\xd9'
REFUSAL = 'Quit the .NET application in all Windows sessions before using the imported profile.'


def tree(root):
    files = {}
    for item in sorted(root.rglob('*')):
        if item.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError('Reparse point in the retained installation.')
        if not item.is_dir():
            assert item.is_file()
            files[item.relative_to(root).as_posix()] = digest(item)
    assert len(files) > 1 and WPF.name in files
    return dict(count=len(files), sha256=hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest())


def created(proc):
    from ctypes.wintypes import FILETIME, HANDLE
    times = ctypes.WinDLL('kernel32', use_last_error=True).GetProcessTimes
    stamps = [FILETIME() for _ in range(4)]
    if not times(HANDLE(int(proc._handle)), *(ctypes.byref(stamp) for stamp in stamps)):
        raise ctypes.WinError(ctypes.get_last_error())
    return stamps[0].dwHighDateTime << 32 | stamps[0].dwLowDateTime


class Participant(COMMON['Participant']):
    """Share the existing nonce-bound, one-shot message and NTFS lock probes."""

    def __init__(self, remote):
        if (os.name != 'nt' or HERE != Path('C:/ifw-runtime') or ctypes.windll.shell32.IsUserAnAdmin()
                or os.environ['COMPUTERNAME'].upper() != 'IFW-DESKTOP-QA' or os.environ['USERNAME'].lower() != 'ifw-ui'):
            raise RuntimeError('Expected the provisioned standard desktop.')
        identity = WORK/'wpf-rdp-session.json'
        end = time.monotonic() + 70
        while not identity.is_file() and time.monotonic() < end:
            time.sleep(.2)
        self.remote = json.loads(identity.read_bytes())
        self.nonce = self.remote.pop('nonce')
        assert re.fullmatch('[a-f0-9]{32}', self.nonce)
        self.sessions = (ctypes.windll.kernel32.WTSGetActiveConsoleSessionId(), self.remote['session'])
        self.session = session(os.getpid())
        assert self.sessions[0] != self.sessions[1] and self.sessions[int(remote)] == self.session
        assert self.remote['protocol'] == 2 and self.remote['admin'] is False
        for sid in self.sessions:
            active(sid)
        local = Path(os.environ['LOCALAPPDATA'])
        self.source = local/'Immich Folder Watch'
        self.profile = local/'immich-folder-watch-imported'
        self.registry = local/'immich-folder-watch-imports'
        self.paths = (self.registry/'import-transfers.lock', self.profile/'active/writer.lock')
        self.original = local/'IFW-QA/portable-import-test/retained-wpf'/WPF.name
        self.env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
        self.env.update(NO_PROXY='127.0.0.1', PATH=str(HERE) + ';' + os.environ['PATH'])

    def path(self, tag):
        return WORK/f'wpf-rdp-{tag}.json'

    def binding(self):
        pins = json.loads((HERE/'service-rdp-package.json').read_bytes())
        assert pins['revision'] == (WORKER.parent/'REVISION.txt').read_text().strip()
        assert pins['sha256'] == digest(WORKER.with_name('immich-folder-watch.exe'))
        assert pins['workerSha256'] == digest(WORKER)
        assert pins['wpfRdpGuard'] == {n: digest(HERE/n) for n in ('wpf_rdp.py','service_rdp_workers.py','service_rdp.ps1')}
        return pins

    def identity(self, proc):
        return dict(super().identity(proc), created=created(proc))

    def pair(self, pid):
        assert session(pid) == self.sessions[0] and not WPF.exists()
        for sid in self.sessions:
            active(sid)

    def refuse(self):
        owner = self.receive('original', 1200)
        self.pair(owner['pid'])
        pins = self.binding()
        assert digest(self.original) == owner['sha256']
        with subprocess.Popen([WORKER, '--profile', self.profile, 'import-legacy', self.source],
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                              env=self.env) as proc:
            try:
                refused = self.identity(proc)
                out, err = proc.communicate(timeout=45)
            finally:
                if proc.poll() is None:
                    proc.kill()
            self.refusal_digest = hashlib.sha256(err).hexdigest()
            assert not out and proc.returncode == 1 and json.loads(err) == {'error': REFUSAL}
        self.pair(owner['pid'])
        self.send('refused', dict(refused, owner=owner, pins=pins, exit=proc.returncode, error=REFUSAL,
                                  source=str(self.source), destination=str(self.profile)))

    def takeover(self):
        selection = self.receive('launch', 360)
        pins = self.binding()
        assert selection == digest(self.registry/'installed-profile-v1.json') and not WPF.exists()
        self.ids = [COMMON['probe_lock'](path)[0] for path in self.paths]
        self.check(False)
        with subprocess.Popen([WORKER, '--profile', self.profile, 'watch'], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, env=self.env) as proc:
            try:
                lines = queue.Queue()

                def read():
                    for line in proc.stdout:
                        lines.put(line)
                    lines.put(None)

                reader = threading.Thread(target=read, daemon=True)
                reader.start()

                def report(upload):
                    end = time.monotonic() + 95
                    while True:
                        row = json.loads(lines.get(timeout=max(0, end-time.monotonic())))
                        assert row['failed'] == row['downloaded'] == 0
                        if row['uploaded'] or (not upload and row['unchanged']):
                            return row

                initial = report(False)
                holder = self.held(proc, initial)
                assert holder['unchanged'] == 2
                self.send('held', holder)
                self.receive('quit', 165)
                assert self.held(proc, initial) == holder
                self.send('ready', holder)
                uploaded = report(True)
                assert uploaded['uploaded'] == 1 and uploaded['pending'] == 0
                assert self.held(proc, initial) == holder
                proc.stdin.write(b'stop\n')
                proc.stdin.flush()
                assert proc.wait(timeout=30) == 0
                reader.join(timeout=5)
                assert not reader.is_alive()
            finally:
                if proc.poll() is None:
                    proc.kill()
        assert self.binding() == pins and selection == digest(self.registry/'installed-profile-v1.json')
        self.send('stopped', dict(holder=holder, selection=selection, locks=self.ids, released=self.check(False),
                                  exit=proc.returncode, uploaded=uploaded['uploaded']))


class Console(Participant):
    def __init__(self, guided, spec):
        super().__init__(False)
        self.guided = guided
        self.trial = guided['TRIAL']
        self.cutover = runpy.run_path(str(self.trial['DISC']/'cutover_profile.py'))
        pins = self.binding()
        assert spec['mode'] == 'guided-handover' and spec['wpfRdpGuard'] == pins['wpfRdpGuard']
        assert WPF == self.trial['APP'] and self.source == self.trial['SOURCE'] and self.profile == guided['DEST']
        assert digest(WPF) == self.trial['WPF_HASH']
        installed = tree(WPF.parent)
        shutil.copytree(WPF.parent, self.original.parent)
        assert tree(self.original.parent) == installed and digest(self.original) == digest(WPF)
        self.evidence = dict(remote=self.remote, console=self.session, installed=installed)
        self.photo = self.trial['MEDIA']/'rdp-rust.jpg'

    def unclaimed(self):
        assert not any(path.exists() for path in (self.profile, self.registry, self.guided['DEFAULT'], WPF))

    def live_files(self):
        # WAL carries commits. The SHM index is volatile while WPF owns the database.
        return {p.name: [p.stat().st_ino, digest(p)] for p in self.source.iterdir()
                if p.name == 'config.yaml' or (p.name.startswith('sync-state.db') and p.name != 'sync-state.db-shm')}

    def refuse(self, proc):
        self.unclaimed()
        before = self.live_files()
        owner = dict(self.identity(proc), sha256=digest(self.original))
        assert owner['sha256'] == self.trial['WPF_HASH'] and proc.poll() is None
        self.send('original', owner)
        refused = self.receive('refused', 65)
        assert proc.poll() is None and self.identity(proc) == {k:owner[k] for k in ('pid','created','session')}
        assert refused['owner'] == owner and refused['pins'] == self.binding()
        self.unclaimed()
        after = self.live_files()
        assert before == after
        self.evidence.update(refused=refused, liveBefore=before, liveAfter=after)

    def transfer(self, server, rows, seed):
        cfg = seed['files']['config.yaml'][1]
        open_donor = self.cutover['open_donor']
        self.send('launch', digest(self.guided['CLAIM']))
        holder = self.receive('held', 110)
        assert session(holder['pid']) == self.sessions[1] and not server.uploads
        before = open_donor(True, cfg)
        blocked = self.cutover['retained_wpf'](server, rows, cfg, console_session=self.session)
        after = open_donor(True, cfg)
        assert not server.uploads and session(holder['pid']) == self.sessions[1]
        self.send('quit', True)
        ready = self.receive('ready')
        assert holder == ready
        server.upload_receipt = {'id': 'rdp-rust-asset'}
        with self.photo.open('xb') as stream:
            stream.write(PHOTO)
        stopped = self.receive('stopped', 140)
        assert stopped['holder'] == holder and server.uploads == [PHOTO]
        released = open_donor(False, cfg)
        latest = self.trial['rows'](self.profile/'active', stopped=True)
        assert latest['sync_entries'][:-1] == rows['sync_entries']
        assert latest['sync_entries'][-1]['asset_id'] == 'rdp-rust-asset'
        assert self.trial['fingerprints']() == seed['files']
        retained = tree(self.original.parent)
        assert retained == self.evidence['installed']
        self.evidence.update(retained=retained, held=holder, before=before, blocked=blocked, after=after,
                             ready=ready, stopped=stopped, released=released, photo=self.guided['photo'](self.photo))
        return latest


if __name__ == '__main__':
    peer = Participant(True)
    try:
        peer.refuse()
        peer.takeover()
    except Exception as error:
        import traceback
        code = f'{type(error).__name__}:{traceback.extract_tb(error.__traceback__)[-1].lineno}'
        if hasattr(peer, 'refusal_digest'):
            code += ':' + peer.refusal_digest
        peer.send('failed', code)
        raise SystemExit(1) from None

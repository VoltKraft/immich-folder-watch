"""Interrupt a packaged worker after a successful album upload and inspect its committed clock."""
import argparse
from contextlib import ExitStack, closing, contextmanager
from email import policy
from email.parser import BytesParser
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from upload_new_stop import monitoring, wait_report
from worker_flow import KEY, Peer

ALBUM = 'Private clock recovery'
ALBUM_ID = 'account-clock-album'
FILENAME = 'after-acknowledgement.jpg'
ORIGINAL = b'\xff\xd8new private original crossing the local clock commit boundary\xff\xd9'
SEED = b'\xff\xd8first original for an existing account\xff\xd9'


def digest(data):
    return hashlib.sha256(data).hexdigest()


class ClockPeer(Peer):
    """The peer survives the worker's termination and returns one ID per original."""
    expected_photos = ((FILENAME, ORIGINAL), ('existing.jpg', SEED))

    def check_duplicate(self, saved, submitted):
        assert saved == submitted

    def request(self):
        s = self.server
        if self.headers.get('x-api-key') != s.key:
            return self.respond(401, {})
        body = self.rfile.read(int(self.headers.get('Content-Length', 0)))
        if self.command == 'POST' and self.path == '/api/assets':
            header = self.headers['Content-Type'].encode('ascii')
            parts = {p.get_param('name', header='content-disposition'): p for p in
                     BytesParser(policy=policy.default).parsebytes(b'Content-Type: '+header+b'\r\n\r\n'+body).iter_parts()}
            if 'assetData' not in parts:
                return self.respond(400, {})  # Ordinary editor permission probe.
            photo = parts['assetData']
            data = photo.get_payload(decode=True)
            asset = digest(data)
            filename = photo.get_filename()
            assert (filename, data) in self.expected_photos
            metadata = dict(originalFileName=filename, fileCreatedAt=parts['fileCreatedAt'].get_content().strip(),
                            fileModifiedAt=parts['fileModifiedAt'].get_content().strip())
            duplicate = asset in s.assets
            if duplicate:
                self.check_duplicate(s.assets[asset], (data, metadata))
            else:
                s.assets[asset] = (data, metadata)
            status, code = ('duplicate', 200) if duplicate else ('created', 201)
            s.posts.append(dict(filename=filename, id=asset, originalSha256=digest(data), status=status, httpStatus=code))
            if filename == FILENAME and not duplicate:
                s.received.set()
                if not s.release.wait(40):
                    return self.respond(503, {})
            return self.respond(code, dict(id=asset, status=status))
        if self.command == 'GET' and self.path == '/api/albums':
            return self.respond(200, [dict(id=ALBUM_ID,albumName=ALBUM)])
        if self.command == 'PUT' and self.path == f'/api/albums/{ALBUM_ID}/assets':
            ids = json.loads(body)['ids']
            if len(ids) == 1 and ids[0] in s.assets:
                s.assignments.append(ids[0])
                s.members.add(ids[0])
                return self.respond(200, [dict(id=ids[0], success=True)])
        if self.command == 'POST' and self.path == '/api/search/metadata':
            query = json.loads(body)
            if query.get('albumIds') == [ALBUM_ID] and query.get('page') == 1:
                rows = [dict(id=asset, **s.assets[asset][1]) for asset in sorted(s.members)]
                return self.respond(200, dict(assets=dict(items=rows, nextPage=None)))
            return self.respond(400, {})
        if self.command == 'GET' and self.path.startswith('/api/assets/'):
            _, _, _, asset, *suffix = self.path.split('/')
            if asset in s.assets:
                if suffix == ['original']:
                    s.reads.append(asset)
                    return self.respond(200, s.assets[asset][0])
                if not suffix:
                    return self.respond(200, dict(id=asset, isTrashed=False))
            return self.respond(404, {})
        if self.command == 'GET' and self.path == '/api/server/ping':
            return self.respond(200, {'res':'pong'})
        if self.command in ('POST','PUT','PATCH','DELETE'):
            if 'not-a-valid-id' not in self.path and (FILENAME.encode() in body or digest(ORIGINAL).encode() in body):
                s.unexpected.append([self.command,self.path])
            return self.respond(400, {})
        return self.respond(404, {})

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = request


@contextmanager
def running_peer(port, key, *, handler=ClockPeer):
    with ThreadingHTTPServer(('127.0.0.1', port), handler) as peer:
        peer.key, peer.assets, peer.members = key, {}, set()
        peer.posts, peer.reads, peer.assignments, peer.unexpected = [], [], [], []
        peer.received, peer.release = threading.Event(), threading.Event()
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            yield peer
        finally:
            peer.release.set()
            peer.shutdown()
            thread.join()


def state(db):
    with closing(sqlite3.connect(db.as_uri()+'?mode=ro', uri=True)) as cx:
        cx.row_factory = sqlite3.Row
        cx.execute('BEGIN')
        return {key:[dict(row) for row in cx.execute('SELECT rowid, * FROM '+key+' ORDER BY rowid')]
                for key in ('sync_account_status','sync_entries')}


TRIGGER_NAME = 'qa_block_new_mapping'
TRIGGER_SQL = ("CREATE TRIGGER qa_block_new_mapping BEFORE INSERT ON sync_entries "
               "WHEN 0 BEGIN SELECT RAISE(ABORT,'unreachable QA body'); END")


def set_mapping_refusal(db):
    """Mark the mapping schema incompatible on an active disposable profile."""
    with closing(sqlite3.connect(db.as_uri()+'?mode=rw', uri=True)) as cx:
        cx.execute(TRIGGER_SQL)


def clear_mapping_refusal(db):
    """Remove only this fixture's original marker after the worker has stopped."""
    with closing(sqlite3.connect(db.as_uri()+'?mode=rw', uri=True)) as cx:
        cx.execute('BEGIN IMMEDIATE')
        assert cx.execute("SELECT type, tbl_name, sql FROM main.sqlite_schema WHERE name=?",
                          (TRIGGER_NAME,)).fetchall() == [('trigger', 'sync_entries', TRIGGER_SQL)]
        cx.execute('DROP TRIGGER qa_block_new_mapping')
        cx.commit()


@contextmanager
def ntfs_reservation(db, release_reader):
    """Queue one read-only byte lock behind the old SQLite writer on the private NTFS database."""
    import _winapi
    import ctypes as c
    from ctypes import wintypes as w

    class Overlapped(c.Structure):
        _fields_ = [('internal', c.c_size_t), ('high', c.c_size_t),
                    ('offset', w.DWORD), ('offset_high', w.DWORD), ('event', w.HANDLE)]

    # SQLite winLock/winUnlock use PENDING_BYTE + 1 as RESERVED_BYTE.
    # A shared lock here excludes the next writer but allows ordinary readers.
    op = Overlapped(offset=0x40000001)
    kernel = c.WinDLL('kernel32', use_last_error=True)
    lock = kernel.LockFileEx
    lock.argtypes = [w.HANDLE, w.DWORD, w.DWORD, w.DWORD, w.DWORD, c.POINTER(Overlapped)]
    finish = kernel.GetOverlappedResultEx
    finish.argtypes = [w.HANDLE, c.POINTER(Overlapped), c.POINTER(w.DWORD), w.DWORD, w.BOOL]
    cancel = kernel.CancelIoEx
    cancel.argtypes = [w.HANDLE, c.POINTER(Overlapped)]
    # GENERIC_READ, share read/write, OPEN_EXISTING, FILE_FLAG_OVERLAPPED.
    # The handle has only one operation, so no separate event is needed.
    fd = _winapi.CreateFile(str(db), 0x80000000, 3, 0, 3, 0x40000000, 0)
    count = w.DWORD()
    try:
        # The original writer must own the byte while the read transaction
        # keeps its journal open. Immediate acquisition would invalidate the trial.
        if lock(fd, 0, 0, 1, 0, c.byref(op)):
            raise AssertionError('Expected an active SQLite writer')
        if c.get_last_error() != 997:  # ERROR_IO_PENDING
            raise c.WinError(c.get_last_error())
        try:
            release_reader()
            if not finish(fd, c.byref(op), c.byref(count), 8000, False):
                raise c.WinError(c.get_last_error())
        except BaseException:
            cancel(fd, c.byref(op))
            finish(fd, c.byref(op), c.byref(count), 0xffffffff, False)
            raise
        yield
    finally:
        _winapi.CloseHandle(fd)


@contextmanager
def mapping_barrier(db, previous_clock, account_scope):
    """Capture the next writer reservation once another process commits its account clock."""
    windows = os.name == 'nt'
    mode = 'ro' if windows else 'rw'
    with ExitStack() as reservation, closing(sqlite3.connect(
            db.as_uri()+'?mode='+mode, uri=True, timeout=0, isolation_level=None)) as cx:
        sql = 'SELECT last_successful_sync_utc FROM sync_account_status WHERE account_scope=?'
        def clock():
            return cx.execute(sql, (account_scope,)).fetchone()[0]
        if windows:
            journal = db.with_name(db.name + '-journal')
            cx.execute('BEGIN')
            assert cx.execute('PRAGMA journal_mode').fetchone() == ('delete',)
            assert not journal.exists()
        assert clock() == previous_clock
        def acquire():
            deadline = time.monotonic() + 8
            if windows:
                while not journal.exists():
                    if time.monotonic() >= deadline:
                        raise TimeoutError('No rollback journal for the clock update')
                reservation.enter_context(ntfs_reservation(db, lambda: cx.execute('ROLLBACK')))
                assert not journal.exists()
                # SQLite releases the PENDING byte just after the RESERVED byte.
                while time.monotonic() < deadline:
                    try:
                        assert clock() > previous_clock
                        return
                    except sqlite3.OperationalError as error:
                        if error.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                            raise
                raise TimeoutError('No committed account clock after the writer released its reservation')
            while time.monotonic() < deadline:
                try:
                    cx.execute('BEGIN IMMEDIATE')
                except sqlite3.OperationalError as error:
                    if error.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                        raise
                    continue
                if clock() > previous_clock:
                    return
                cx.execute('ROLLBACK')
            raise TimeoutError('No new committed account clock at the local writer boundary')
        yield acquire


def invoke(argv, env, action, draft=None):
    result = subprocess.run([*argv, action], env=env, input=json.dumps(draft) if draft else '',
                            capture_output=True, encoding='utf-8', timeout=40)
    assert result.returncode == 0, (action, result.returncode, result.stderr, result.stdout)
    return json.loads(result.stdout)


def identity(path):
    stat = path.stat()
    return [stat.st_dev, stat.st_ino, stat.st_mtime_ns, digest(path.read_bytes())]


def run_trial(worker, profile, media, peer, *, mode, cleanup, expected, existing=None,
              final_desktop=None, live=False, recovery_worker=None):
    assert expected in ('split','atomic') and (not live or expected == 'split')
    argv = [str(worker), '--profile', str(profile)]
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    def call(action, draft=None):
        return invoke(argv, env, action, draft)
    url = f'http://127.0.0.1:{peer.server_port}/api'
    db = profile/'active/sync-state.db'
    draft = call('describe')
    if existing is None:
        media.mkdir()
        (media/'existing.jpg').write_bytes(SEED)
        call('save', dict(draft, serverUrl=url, apiKey=peer.key, allowInsecureHttp=True,
                          sources=[dict(path=str(media),mode='uploadAll',extensions=['.jpg'])]))
        seed = call('scan')
        assert seed['uploaded'] == 1 and len(peer.posts) == 1
        existing = media
    else:
        assert draft['serverUrl'] == url and len(draft['sources']) == 1
        assert Path(draft['sources'][0]['path']) == existing
    before = state(db)
    seed_row, = before['sync_entries']
    seed_clock, = before['sync_account_status']
    seed_path = existing/seed_row['relative_path']
    seed_identity = identity(seed_path)
    initial_clock = seed_clock['last_successful_sync_utc']
    assert initial_clock and seed_row['account_scope'] == seed_clock['account_scope']
    media = media.parent/'Private recovery inbox'
    media.mkdir()
    original = media/FILENAME
    draft = call('describe')
    saved = call('save', dict(draft, maxAttempts=1, batchIntervalSeconds=1, fileReadyTimeoutSeconds=2,
                              sources=[*draft['sources'],dict(path=str(media),mode=mode,albumName=ALBUM,
                                                            extensions=['.jpg'],deleteAfterUpload=cleanup)]))
    assert saved['lastSuccessfulSync'] == initial_clock and state(db) == before
    asset = digest(ORIGINAL)
    old_posts = list(peer.posts)
    with monitoring(argv, env) as (proc, reports):
        baseline = wait_report(reports, lambda r:r['unchanged'] == 1 and not r['failed'] and not r['pending'], timeout=45)
        assert not any(baseline[k] for k in ('uploaded','downloaded'))
        with original.open('xb') as f:
            f.write(ORIGINAL)
            f.flush()
            os.fsync(f.fileno())
        file_id = identity(original)
        assert peer.received.wait(35) and state(db) == before
        if live:
            with mapping_barrier(db, initial_clock, seed_clock['account_scope']) as acquire:
                peer.release.set()
                acquire()
                intermediate = state(db)
                # Cleanup removes the row again after unlinking its verified original.
                assert intermediate['sync_entries'] == before['sync_entries'] and original.exists(), (
                    'Missed the interval before the mapping commit')
                assert proc.poll() is None
                proc.kill()
                exit_code = proc.wait(timeout=10)
            diagnostic = None
        else:
            set_mapping_refusal(db)
            peer.release.set()
            refused = wait_report(reports, lambda r:r['failed'] > 0, timeout=40)
            assert refused['uploaded'] == 0
            diagnostic = refused['errors']
            assert diagnostic, refused
            intermediate = state(db)
            assert proc.poll() is None
            proc.kill()
            exit_code = proc.wait(timeout=10)
        assert exit_code != 0 and state(db) == intermediate
    assert intermediate['sync_entries'] == before['sync_entries']
    interrupted_clock, = intermediate['sync_account_status']
    assert interrupted_clock['rowid'] == seed_clock['rowid'] and interrupted_clock['account_scope'] == seed_clock['account_scope']
    assert (interrupted_clock['last_successful_sync_utc'] > initial_clock if expected == 'split' else interrupted_clock == seed_clock), intermediate
    assert peer.posts == [*old_posts,dict(filename=FILENAME,id=asset,originalSha256=digest(ORIGINAL),status='created',httpStatus=201)]
    assert peer.assets[asset][0] == ORIGINAL and peer.members == {asset} and peer.assignments == [asset]
    assert identity(original) == file_id and identity(seed_path) == seed_identity
    if not live:
        clear_mapping_refusal(db)
    reads_at_cut = list(peer.reads)
    if recovery_worker is not None:
        argv[0] = str(recovery_worker)
    recovered = call('scan')
    assert not recovered['failed'] and not recovered['pending'], recovered
    after = state(db)
    assert seed_row in after['sync_entries'] and identity(seed_path) == seed_identity
    target = [r for r in after['sync_entries'] if r['relative_path'] == FILENAME]
    posts = peer.posts[len(old_posts):]
    if mode == 'sync':
        assert len(posts) == 1 and recovered['uploaded'] == 0 and peer.reads[len(reads_at_cut):] == [asset]
    else:
        assert len(posts) == 2 and recovered['uploaded'] == 1 and posts[1] == dict(posts[0], httpStatus=200, status='duplicate')
    if cleanup:
        assert not original.exists() and not target and peer.reads == [asset,asset]
        recovered_id = None
    else:
        row, = target
        current = identity(original)
        assert current[:2] == file_id[:2] and current[3] == file_id[3]
        if mode == 'sync':
            # The restarted mirror adopts matching bytes and applies the remote photo date.
            remote_dates = {peer.assets[asset][1][field] for field in ('fileCreatedAt','fileModifiedAt')}
            assert row['last_write_time_utc'].replace('+00:00','Z') in remote_dates
        else:
            assert current == file_id
        assert row['asset_id'] == asset and row['album_name'] == ALBUM
        assert row['direction'] == (1 if mode == 'sync' else 0) and row['status'] == 0
        recovered_id = current
    assert len(after['sync_entries']) == (1 if cleanup else 2)
    assert peer.assignments == [asset]*len(posts) and peer.assets[asset][0] == ORIGINAL
    last_clock, = after['sync_account_status']
    assert recovered['lastSuccessfulSync'] == last_clock['last_successful_sync_utc']
    if mode == 'sync':
        assert last_clock == interrupted_clock and row['last_synchronized_at_utc'] >= last_clock['last_successful_sync_utc']
    else:
        assert last_clock['last_successful_sync_utc'] > interrupted_clock['last_successful_sync_utc']
        if not cleanup:
            assert row['last_synchronized_at_utc'] == last_clock['last_successful_sync_utc']
    network = (list(peer.posts),list(peer.reads),list(peer.assignments))
    final = call('scan')
    assert not any(final[k] for k in ('uploaded','downloaded','pending','failed')) and final['unchanged'] == (1 if cleanup else 2), final
    ui = final_desktop() if final_desktop else None
    assert (peer.posts,peer.reads,peer.assignments) == network and peer.members == {asset} and not peer.unexpected
    assert state(db) == after and identity(seed_path) == seed_identity
    assert (not original.exists() if cleanup else identity(original) == recovered_id)
    return dict(mode=mode, cleanup=cleanup, expected=expected, workerPid=proc.pid, killedProcessExit=exit_code,
                interruption='writer reservation between commits' if live else 'mapping schema refused after server acknowledgement',
                mappingDiagnostic=diagnostic, before=before, interrupted=intermediate, recovered=after,
                existingFileIdentity=seed_identity, newFileIdentity=file_id, recoveredFileIdentity=recovered_id,
                assetId=asset, albumId=ALBUM_ID,
                posts=posts, albumAssignments=peer.assignments, originalReadsBeforeStop=reads_at_cut,
                originalReads=peer.reads, recoveryScan=recovered, quietRestart=final, desktop=ui)


def imported_trial(worker, profile, media, *, port, key, final_desktop=None, expected='split', live=False):
    with running_peer(port, key) as peer:
        return run_trial(worker, profile, media, peer, mode='uploadAll', cleanup=False, expected=expected,
                         existing=media, final_desktop=final_desktop, live=live)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--expected', choices=['split','atomic'], required=True)
    parser.add_argument('--live', action='store_true', help='reserve the actual gap between split commits')
    parser.add_argument('--recovery-worker', type=Path, help='reopen the interrupted profile with this later packaged worker')
    args = parser.parse_args()
    if args.live and args.expected != 'split':
        parser.error('the live split-commit control requires --expected split')
    binary = args.worker.resolve(strict=True)
    recovery = args.recovery_worker.resolve(strict=True) if args.recovery_worker else binary
    cases = []
    for mode,cleanup in [('uploadAll',False),('uploadNew',False),('sync',False),('uploadAll',True)]:
        with tempfile.TemporaryDirectory() as temp, running_peer(0,KEY) as peer:
            root = Path(temp)
            cases.append(run_trial(binary,root/'profile',root/'seed',peer,mode=mode,cleanup=cleanup,
                                   expected=args.expected,live=args.live,recovery_worker=recovery))
    result = json.dumps(dict(workerSha256=digest(binary.read_bytes()), recoveryWorkerSha256=digest(recovery.read_bytes()),
                             cases=cases), ensure_ascii=False, indent=2)+'\n'
    if args.output:
        with args.output.open('x', encoding='utf-8') as stream:
            stream.write(result)
    else:
        print(result,end='')


if __name__ == '__main__':
    main()

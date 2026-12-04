"""Stop a separate SQLite writer in the imported WPF test profile and verify the ordinary restart."""
from contextlib import closing
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time


MAGIC = bytes.fromhex('d9d505f920a163d7')
DB = 'sync-state.db'
JOURNAL = DB + '-journal'
WORKER = 'immich-folder-watch-worker.exe'
USER = Path(r'C:\ifw-ui')
CAPTURE_RECEIPT = 'cd25bf3c6edfc25314400ab6ea0d94cbc432df7517f6dece54ea5e54ad38c030'
CASES = {mode + '-' + change for mode in ('sensitive', 'insensitive') for change in ('insert', 'replace')}


def digest(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data, 'sha256').hexdigest()


def spill(database, notice):
    """Use the embedded Python runtime's native SQLite cache flush to persist uncommitted pages."""
    if os.name == 'nt':
        library = Path(sys.executable).parent / 'sqlite3.dll'
    else:
        from ctypes.util import find_library
        library = find_library('sqlite3')
    api = ctypes.CDLL(str(library))
    handle = ctypes.c_void_p()
    api.sqlite3_open_v2.argtypes = [ctypes.c_char_p, ctypes.POINTER(ctypes.c_void_p), ctypes.c_int, ctypes.c_char_p]
    api.sqlite3_exec.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p]
    api.sqlite3_errmsg.argtypes = [ctypes.c_void_p]
    api.sqlite3_errmsg.restype = ctypes.c_char_p
    api.sqlite3_db_cacheflush.argtypes = [ctypes.c_void_p]
    api.sqlite3_close.argtypes = [ctypes.c_void_p]

    def check(code):
        if code:
            raise RuntimeError(f'SQLite returned {code}: {api.sqlite3_errmsg(handle)!r}')

    # OPEN_READWRITE deliberately requires the known existing private test database.
    check(api.sqlite3_open_v2(str(database).encode('utf-8'), ctypes.byref(handle), 2, None))
    try:
        check(api.sqlite3_exec(handle, b"PRAGMA synchronous=FULL; BEGIN IMMEDIATE; "
                               b"UPDATE sync_entries SET album_name='Uncommitted test album' "
                               b"WHERE rowid=(SELECT min(rowid) FROM sync_entries);", None, None, None))
        check(api.sqlite3_db_cacheflush(handle))
        notice.touch(exist_ok=False)
        sys.stdin.buffer.read(1)
    finally:
        api.sqlite3_close(handle)


def database_state(directory, row_reader):
    database = directory / DB
    with closing(sqlite3.connect(database)) as conn:
        assert conn.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
        assert not conn.execute('PRAGMA foreign_key_check').fetchall()
    return row_reader(directory, stopped=True)


def interrupt(profile, old_worker, rows, row_reader, photo):
    """Create the hot journal on NTFS before the new editor relaunches. Only touch the private import."""
    database = profile / 'active' / DB
    active = database.parent
    journal = active / JOURNAL
    before_file = database.stat().st_ino
    assert before_file and photo.is_file()
    first_photo = (photo.stat().st_ino, digest(photo))
    config = active / 'config.yaml'
    yaml = digest(config)
    # Shipping can use WAL. Select SQLite's rollback format in this stopped test
    # copy and establish the reference after that committed format change.
    with closing(sqlite3.connect(database)) as conn:
        former_mode, = conn.execute('PRAGMA journal_mode').fetchone()
        assert conn.execute('PRAGMA journal_mode=DELETE').fetchone() == ('delete',)
    assert row_reader(active, stopped=True) == rows and not journal.exists()
    baseline = digest(database)
    with tempfile.TemporaryDirectory(prefix='hot-wpf-', dir=USER) as name:
        temp = Path(name)
        notice = temp / 'flushed'
        with subprocess.Popen([sys.executable, '-IB', __file__, '--spill', database, notice],
                              stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE) as writer:
            end = time.monotonic() + 30
            try:
                while not notice.is_file():
                    if writer.poll() is not None:
                        raise RuntimeError(writer.stderr.read().decode('utf-8', 'replace'))
                    if time.monotonic() >= end:
                        raise TimeoutError('No uncommitted native page flush')
                    time.sleep(.05)
                assert writer.poll() is None
                writer.kill()
                code = writer.wait(timeout=15)
                assert code != 0
            finally:
                if writer.poll() is None:
                    writer.stdin.close()
                    writer.wait(timeout=15)
        assert not any((active / (DB + suffix)).exists() for suffix in ('-wal','-shm'))
        hot = {DB: digest(database), JOURNAL: digest(journal)}
        assert hot[DB] != baseline and database.stat().st_ino == before_file
        with journal.open('rb') as log:
            header = log.read(28)
        assert header[:8] == MAGIC and int.from_bytes(header[8:12], 'big') > 0
        reference = temp / 'sqlite-reference'
        reference.mkdir()
        for filename in (DB, JOURNAL):
            shutil.copyfile(active / filename, reference / filename)
        assert database_state(reference, row_reader) == rows
        assert digest(reference / DB) == baseline and not (reference / JOURNAL).exists()
        # The older package receives the real private profile before any other
        # program can recover the original. It must leave the entire family intact.
        refusals = []
        for _ in range(2):
            run = subprocess.run([old_worker, '--profile', profile, 'scan'], stdout=subprocess.PIPE,
                                 stderr=subprocess.PIPE, timeout=40)
            assert run.returncode == 1 and not run.stdout, run.stderr[-512:]
            error = json.loads(run.stderr)
            assert error == {'error': 'the database journal requires inspection'}, error
            assert {p.name: digest(p) for p in active.glob(DB + '*')} == hot
            assert digest(config) == yaml
            refusals.append(error)
    return dict(preparedJournalMode=former_mode, pid=writer.pid, exit=code, beforeDatabaseSha256=baseline,
                referenceSha256=baseline, originalFamily=hot, bytes={name:(active / name).stat().st_size for name in hot},
                header=header.hex(), fileId=before_file, photoFileId=first_photo[0], photoSha256=first_photo[1],
                configSha256=yaml, oldRefusals=refusals)


def after_restart(proof, profile, photo):
    active = profile / 'active'
    assert (active / DB).stat().st_ino == proof['fileId']
    assert digest(active / 'config.yaml') == proof['configSha256']
    assert photo.stat().st_ino == proof['photoFileId'] and digest(photo) == proof['photoSha256']
    backup = profile / 'backups'
    matches = []
    for path in backup.glob('ifw-rollback-*/original.db'):
        log = path.with_name('original.journal')
        if log.is_file() and digest(path) == proof['originalFamily'][DB] and digest(log) == proof['originalFamily'][JOURNAL]:
            matches.append(path.parent.name)
    generation, = matches
    proof['retainedGeneration'] = generation


def replay_captures(disc, control, candidate):
    old = USER / 'hot-journal-control'
    assert digest(old / WORKER) == control['workerSha256']
    assert (old / 'REVISION.txt').read_text('ascii').strip() == control['revision']
    observer = disc / 'tools/rust-qa/prototype/hot_journal_recovery.py'
    with tempfile.TemporaryDirectory(prefix='hot-replays-', dir=USER) as name:
        result = Path(name) / 'windows.json'
        subprocess.run([sys.executable, '-X', 'utf8', '-IB', observer, candidate, old / 'captures',
                        '--previous', old / WORKER, '--native-spill', '--output', result], check=True, timeout=360)
        return json.loads(result.read_bytes())


def verify(inputs, gui):
    proof = gui['interruptedDatabase']
    assert proof['beforeDatabaseSha256'] == proof['referenceSha256'] != proof['originalFamily'][DB]
    assert bytes.fromhex(proof['header'])[:8] == MAGIC and proof['retainedGeneration'].startswith('ifw-rollback-')
    assert proof['pid'] and proof['exit'] and proof['fileId'] and len(proof['configSha256']) == 64
    assert proof['photoFileId'] == gui['photos']['rust']['ntfsId'] and proof['photoSha256'] == gui['photos']['rust']['sha256']
    assert proof['oldRefusals'] == [{'error':'the database journal requires inspection'}] * 2
    assert gui['rows']['rust'] == gui['rows']['reopened'] == gui['rows']['restored'] == gui['rows']['wpfBeforeWitness']
    assert gui['rows']['returned'] == gui['rows']['wpfReopened']
    assert all(len(gui['uploads'][k]) == n for k,n in [('seed',1),('import',1),('reopen',0),('return',1),('wpfReopen',0)])
    replay = gui['hotJournalReplay']
    assert replay['package']['sourceRevision'] == inputs['revision'] and replay['package']['workerSha256'] == gui['sha256'][WORKER]
    assert replay['captureReceipt'] == CAPTURE_RECEIPT and set(replay['cases']) == CASES
    assert replay['nativeSpill']['boundary']['publishedHeaders'] > 1
    for case in (*replay['cases'].values(), replay['nativeSpill']):
        previous = case['previous']
        assert previous['sourceRevision'] == inputs['hotJournalControl']['revision']
        assert previous['workerSha256'] == inputs['hotJournalControl']['workerSha256']
        assert previous['attempts'] == proof['oldRefusals']
        for field in ('healthyControl', 'current'):
            observed = case[field]
            assert observed['beforeFirstScan']['logicalSha256'] == case['logicalSha256'] and observed['assetId'] == 'local-id'
            assert [v['uploaded'] for v in observed['starts']] == [0,0,1,0]
            assert all(v['failed'] == v['downloaded'] == v['pending'] == 0 for v in observed['starts'])
        assert set(case['current']['retainedPair']) == {case['modifiedMain'],case['hotJournal']}


if __name__ == '__main__':
    args = sys.argv[1:]
    if len(args) != 3 or args[0] != '--spill':
        raise SystemExit('Expected --spill PRIVATE_DATABASE PRIVATE_READY_FILE')
    db = Path(args[1]).resolve(strict=True)
    notice = Path(args[2])
    ready = notice.parent.resolve(strict=True)
    if os.name != 'nt' or os.environ.get('COMPUTERNAME','').casefold() != 'ifw-desktop-qa' or os.environ.get('USERNAME','').casefold() != 'ifw-ui':
        raise SystemExit('Requires the disposable Windows test desktop')
    expected = Path(os.environ['LOCALAPPDATA']) / 'immich-folder-watch-imported' / 'active' / DB
    if db != expected or ready.parent != USER or not ready.name.startswith('hot-wpf-') or notice.name != 'flushed':
        raise SystemExit('Unexpected test paths')
    spill(db, ready / 'flushed')

"""Refuse an interrupted large .NET-shaped donor, then import after native SQLite rollback."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from first_claim import private_environment, snapshot
from imported_tombstone import MARKED, NAME, album_peer, digest, flow, initial_seal, pad_database, stopped_history


WORKER = Path('/worker')
DB = 'sync-state.db'
JOURNAL = DB + '-journal'
EXPIRES = '2021-01-01T00:02:00.0000000+00:00'
STATUS = 'SELECT relative_path,asset_id,album_name,status,tombstone_expires_at_utc,last_synchronized_at_utc FROM sync_entries'


def memory_gate():
    deadline = time.monotonic() + 180
    while True:
        line, = (s for s in Path('/proc/meminfo').read_text().splitlines() if s.startswith('MemAvailable:'))
        if int(line.split()[1]) >= 7680 * 1024:
            return
        if time.monotonic() >= deadline:
            raise RuntimeError('Less than 7.5 GiB of RAM available for the next large phase.')
        time.sleep(5)


def family(folder):
    result = {}
    for path in sorted(folder.iterdir()):
        info = path.lstat()
        assert path.is_file() and not path.is_symlink() and info.st_nlink == 1
        result[path.name] = (info.st_dev, info.st_ino, info.st_ctime_ns, info.st_mtime_ns, info.st_size, digest(path))
    return result


def build_donor(seed, donor):
    shutil.copyfile(seed/'active/config.yaml', donor/'config.yaml')
    with closing(sqlite3.connect((seed/'active'/DB).as_uri() + '?mode=ro', uri=True)) as src, \
            closing(sqlite3.connect(donor/DB)) as db:
        src.backup(db)
        assert db.execute('PRAGMA journal_mode=DELETE').fetchone() == ('delete',)
        pad_database(db)
        with db:
            assert db.execute('UPDATE sync_entries SET status=1,last_synchronized_at_utc=?, '
                              'tombstone_expires_at_utc=? WHERE relative_path=? AND asset_id=?',
                              (MARKED, EXPIRES, NAME, 'remote-id')).rowcount == 1
            assert db.execute('UPDATE sync_account_status SET last_successful_sync_utc=?', (MARKED,)).rowcount == 1
            # Give SQLite enough other live pages to spill the first dirty page before commit.
            db.executemany('INSERT INTO sync_account_status VALUES (?,?)',
                           ((hashlib.sha256(f'clock-{i}'.encode()).hexdigest(), MARKED) for i in range(384)))
        assert db.execute(STATUS).fetchall() == [(NAME, 'remote-id', 'Summer', 1, EXPIRES, MARKED)]
    assert (donor/DB).stat().st_size > 128 * 1024**2
    return stopped_history(donor/DB)


def interrupt(home, donor):
    # Terminate only our own synthetic writer, after SQLite has written uncommitted pages.
    code = """
import pathlib, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
db.execute('PRAGMA synchronous=FULL')
db.execute('PRAGMA cache_size=3')
db.execute('BEGIN IMMEDIATE')
assert db.execute('UPDATE sync_entries SET status=0,tombstone_expires_at_utc=NULL').rowcount == 1
assert db.execute("UPDATE sync_account_status SET last_successful_sync_utc='2034-02-28T05:04:05.1234567+00:00'").rowcount == 385
pathlib.Path(sys.argv[2]).touch()
sys.stdin.buffer.read(1)
db.rollback()
"""
    ready = home/'ready'
    with subprocess.Popen([sys.executable, '-IB', '-c', code, donor/DB, ready], stdin=subprocess.PIPE) as writer:
        try:
            deadline = time.monotonic() + 30
            while not ready.exists():
                if writer.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError('SQLite did not reach the spill boundary.')
                time.sleep(.025)
            with (donor/JOURNAL).open('rb') as journal:
                assert journal.read(8) == bytes.fromhex('d9d505f920a163d7')
        finally:
            if writer.poll() is None:
                writer.kill()
            writer.wait(timeout=10)
        assert writer.returncode == -signal.SIGKILL


def trial(home, peer):
    env = private_environment(home)

    def call(*args, draft=None, refusal=None):
        run = subprocess.run([WORKER, *args], env=env, input=json.dumps(draft).encode() if draft else b'',
                             capture_output=True, timeout=120)
        if refusal:
            assert run.returncode == 1 and not run.stdout
            assert refusal in json.loads(run.stderr)['error']
            return
        assert run.returncode == 0, (args[0], run.returncode)
        return json.loads(run.stdout)

    seed, media = home/'seed', home/'media'
    media.mkdir()
    donor = home/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    donor.mkdir(parents=True)
    draft = call('--profile', seed, 'describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True,
                 apiKey=flow.KEY, batchIntervalSeconds=1,
                 sources=[dict(mode='sync', path=str(media), albumName='Summer', extensions=['.jpg'])])
    call('--profile', seed, 'save', draft=draft)
    assert call('--profile', seed, 'scan')['downloaded'] == 1
    assert (media/NAME).read_bytes() == flow.EXISTING and peer.originals == ['remote-id']
    former = home/'former.jpg'
    (media/NAME).rename(former)
    (media/NAME).write_bytes(flow.NEW)
    peer.assets['remote-id']['trashed'] = True
    media_before = snapshot(media)

    memory_gate()
    history = build_donor(seed, donor)
    assert len(history[0]) == 1 and len(history[1]) == 385
    committed = family(donor)
    offer = call('select-profile', '--offer-import')['importOffer']
    profile = Path(offer['destination'])
    assert profile.is_relative_to(home) and not profile.exists()
    admission = ('--profile', profile, 'import-legacy', donor, '--expect-offer')
    interrupt(home, donor)
    hot = family(donor)
    assert set(hot) == {'config.yaml', DB, JOURNAL} and hot['config.yaml'] == committed['config.yaml']
    assert hot[DB][-1] != committed[DB][-1] and hot[DB][:2] == committed[DB][:2]
    archive = home/'held'
    archive.mkdir()
    for name in hot:
        shutil.copyfile(donor/name, archive/name)
    preserved = family(archive)
    assert all(preserved[name][-2:] == hot[name][-2:] for name in hot)
    # Never point SQLite at the held pair. Inspect just the dirty main on a third, disposable copy.
    dirty = home/'isolated.db'
    shutil.copyfile(archive/DB, dirty)
    with closing(sqlite3.connect(dirty.as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
        assert db.execute(STATUS).fetchone()[3:5] == (0, None)
    dirty.unlink()
    warning = call('select-profile', '--offer-import')
    assert warning['selection'] == 'default' and 'importOffer' not in warning
    assert 'Could not read the .NET profile' in warning['importWarning']
    assert family(donor) == hot and not profile.exists()
    call(*admission, offer['token'], refusal='Recover the pending SQLite rollback journal')
    assert family(donor) == hot and not profile.exists() and not peer.uploads
    assert not list(home.rglob('ifw-import-*')) and not list(home.rglob('installed-profile-v1.json'))

    memory_gate()
    with closing(sqlite3.connect(donor/DB)) as db:
        assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
    recovered = family(donor)
    assert set(recovered) == set(committed) == {'config.yaml', DB}
    assert recovered[DB][:2] == committed[DB][:2] and recovered[DB][-2:] == committed[DB][-2:]
    assert recovered['config.yaml'] == committed['config.yaml'] and stopped_history(donor/DB) == history
    fresh = call('select-profile', '--offer-import')['importOffer']
    assert Path(fresh['destination']) == profile
    admitted = call(*admission, fresh['token'])
    assert not admitted['alreadyImported']
    record = admitted['importedProfile']
    active = profile/'active'
    assert set(record['stagedDatabase']) == {DB}
    assert record['stagedDatabase'][DB]['sha256'] == digest(active/DB) == recovered[DB][-1]
    assert not (active/DB).samefile(donor/DB) and stopped_history(active/DB) == history
    config = digest(active/'config.yaml')
    assert config == committed['config.yaml'][-1]
    profile_id = call('describe')['profileId']
    scans = []
    for attempt in range(2):
        memory_gate()
        report = call('scan')
        assert not any(report[k] for k in ('downloaded', 'pending', 'failed'))
        assert report['uploaded'] == 1 - attempt and peer.uploads == [flow.NEW]
        assert peer.assets['local-id']['album'] == flow.COLLECTION and peer.assets['remote-id']['trashed']
        assert peer.originals == ['remote-id'] and not (peer.trash or peer.creates or peer.renames or peer.removals)
        assert snapshot(media) == media_before and former.read_bytes() == flow.EXISTING
        assert family(donor) == recovered and family(archive) == preserved
        seal = initial_seal(profile, profile_id, record['sourceGeneration'], config, history, recovered[DB][-2])
        current = stopped_history(active/DB)
        assert len(current[0]) == 1 and len(current[1]) == 385
        with closing(sqlite3.connect((active/DB).as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
            assert db.execute(STATUS).fetchone()[:5] == (NAME, 'local-id', 'Summer', 0, None)
        assert current[1][1:] == history[1][1:] and current[1][0][-1] > MARKED
        if attempt:
            assert (seal, current) == first
        else:
            first = (seal, current)
        scans.append({key: report[key] for key in ('uploaded', 'unchanged', 'failed', 'pending', 'downloaded')})
    return dict(workerSha256=digest(WORKER), sqlite=sqlite3.sqlite_version, lifetimeTicks=1200000000,
                databaseBytes=committed[DB][-2], committedSha256=committed[DB][-1], spilledSha256=hot[DB][-1],
                journalBytes=hot[JOURNAL][-2], journalSha256=hot[JOURNAL][-1], dirtyMainStatus=0,
                warningWithoutOffer=True, refusedImport=True, hotFamilyPreserved=True, recoveredCommittedBytes=True,
                stagedRowsMatched=True, accountClocks=385, unrelatedClocksPreserved=384,
                initialSeal=seal[1], sameSealAndHistoryOnRestart=True, originalsPreserved=True, scans=scans)


if __name__ == '__main__':
    if not __debug__ or os.environ.get('HOME') != '/tmp' or len(os.sched_getaffinity(0)) != 1 \
            or {name for _, name in socket.if_nameindex()} != {'lo'} or not WORKER.is_file():
        raise SystemExit('Use the isolated single-CPU Bubblewrap command from large-hot-donor.md.')
    os.umask(0o077)
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp, album_peer() as server:
        print(json.dumps(trial(Path(tmp), server), indent=2))

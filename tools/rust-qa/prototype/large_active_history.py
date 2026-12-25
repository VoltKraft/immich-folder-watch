"""Reopen a JPEG mirror with a large excluded PNG history on the same account and source."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
from time import perf_counter_ns
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import large_sync_inventory as mirror


SMALL = 16
REMOTE = 10_000
WIDE = 99_999
BOUNDARY = 100_001
LARGE = 320_000


def seed_history(worker, home, media, peer, database, count):
    """Derive both lookup keys and path casing from a real transfer on this filesystem."""
    seed = mirror.Session(worker, home/'seed', media, peer)
    mirror.published(peer)
    code, report = seed.call('scan')
    assert code == 0 and report['downloaded'] == 1 and not report['failed'], report
    assert peer.originals == ['remote-id'] and (media/'remote.jpg').read_bytes() == mirror.REMOTE
    (media/'remote.jpg').rename(home/'seed.jpg')
    peer.originals.clear()
    peer.assets.clear()
    with closing(sqlite3.connect((seed.profile/'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as db:
        row, = db.execute('SELECT account_scope,source_path,source_key,relative_path_key,album_name '
                          'FROM sync_entries WHERE status=0 AND asset_id=?', ('remote-id',))
    account, source, key, name, album = row
    assert Path(source) == media and album == 'Summer' and name in ('remote.jpg', 'REMOTE.JPG')
    prefix = {WIDE: 'img_' + '0123456789_' * 21,
              LARGE: 'family_camera_original_' + '0123456789_' * 6}.get(count, 'img_')
    with closing(sqlite3.connect(database)) as db, db:
        assert db.execute('SELECT count(*) FROM sync_entries').fetchone() == (0,)
        db.execute("""
            WITH RECURSIVE seq(n) AS (VALUES(1) UNION ALL SELECT n+1 FROM seq WHERE n < ?),
            photos AS (SELECT n, ? || printf('%06d.png',n) AS filename FROM seq)
            INSERT INTO sync_entries
            SELECT ?, ?, ?, filename, CASE WHEN ? THEN upper(filename) ELSE filename END,
                   printf('6ad66723-f5af-4f34-963c-%012x',n), ?, 4096+n,
                   '2021-01-01T00:00:00.0000000+00:00', n%2, 0,
                   '2021-01-01T00:01:00.0000000+00:00', NULL
            FROM photos
        """, (count, prefix, account, source, key, name == 'REMOTE.JPG', album))
        db.execute("INSERT INTO sync_account_status VALUES (?, '2021-01-01T00:01:00.0000000+00:00')", (account,))
        # All textual fields have constant encoded width in this fixture. Count
        # only those columns, without the additional in-memory entry overhead.
        one = db.execute('SELECT * FROM sync_entries LIMIT 1').fetchone()
        text_bytes = count * sum(len(value.encode('utf-8')) for value in one if isinstance(value, str))
        assert count != WIDE or text_bytes > 64*1024**2
    return (account, source, key), text_bytes


def history(database, count, scope):
    """Hash every excluded row and row ID without materializing the full result in memory."""
    with tempfile.TemporaryDirectory(dir=database.parent.parent.parent) as tmp:
        # A read-only SQLite connection may still create a shared-memory file.
        for suffix in ('', '-wal', '-shm'):
            path = database.with_name(database.name + suffix)
            if not suffix or path.is_file():
                shutil.copyfile(path, Path(tmp)/path.name)
        with closing(sqlite3.connect((Path(tmp)/database.name).as_uri()+'?mode=ro', uri=True)) as db:
            assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
            digest = hashlib.sha256()
            rows = db.execute('SELECT rowid,* FROM sync_entries ORDER BY rowid')
            for number in range(1, count+1):
                row = next(rows)
                assert row[0] == number and row[1:4] == scope and row[4].endswith('.png')
                digest.update((repr(row)+'\n').encode())
            selected = list(rows)
            clock, = db.execute('SELECT rowid,* FROM sync_account_status')
            assert clock[1] == scope[0] and all(row[1:4] == scope for row in selected)
            return digest.hexdigest(), selected, clock


class ObservedPeer(mirror.Peer):
    """Record only elapsed times and counts, never request paths, headers or bodies."""
    def parse_request(self):
        parsed = super().parse_request()
        observer = getattr(self.server, 'observer', None)
        if parsed and observer is not None:
            observer.request(self.command, self.path)
        return parsed


class ScanProgress:
    """Observe only new backup generations of one disposable profile."""
    ROUTES = {('GET', '/api/albums'): 'albums', ('POST', '/api/search/metadata'): 'search',
              ('POST', '/api/assets'): 'upload'}
    FILES = {'snapshot.partial': 'partial', 'snapshot.db': 'snapshot', 'recovery.manifest': 'manifest'}

    def __init__(self, profile):
        self.root = profile/'backups'
        self.existing = set(self.root.glob('ifw-backup-*'))
        self.requests = {}
        self.backup = dict(samples=0, errors=0)
        self.lock = threading.Lock()
        self.done = threading.Event()
        self.start = perf_counter_ns()

    def request(self, method, path):
        with self.lock:
            ms = (perf_counter_ns()-self.start)//1_000_000
            for key in ('api', self.ROUTES.get((method, path))):
                if key:
                    event = self.requests.setdefault(key, dict(firstMs=ms, count=0))
                    event.update(lastMs=ms, count=event['count']+1)

    def sample(self, ms):
        self.backup['samples'] += 1
        try:
            for generation in set(self.root.glob('ifw-backup-*')) - self.existing:
                # Directory metadata only. Opening a live SQLite file can affect Windows sharing.
                with os.scandir(generation) as entries:
                    for entry in entries:
                        key = self.FILES.get(entry.name)
                        if key:
                            size = entry.stat(follow_symlinks=False).st_size
                            event = self.backup.setdefault(key, dict(firstMs=ms, peakMs=ms, bytes=size))
                            if size > event['bytes']:
                                event.update(peakMs=ms, bytes=size)
        except OSError:
            # A directory can disappear between enumeration and sampling.
            self.backup['errors'] += 1

    def observe(self):
        while not self.done.wait(2):
            self.sample((perf_counter_ns()-self.start)//1_000_000)


def timed_scan(session, peer, timings, progress, stage):
    """Include process startup and JSON readback, retaining the existing worker deadline."""
    observer = ScanProgress(session.profile)
    thread = threading.Thread(target=observer.observe, daemon=True)
    thread.start()
    peer.observer = observer
    try:
        try:
            result = session.call('scan')
        finally:
            elapsed = perf_counter_ns() - observer.start
            peer.observer = None
            observer.done.set()
            thread.join()
            observer.sample(elapsed//1_000_000)
            progress[stage] = dict(requests=observer.requests, backup=observer.backup)
    except subprocess.TimeoutExpired:
        # Leave room for the guest's 1,500-character diagnostic tail.
        summary = json.dumps(progress[stage], separators=(',', ':'))
        raise TimeoutError(f'{stage} scan timed out at {elapsed//1_000_000} ms, '
                           f'completed scans (ns) {timings}, observed {summary}') from None
    timings[stage] = elapsed
    return result


def trial(worker, home, count, previous):
    """Use a fresh worker process for every scan, including the final quiet restart."""
    media = home/'mirror'
    if count == REMOTE:
        # A long Linux source label makes the persisted rows exceed 64 MiB
        # while the original remote inventory still fits in one API response.
        media = media.joinpath(*['archive-' + 'a'*165]*20)
    media.mkdir(parents=True)
    local, remote = media/'local.jpg', media/'remote.jpg'
    with mirror.receiver(handler=ObservedPeer) as peer:
        session = mirror.Session(worker, home/'profile', media, peer)
        database = session.profile/'active/sync-state.db'
        scope, text_bytes = seed_history(worker, home, media, peer, database, count)
        if count == REMOTE:
            assert text_bytes > 64*1024**2
            for n in range(1, count+1):
                peer.assets[f'6ad66723-f5af-4f34-963c-{n:012x}'] = dict(
                    name=f'img_{n:06}.png', bytes=b'excluded', album=mirror.sync_flow.COLLECTION, trashed=False)
        existing = dict(peer.assets)
        before = history(database, count, scope)
        assert not before[1]
        size = database.stat().st_size
        assert count != LARGE or size > 128*1024**2
        local.write_bytes(mirror.LOCAL)
        local_id = local.stat().st_ino
        timings, progress = {}, {}
        code, first = timed_scan(session, peer, timings, progress, 'firstScan')
        result = dict(historyRows=count, historyTextBytes=text_bytes, historySha256=before[0],
                      databaseBytes=size, firstScan=first)
        if previous:
            assert code == 1 and first['failed'] == 1 and not first['uploaded'] and not first['downloaded'], first
            assert 'mapping read exceeds its resource limit' in str(first['errors']), first
            assert history(database, count, scope) == before
            assert not (peer.uploads or peer.originals or peer.delete_attempts)
            assert peer.assets == existing
        else:
            assert code == 0 and first['uploaded'] == 1 and not first['failed'] and not first['pending'], first
            assert peer.uploads == [mirror.LOCAL] and not peer.originals
            mirror.check_peer(peer)
            mirror.published(peer)
            code, incoming = timed_scan(session, peer, timings, progress, 'download')
            assert code == 0 and incoming['downloaded'] == 1 and not incoming['failed'], incoming
            remote_id = remote.stat().st_ino
            established = history(database, count, scope)
            digest, selected, clock = established
            assert digest == before[0] and clock[2] == incoming['lastSuccessfulSync'] > before[2][2]
            assert [(r[4], r[6], r[7], r[10], r[11]) for r in selected] == [
                ('local.jpg', 'local-id', 'Summer', 0, 0), ('remote.jpg', 'remote-id', 'Summer', 1, 0)]
            code, reopened = timed_scan(session, peer, timings, progress, 'reopened')
            assert code == 0 and reopened['unchanged'] == 2, reopened
            assert not any(reopened[k] for k in ('uploaded', 'downloaded', 'failed', 'pending')), reopened
            assert history(database, count, scope) == established
            assert remote.stat().st_ino == remote_id and remote.read_bytes() == mirror.REMOTE
            assert peer.uploads == [mirror.LOCAL] and peer.originals == ['remote-id']
            mirror.check_peer(peer)
            result.update(download=incoming, reopened=reopened, clock=clock[2],
                          selectedIds=[r[6] for r in selected], uploadSha256=mirror.sha(mirror.LOCAL),
                          downloadSha256=mirror.sha(mirror.REMOTE))
        assert local.stat().st_ino == local_id and local.read_bytes() == mirror.LOCAL
        assert all(peer.assets[k] == v and not v['trashed'] for k, v in existing.items())
        assert not (peer.creates or peer.renames or peer.removals or peer.trash or peer.delete_attempts)
        return dict(result, historyPreserved=True, scanElapsedNs=timings, scanProgress=progress)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--previous', action='store_true', help='require the original mapping limit refusal')
    sizes = parser.add_mutually_exclusive_group()
    sizes.add_argument('--remote', action='store_const', dest='count', const=REMOTE,
                       help='keep all excluded IDs in the remote album under a deep Linux source')
    sizes.add_argument('--small', action='store_const', dest='count', const=SMALL,
                       help='verify the positive control with 16 rows')
    sizes.add_argument('--wide', action='store_const', dest='count', const=WIDE,
                       help='use 99,999 rows with more than 64 MiB of text')
    sizes.add_argument('--large', action='store_const', dest='count', const=LARGE,
                       help='use 320,000 long names and a database over 128 MiB')
    parser.set_defaults(count=BOUNDARY)
    parser.add_argument('--temp-root', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not __debug__:
        parser.error('run with assertions enabled')
    if args.previous and args.count == SMALL:
        parser.error('the positive control requires successful transfers')
    if args.count == REMOTE and sys.platform != 'linux':
        parser.error('the long source label requires Linux')
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory(dir=args.temp_root) as tmp:
        home = Path(tmp).resolve()
        env = dict(HOME=str(home))
        for key in ('XDG_RUNTIME_DIR', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME'):
            (home/key).mkdir(mode=0o700)
            env[key] = str(home/key)
        with patch.dict(os.environ, env):
            report = trial(worker, home, args.count, args.previous)
    revision = worker.with_name('REVISION.txt')
    report.update(previous=args.previous, workerSha256=mirror.sha(worker.read_bytes()),
                  sourceRevision=revision.read_text().strip() if revision.is_file() else None)
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(report, stream, indent=2)
        stream.write('\n')

"""Reopen a whole-library mirror with a large excluded history in one guarded album."""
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


COUNT = 100_001
FORMER, LITERAL = 'Holiday_2026', r'Holiday\2026'


def seed(database, scope, folder, title, count, uppercase):
    """Append excluded PNG mappings to a stopped synthetic profile using its measured keys."""
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("""
            WITH RECURSIVE seq(n) AS (VALUES(1) UNION ALL SELECT n+1 FROM seq WHERE n < ?),
            photos AS (SELECT n, ? || printf('img_%06d.png',n) AS filename FROM seq)
            INSERT INTO sync_entries
            SELECT ?, ?, ?, filename, CASE WHEN ? THEN upper(filename) ELSE filename END,
                   printf('6ad66723-f5af-4f34-963c-%012x',n), ?, 4096+n,
                   '2021-01-01T00:00:00.0000000+00:00', n%2, 0,
                   '2021-01-01T00:01:00.0000000+00:00', NULL
            FROM photos
        """, (count, folder + os.sep, *scope, uppercase, title))
        assert db.execute('SELECT changes()').fetchone() == (count,)


def snapshot(database, count):
    """Hash every excluded column and row ID on a private copy of the stopped database."""
    with tempfile.TemporaryDirectory(dir=database.parent.parent.parent) as tmp:
        for suffix in ('', '-wal', '-shm'):
            path = database.with_name(database.name + suffix)
            if not suffix or path.is_file():
                shutil.copyfile(path, Path(tmp)/path.name)
        with closing(sqlite3.connect((Path(tmp)/database.name).as_uri()+'?mode=ro', uri=True)) as db:
            assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
            historical = hashlib.sha256()
            selected = {}
            seen = 0
            for row in db.execute('SELECT rowid,* FROM sync_entries ORDER BY rowid'):
                if row[4].endswith('.png'):
                    historical.update((repr(row)+'\n').encode())
                    seen += 1
                else:
                    name = Path(row[4]).as_posix()
                    assert name not in selected and len(selected) < 3
                    selected[name] = row
            assert seen == count
            clock, = db.execute('SELECT rowid,* FROM sync_account_status')
            return historical.hexdigest(), selected, clock


def identity(path):
    stat = path.stat()
    assert stat.st_ino
    return [stat.st_dev, stat.st_ino, stat.st_mode]


def trial(worker, home, count, previous, former):
    """Start a fresh worker for each scan. Both independent downloads must survive a restart."""
    # The local rename trial can also import seed() on a disc without these peer modules.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import duplicate_album_titles as albums
    import reserved_album

    profile, media = home/'profile', home/'mirror'
    database = profile/'active/sync-state.db'
    media.mkdir()
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env.update(HOME=str(home), NO_PROXY='127.0.0.1')
    for key in ('XDG_RUNTIME_DIR', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME'):
        (home/key).mkdir(mode=0o700)
        env[key] = str(home/key)

    def scan(failure):
        run = subprocess.run([worker, '--profile', profile, 'scan'], capture_output=True,
                             env=env, encoding='utf-8', timeout=150)
        assert albums.download_order.KEY not in run.stdout + run.stderr
        assert run.returncode == int(failure), run.returncode
        report = json.loads(run.stdout)
        assert bool(report['failed']) == failure and not (report['uploaded'] or report['pending']), report
        return report

    with albums.running_peer() as peer:
        reserved_album.settings(worker, profile, media, peer, env)
        assert scan(False)['downloaded'] == 1 and peer.originals == [albums.FIRST]
        _, initial, initial_clock = snapshot(database, 0)
        first, = initial.values()
        scope = first[1:4]
        assert Path(scope[1]) == media and first[6:8] == (albums.FIRST, 'Holiday')
        assert first[5] in (first[4], first[4].upper())
        folder, title = (FORMER, LITERAL) if former else ('Holiday', 'Holiday')
        seed(database, scope, folder, title, count, first[5] == first[4].upper())
        digest, rows, clock = snapshot(database, count)
        assert rows == initial and clock == initial_clock
        albums.introduce_conflict(peer, LITERAL if former else reserved_album.RESERVED)
        sentinels = {}
        protected = ['Holiday/first.jpg', 'Holiday']
        for name in ((FORMER, LITERAL) if former else ('Holiday',)):
            if former:
                (media/name).mkdir()
                protected.append(name)
            path = name + '/pending.jpg'
            sentinels[path] = ('synthetic pending photo in ' + name).encode()
            (media/path).write_bytes(sentinels[path])
        retained = {name:identity(media/name) for name in [*protected, *sentinels]}
        expected = dict(albums.BEFORE)
        if not previous:
            expected.update(albums.UNRELATED)
        stages = []
        for restart in (False, True):
            reads = peer.album_reads
            start = len(peer.originals)
            report = scan(True)
            requests = peer.originals[start:]
            wanted = [] if restart or previous else list(albums.UNRELATED.values())
            assert report['downloaded'] == len(wanted) and sorted(requests) == sorted(wanted), (report, requests)
            errors = report['errors']
            assert report['failed'] == len(errors) == (1 if former else 2), report
            if not former:
                assert any(reserved_album.RESERVED in error for error in errors)
                assert not (media/reserved_album.RESERVED).exists()
            if previous:
                assert any('mapping read exceeds its resource limit' in error for error in errors)
            elif former:
                assert 'previous Linux album directory' in errors[0] and FORMER in errors[0]
            else:
                assert any('previous album membership cannot verify this directory' in error for error in errors)
            if former and previous:
                assert peer.album_reads == reads
            else:
                assert peer.album_reads > reads
            assert not peer.mutations and not any(a['trashed'] for a in peer.assets.values())
            assert {p.relative_to(media).as_posix() for p in media.rglob('*.jpg')} == set(expected) | set(sentinels)
            for name, body in sentinels.items():
                assert (media/name).read_bytes() == body
            for name, before in retained.items():
                assert identity(media/name) == before
            now, selected, current = snapshot(database, count)
            assert now == digest and selected['Holiday/first.jpg'] == first
            assert set(selected) == set(expected)
            for name, asset in expected.items():
                row = selected[name]
                member = peer.assets[asset]['album']
                assert row[1:4] == scope and row[6] == asset and row[7] == peer.albums.get(member, '')
                assert row[10:12] == (1, 0) and row[8] == len(peer.assets[asset]['bytes'])
                assert (media/name).read_bytes() == peer.assets[asset]['bytes']
                retained[name] = identity(media/name)
            assert current[:2] == clock[:2] and current[2] == report['lastSuccessfulSync']
            if restart or previous:
                assert current == clock and selected == rows
            else:
                assert current[2] > clock[2]
            rows, clock = selected, current
            stages.append(dict(report=report, originals=requests, albumReads=peer.album_reads-reads,
                               selected={name:[row[0], row[6]] for name,row in rows.items()}))
        return dict(previous=previous, former=former, excludedRows=count, historySha256=digest, stages=stages,
                    identities=retained, mutations=peer.mutations, historyPreserved=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--former', action='store_true', help='guard both Linux spellings of a former album')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--small', action='store_true', help='check the working control with only 16 excluded rows')
    mode.add_argument('--previous', action='store_true', help='require the original whole-source refusal')
    parser.add_argument('--temp-root', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not __debug__:
        parser.error('run with assertions enabled')
    if args.former and sys.platform != 'linux':
        parser.error('the former layout requires Linux')
    program = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory(dir=args.temp_root) as tmp:
        result = trial(program, Path(tmp).resolve(), 16 if args.small else COUNT, args.previous, args.former)
    revision = program.with_name('REVISION.txt')
    result.update(workerSha256=hashlib.sha256(program.read_bytes()).hexdigest(),
                  sourceRevision=revision.read_text().strip() if revision.is_file() else None)
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, indent=2)
        stream.write('\n')

"""Rename a live whole-library album with 100,001 excluded mappings on the active source."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
from large_cold_history import seed
from reserved_album import albums, settings
from upload_new_stop import monitoring, stop, wait_report


COUNT = 100_001
BEFORE = 'Holiday'
AFTER = 'Moved'
LIMIT = 'mapping read exceeds its resource limit'


class RenamePeer(albums.Peer):
    """Only allow creation and rename of Holiday in the ownership trial."""

    def do_POST(self):
        if self.path != '/api/albums':
            return super().do_POST()
        body = json.loads(self.body())
        self.server.mutations.append([self.command, self.path, body])
        if (self.headers.get('x-api-key') != albums.download_order.KEY
                or not self.server.owned or self.server.albums or body != {'albumName': BEFORE}):
            return self.reply(409, {})
        self.server.albums = {albums.LEFT: BEFORE}
        self.server.assets = {albums.FIRST: albums.photo(albums.LEFT, 'first.jpg', albums.FIRST)}
        self.reply(201, {'id': albums.LEFT, 'albumName': BEFORE})

    def do_PATCH(self):
        body = json.loads(self.body())
        self.server.mutations.append([self.command, self.path, body])
        if (self.headers.get('x-api-key') != albums.download_order.KEY
                or not self.server.owned or self.path != '/api/albums/' + albums.LEFT
                or body != {'albumName': AFTER} or self.server.albums[albums.LEFT] != BEFORE):
            return self.reply(409, {})
        self.server.albums[albums.LEFT] = AFTER
        self.reply(200, {})


def identity(path):
    info = path.stat()
    assert info.st_ino
    return [info.st_dev, info.st_ino]


def rename_owned(peer, source, target, assets, expected):
    """Make one local change while the watcher waits for the unassigned inventory."""
    photos = {peer.assets[key]['name']: peer.assets[key]['bytes'] for key in assets}

    def staging_dirs(folder):
        # A completed download may leave an empty private staging directory.
        dirs = {}
        for path in folder.iterdir():
            if path.name not in photos:
                assert path.name.startswith('.ifw-internal-') and path.is_dir() and not list(path.iterdir())
                dirs[path.name] = identity(path)
        return dirs

    def inspect(folder):
        assert staging_dirs(folder) == staging
        for name, content in photos.items():
            assert (folder/name).read_bytes() == content
        return [identity(folder), *(identity(folder/name) for name in photos)]

    def park_and_rename():
        # NTFS may refuse to rename a parent while the watcher holds a child.
        # Move only our exact originals, outside the mirror on the same volume.
        parking = Path(tempfile.mkdtemp(dir=source.parent.parent))
        folder = source
        try:
            for name in photos:
                (source/name).rename(parking/name)
            assert {p.name for p in source.iterdir()} == set(staging) and identity(source) == expected[0]
            source.rename(target)
            folder = target
        finally:
            # Also restore the originals if parking or the directory move failed.
            for name in photos:
                if (parking/name).exists():
                    assert not (folder/name).exists()
                    (parking/name).rename(folder/name)
            parking.rmdir()

    previous = peer.after_listing
    entered, resume, released = threading.Event(), threading.Event(), threading.Event()

    def hold(album):
        if previous is not None:
            previous(album)
        if album is None and not entered.is_set():
            entered.set()
            if resume.wait(20):
                released.set()

    peer.after_listing = hold
    try:
        assert entered.wait(180), 'The unassigned inventory was not requested'
        staging = staging_dirs(source)
        before = inspect(source)
        assert before == expected and not target.exists()
        winerror = None
        try:
            source.rename(target)
        except OSError as error:
            if os.name != 'nt' or getattr(error, 'winerror', None) not in (5, 32, 33):
                raise
            winerror = error.winerror
            assert inspect(source) == before and not target.exists()
            park_and_rename()
        after = inspect(target)
        assert after == before and not source.exists()
    finally:
        peer.after_listing = previous
        resume.set()
    assert released.wait(5), 'The inventory barrier expired during the move'
    return {'from': source.name, 'to': target.name, 'barrier': 'unassigned',
            'method': 'parked' if winerror else 'direct', 'winerror': winerror, 'before': before, 'after': after}


def snapshot(database):
    """Read only a stopped profile. Retain all excluded row IDs and fields in the hash."""
    digest = hashlib.sha256()
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
        assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
        selected = {}
        excluded = 0
        for row in db.execute('SELECT rowid, * FROM sync_entries ORDER BY rowid'):
            if row[4].endswith('.png'):
                assert Path(row[4]).parent == Path(BEFORE) and row[7] == BEFORE
                digest.update((repr(row) + '\n').encode())
                excluded += 1
            else:
                assert row[6] not in selected and row[10:12] == (1, 0)
                selected[row[6]] = row
        leases = db.execute('SELECT directory_key, album_id FROM owned_albums').fetchall()
        clock = db.execute('SELECT rowid, * FROM sync_account_status').fetchone()
        assert clock or not selected
    assert excluded == COUNT
    return digest.hexdigest(), selected, leases, clock


def owned_baseline(database, historical, uppercase):
    """Check the live lease after watcher-created Holiday receives its first original."""
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        row, = db.execute('SELECT rowid, * FROM sync_entries WHERE asset_id=?', (albums.FIRST,))
        leases = db.execute('SELECT directory_key, album_id FROM owned_albums').fetchall()
        clock, = db.execute('SELECT rowid, * FROM sync_account_status')
        assert leases == [(BEFORE.upper() if uppercase else BEFORE, albums.LEFT)], leases
        assert row[4] == str(Path(BEFORE)/'first.jpg') and row[7] == BEFORE
    return historical, {albums.FIRST: row}, leases, clock


def trial(worker, home, peer, case, previous):
    profile, media = home/'profile', home/'mirror'
    media.mkdir()
    original, moved = media/BEFORE, media/AFTER
    peer.owned = case == 'owned'
    env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    settings(worker, profile, media, peer, env)
    argv = [str(worker), '--profile', str(profile)]

    def scan():
        result = subprocess.run([*argv, 'scan'], capture_output=True, env=env, timeout=180, check=True)
        return json.loads(result.stdout)

    assert scan()['downloaded'] == 1 and peer.originals == [albums.FIRST]
    database = profile/'active/sync-state.db'
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
        row, = db.execute('SELECT account_scope, source_path, source_key, relative_path_key FROM sync_entries')
        uppercase = row[3] == str(Path(BEFORE)/'first.jpg').upper()
        assert Path(row[1]) == media and (uppercase or row[3] == str(Path(BEFORE)/'first.jpg'))
    if peer.owned:
        # A cold start revokes old leases. Derive the same account and folder
        # keys in a disposable profile, then create the album in the live watch.
        original.rename(home/'seed')
        peer.albums, peer.assets, peer.originals, peer.album_reads = {}, {}, [], 0
        profile = home/'owned-profile'
        settings(worker, profile, media, peer, env)
        argv = [str(worker), '--profile', str(profile)]
        database = profile/'active/sync-state.db'
    seed(database, row[:3], BEFORE, BEFORE, COUNT, uppercase)
    before = snapshot(database)
    guard = original/'unrelated.txt'
    if case == 'guard':
        guard.write_bytes(b'independent document')
        guard_id = identity(guard)
    refusal = stable = None
    local_renames = []
    with monitoring(argv, env) as (proc, reports):
        initial = wait_report(reports, lambda r: peer.album_reads and (peer.owned or r['unchanged'] == 1 or r['failed']),
                              timeout=180)
        assert not any(initial[k] for k in ('failed', 'pending', 'uploaded', 'downloaded')), initial
        if peer.owned:
            original.mkdir()
            received = wait_report(reports, lambda r: r['failed'] or r['downloaded'], timeout=180)
            assert received['downloaded'] == 1 and not received['failed'], (received, peer.mutations)
            stable = wait_report(reports, lambda r: r['failed'] or r['unchanged'] == 1, timeout=180)
            assert not any(stable[k] for k in ('failed', 'pending', 'uploaded', 'downloaded')), stable
            before = owned_baseline(database, before[0], uppercase)
        directory_id, photo_id = identity(original), identity(original/'first.jpg')
        if peer.owned:
            local_renames.append(rename_owned(peer, original, moved, [albums.FIRST], [directory_id, photo_id]))
        else:
            peer.albums = {albums.LEFT: AFTER}
        peer.assets = {**peer.assets, albums.ROOT: albums.photo(None, 'root.jpg', albums.ROOT)}
        if previous or case == 'guard':
            refusal = wait_report(reports, lambda r: r['failed'] > 0, timeout=180)
            reason = LIMIT if previous else 'remote rename would move unrelated or edited files'
            assert any(reason in error for error in refusal['errors']), refusal
            if case == 'guard':
                assert identity(guard) == guard_id and guard.read_bytes() == b'independent document'
                assert not moved.exists() and identity(original) == directory_id
                guard.rename(home/guard.name)
        if not previous:
            changed = wait_report(reports, lambda r: (moved/'first.jpg').is_file() and (media/'root.jpg').is_file()
                                  and not r['failed'] and not r['pending'], timeout=180)
            assert not changed['uploaded'], changed
        assert stop(proc) == 0
    after = snapshot(database)
    assert before[0] == after[0]
    expected = [['POST', '/api/albums', {'albumName': BEFORE}],
                ['PATCH', '/api/albums/' + albums.LEFT, {'albumName': AFTER}]] if peer.owned else []
    assert peer.mutations == expected and peer.albums == {albums.LEFT: AFTER}, peer.mutations
    current = original if previous and not peer.owned else moved
    assert not (moved if current == original else original).exists()
    assert identity(current) == directory_id and identity(current/'first.jpg') == photo_id
    assert (current/'first.jpg').read_bytes() == peer.assets[albums.FIRST]['bytes']
    first = after[1][albums.FIRST]
    result = dict(case=case, previous=previous, excluded=COUNT, excludedSha256=before[0], initial=initial,
                  stable=stable, localRenames=local_renames, refusal=refusal,
                  directoryId=directory_id, photoId=photo_id, mutations=peer.mutations,
                  oldRowId=before[1][albums.FIRST][0], rowId=first[0], album=first[7], leases=after[2])
    if previous:
        assert after[1] == before[1] and after[3] == before[3] and not after[2]
        assert peer.originals == [albums.FIRST] and not (media/'root.jpg').exists()
        return result
    new_path = str(Path(AFTER)/'first.jpg')
    expected_mapping = list(before[1][albums.FIRST])
    expected_mapping[4:6] = [new_path, new_path.upper() if uppercase else new_path]
    expected_mapping[7] = AFTER
    assert first == tuple(expected_mapping), (first, expected_mapping)
    assert after[2] == ([(AFTER.upper() if uppercase else AFTER, albums.LEFT)] if peer.owned else [])
    assert set(after[1]) == {albums.FIRST, albums.ROOT} and after[1][albums.ROOT][4] == 'root.jpg'
    root_id = identity(media/'root.jpg')
    reopened = scan()
    assert reopened['unchanged'] == 2 and not any(reopened[k] for k in ('failed','pending','uploaded','downloaded'))
    # Startup retires the previous process's lease. History and clock survive.
    assert snapshot(database) == (after[0], after[1], [], after[3])
    assert peer.originals == [albums.FIRST, albums.ROOT]
    assert identity(moved) == directory_id and identity(moved/'first.jpg') == photo_id
    assert (moved/'first.jpg').read_bytes() == peer.assets[albums.FIRST]['bytes']
    if case == 'guard':
        assert identity(home/guard.name) == guard_id and (home/guard.name).read_bytes() == b'independent document'
    assert identity(media/'root.jpg') == root_id and (media/'root.jpg').read_bytes() == peer.assets[albums.ROOT]['bytes']
    assert peer.mutations == expected and not original.exists()
    return dict(result, changed=changed, reopened=reopened, rootId=root_id, originals=peer.originals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--case', choices=('remote', 'guard', 'owned'), default='remote')
    parser.add_argument('--previous', action='store_true', help='require the pre-fix mapping read refusal')
    parser.add_argument('--temp-root', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory(dir=args.temp_root) as tmp, albums.running_peer(RenamePeer) as server:
        report = trial(worker, Path(tmp), server, args.case, args.previous)
    report['workerSha256'] = hashlib.sha256(worker.read_bytes()).hexdigest()
    encoded = json.dumps(report, indent=2)
    if args.output:
        with args.output.open('x', encoding='utf-8') as output:
            print(encoded, file=output)
    else:
        print(encoded)

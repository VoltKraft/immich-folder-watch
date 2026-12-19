"""Check both directions of a live album rename with a dormant mapping at the second target."""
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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from large_album_rename import AFTER, BEFORE, RenamePeer, identity, rename_owned
from reserved_album import albums, settings
from upload_new_stop import monitoring, stop, wait_report


EARLY = 'early-holiday'
STALE = 'stale-moved'
RECOVERED = 'Recovered'
CONFLICT = 'renamed mapping destination is already occupied'


class Peer(RenamePeer):
    """Allow one live rename of the album created by this worker."""

    def do_PATCH(self):
        body = json.loads(self.body())
        self.server.mutations.append([self.command, self.path, body])
        if (self.headers.get('x-api-key') != albums.download_order.KEY
                or not self.server.owned or self.path != '/api/albums/' + albums.LEFT
                or self.server.albums != {albums.LEFT: BEFORE} or body != {'albumName': self.server.target}):
            return self.reply(409, {})
        self.server.albums[albums.LEFT] = self.server.target
        self.reply(200, {})


def history(database):
    """Include the original IDs, path keys, lease and sync clock in every comparison."""
    with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
        db.execute('BEGIN')
        rows = db.execute('SELECT rowid, * FROM sync_entries ORDER BY rowid').fetchall()
        leases = db.execute('SELECT rowid, * FROM owned_albums').fetchall()
        clock = db.execute('SELECT rowid, * FROM sync_account_status').fetchall()
    by_id = {row[6]: row for row in rows}
    assert len(rows) == len(by_id)
    return by_id, leases, clock


def check_folder(media, title, peer):
    folder = media/title
    assert {p for p in media.iterdir() if p in (media/BEFORE, media/AFTER, media/RECOVERED)} == {folder}
    assert {p for p in folder.iterdir() if p.is_file()} == {folder/'early.jpg', folder/'first.jpg'}, list(folder.iterdir())
    ids = [identity(folder)]
    for asset in (EARLY, albums.FIRST):
        photo = peer.assets[asset]
        path = folder/photo['name']
        assert path.read_bytes() == photo['bytes']
        ids.append(identity(path))
    return ids


def trial(worker, home, peer, case, previous, clean):
    profile, media = home/'profile', home/'mirror'
    media.mkdir()
    peer.owned = case == 'owned'
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'

    def open_profile(path):
        settings(worker, path, media, peer, env)
        return [str(worker), '--profile', str(path)], path/'active/sync-state.db'

    def scan():
        result = subprocess.run([*argv, 'scan'], capture_output=True, env=env, timeout=60, check=True)
        return json.loads(result.stdout)

    def publish_pair(album):
        # The default newest-first order must place the conflict last.
        if album == albums.LEFT and EARLY not in peer.assets:
            peer.assets[EARLY] = dict(albums.photo(album, 'early.jpg', EARLY), created=albums.download_order.day(2025))

    peer.after_listing = publish_pair
    argv, database = open_profile(profile)
    assert scan()['downloaded'] == 2 and peer.originals == [EARLY, albums.FIRST]
    template = history(database)[0][albums.FIRST]
    key = str.upper if template[5] == template[4].upper() else str
    assert Path(template[2]) == media and template[5] == key(str(Path(BEFORE)/'first.jpg'))
    if peer.owned:
        # Derive the account and source keys above. Only a live creation grants the lease.
        (media/BEFORE).rename(home/'seed')
        peer.albums, peer.assets, peer.originals, peer.album_reads = {}, {}, [], 0
        argv, database = open_profile(home/'owned-profile')
    if not clean:
        path = str(Path(AFTER)/'first.jpg')
        stale = list(template[1:])
        stale[3:8] = [path, key(path), STALE, AFTER, 719]
        with closing(sqlite3.connect(database)) as db, db:
            db.execute('INSERT INTO sync_entries VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)', stale)
        dormant = history(database)[0][STALE]
    assert not (media/AFTER).exists() and AFTER not in peer.albums.values()
    mutations = [['POST', '/api/albums', {'albumName': BEFORE}]] if peer.owned else []
    stages = {}
    local_renames = []

    def lease(title):
        return [(key(title), albums.LEFT)] if peer.owned else []

    def trigger(old, new):
        peer.target = new
        if peer.owned:
            local_renames.append(rename_owned(peer, media/old, media/new, [EARLY, albums.FIRST], identities))
        else:
            peer.albums = {albums.LEFT: new}

    def moved(row, title):
        target = str(Path(title)/Path(row[4]).name)
        return (*row[:4], target, key(target), row[6], title, *row[8:])

    def verify(label, folder, title, expected, ownership, changes):
        rows, leases, clock = history(database)
        assert rows == expected and clock == baseline_clock, (label, rows, expected, clock)
        assert leases == ownership, (label, leases, ownership)
        assert peer.albums == {albums.LEFT: title} and peer.mutations == changes, (label, peer.albums, peer.mutations)
        assert peer.originals == [EARLY, albums.FIRST], peer.originals
        assert check_folder(media, folder, peer) == identities
        stages[label].update(folder=folder, title=title, leases=leases,
                             mappings={asset: [row[0], row[4]] for asset, row in rows.items()})

    with monitoring(argv, env) as (proc, reports):
        def settle(label, failed=False):
            # Require further server inventories so queued reports cannot satisfy both refusals.
            reads = peer.album_reads
            report = wait_report(reports, lambda r: peer.album_reads >= reads + 2 and
                                 (r['failed'] if failed else r['unchanged'] == 2 and not r['failed']), timeout=60)
            assert not any(report[k] for k in ('uploaded', 'downloaded', 'pending')), report
            if failed:
                assert report['failed'] == 1 and CONFLICT in report['syncError'], report
            stages[label] = dict(report=report, albumReads=peer.album_reads)

        warm = wait_report(reports, lambda r: peer.album_reads and (peer.owned or r['unchanged'] == 2 or r['failed']))
        assert not warm['failed'], warm
        if peer.owned:
            (media/BEFORE).mkdir()
        settle('before')
        baseline, held, baseline_clock = history(database)
        assert set(baseline) == ({EARLY, albums.FIRST} if clean else {EARLY, albums.FIRST, STALE})
        assert baseline[EARLY][0] < baseline[albums.FIRST][0] and len(baseline_clock) == 1
        for asset in (EARLY, albums.FIRST):
            row = baseline[asset]
            assert row[4] == str(Path(BEFORE)/peer.assets[asset]['name']) and row[10:12] == (1, 0)
            assert row == moved(row, BEFORE)
        if not clean:
            assert baseline[STALE] == dormant
        assert [row[3:] for row in held] == lease(BEFORE), held
        identities = check_folder(media, BEFORE, peer)
        verify('before', BEFORE, BEFORE, baseline, held, mutations)
        settle('stable')
        verify('stable', BEFORE, BEFORE, baseline, held, mutations)

        trigger(BEFORE, AFTER)
        target = AFTER
        if not clean:
            folder, title = (AFTER, BEFORE) if peer.owned else (BEFORE, AFTER)
            expected, ownership = baseline, held
            if previous:
                # The affected package changed the album and first row before reporting the collision.
                folder = title = AFTER
                expected = {**baseline, EARLY: moved(baseline[EARLY], AFTER)}
                ownership = []
                if peer.owned:
                    mutations.append(['PATCH', '/api/albums/' + albums.LEFT, {'albumName': AFTER}])
            for label in ('refused', 'retry'):
                settle(label, failed=True)
                verify(label, folder, title, expected, ownership, mutations)
            if not previous:
                trigger(AFTER, BEFORE)
                settle('reverted')
                verify('reverted', BEFORE, BEFORE, baseline, held, mutations)
                target = RECOVERED
                trigger(BEFORE, target)
        if not previous:
            settle('renamed')
            expected = {asset: row if asset == STALE else moved(row, target) for asset, row in baseline.items()}
            if peer.owned:
                mutations.append(['PATCH', '/api/albums/' + albums.LEFT, {'albumName': target}])
            ownership = history(database)[1]
            assert [row[3:] for row in ownership] == lease(target)
            verify('renamed', target, target, expected, ownership, mutations)
        assert stop(proc) == 0
    assert history(database) == (expected, ownership, baseline_clock)
    if not previous:
        reopened = scan()
        assert reopened['unchanged'] == 2 and not any(reopened[k] for k in ('failed', 'pending', 'uploaded', 'downloaded'))
        stages['reopened'] = dict(report=reopened)
        # A fresh worker retires the previous process's lease.
        verify('reopened', target, target, expected, [], mutations)
    return dict(case=case, previous=previous, clean=clean, stages=stages, identities=identities, localRenames=local_renames,
                originals=peer.originals, mutations=peer.mutations)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--case', choices=('remote', 'owned'), default='remote')
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--previous', action='store_true', help='require the partial rename observed on 635d0c64')
    mode.add_argument('--clean', action='store_true', help='omit the conflicting row and require a successful rename')
    parser.add_argument('--temp-root', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory(dir=args.temp_root) as tmp, albums.running_peer(Peer) as server:
        report = trial(worker, Path(tmp), server, args.case, args.previous, args.clean)
    report['workerSha256'] = hashlib.sha256(worker.read_bytes()).hexdigest()
    encoded = json.dumps(report, indent=2)
    if args.output:
        with args.output.open('x', encoding='utf-8') as output:
            print(encoded, file=output)
    else:
        print(encoded)

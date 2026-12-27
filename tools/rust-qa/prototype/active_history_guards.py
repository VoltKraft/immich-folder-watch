"""Verify second-page conflicts, rejected rows and filter changes in a private named mirror."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import large_active_history as history
import large_sync_inventory as mirror
from upload_new_stop import monitoring, stop, wait_report


COUNT = 513
AMBIGUOUS = 'make local deletion ambiguous'


def scan(session, *, error=None, uploaded=0, downloaded=0):
    """Run one fresh process and require exact transfers and the expected diagnostic."""
    code, report = session.call('scan')
    assert code == report['failed'] == int(error is not None), report
    assert not error or error in str(report['errors']), report
    assert (report['uploaded'], report['downloaded'], report['pending']) == (uploaded, downloaded, 0), report
    return report


def edit_last(database, changes, values):
    with closing(sqlite3.connect(database)) as db, db:
        updated = db.execute('UPDATE sync_entries SET ' + changes + ' WHERE rowid=?', (*values, COUNT))
        assert updated.rowcount == 1


def tombstone(session, peer, media, database, scope):
    """The ID in a hidden PNG tombstone also protects the newly advertised JPEG name."""
    mirror.published(peer)
    edit_last(database, 'asset_id=?, status=1, tombstone_expires_at_utc=?',
              ('remote-id', '2099-01-01T00:00:00.0000000+00:00'))
    held = history.history(database, COUNT, scope)
    remote = media/'remote.jpg'
    refused = [scan(session), scan(session)]
    assert not (peer.originals or peer.uploads or remote.exists())
    assert history.history(database, COUNT, scope) == held
    edit_last(database, 'tombstone_expires_at_utc=?', ('2021-01-01T00:03:00.0000000+00:00',))
    incoming = scan(session, downloaded=1)
    after = history.history(database, COUNT-1, scope)
    selected, = after[1]
    assert (selected[4], selected[6], selected[11]) == ('remote.jpg', 'remote-id', 0)
    restarted = scan(session)
    assert restarted['unchanged'] == 1 and history.history(database, COUNT-1, scope) == after
    assert remote.read_bytes() == mirror.REMOTE and peer.originals == ['remote-id'] and not peer.uploads
    return dict(heldScans=refused, afterExpiry=incoming, restarted=restarted)


def duplicate(session, peer, media, database, scope):
    """Remove a watched JPEG after the worker has observed it alongside a second mapping."""
    local = media/'local.jpg'
    local.write_bytes(mirror.LOCAL)
    scan(session, uploaded=1)
    edit_last(database, 'asset_id=?', ('local-id',))
    before = history.history(database, COUNT, scope)
    selected, = before[1]
    assert selected[4] == 'local.jpg' and selected[6] == 'local-id'
    with monitoring(session.argv, session.env) as (watcher, reports):
        baseline = wait_report(reports, lambda r: r['unchanged'] == 1 or r['failed'], 45)
        assert not baseline['failed'] and local.read_bytes() == mirror.LOCAL
        local.unlink()
        refused = wait_report(reports, lambda r: r['failed'] or peer.delete_attempts, 45)
        assert AMBIGUOUS in str(refused['errors']) and stop(watcher) == 0, refused
    reopened = scan(session, error=AMBIGUOUS)
    assert not local.exists() and peer.uploads == [mirror.LOCAL] and not peer.assets['local-id']['trashed']
    assert not peer.originals
    assert history.history(database, COUNT, scope) == before
    mirror.check_peer(peer)
    return dict(watched=baseline, refused=refused, restarted=reopened)


def malformed(session, peer, media, database, scope):
    """Keep the original timestamp width so only decoding the second page detects the bad month."""
    local, remote = media/'local.jpg', media/'remote.jpg'
    local.write_bytes(mirror.LOCAL)
    mirror.published(peer)
    original = history.history(database, COUNT, scope)
    edit_last(database, 'last_write_time_utc=?', ('2021-13-01T00:00:00.0000000+00:00',))
    broken = history.history(database, COUNT, scope)
    refused = scan(session, error='invalid stored value in last_write_time_utc')
    assert history.history(database, COUNT, scope) == broken
    assert not (peer.uploads or peer.originals or remote.exists())
    assert local.read_bytes() == mirror.LOCAL
    edit_last(database, 'last_write_time_utc=?', ('2021-01-01T00:00:00.0000000+00:00',))
    assert history.history(database, COUNT, scope) == original
    recovery = scan(session, uploaded=1, downloaded=1)
    after = history.history(database, COUNT, scope)
    assert after[0] == original[0] and {r[6] for r in after[1]} == {'local-id', 'remote-id'}
    restarted = scan(session)
    assert restarted['unchanged'] == 2 and history.history(database, COUNT, scope) == after
    assert peer.uploads == [mirror.LOCAL] and peer.originals == ['remote-id']
    assert local.read_bytes() == mirror.LOCAL and remote.read_bytes() == mirror.REMOTE
    mirror.check_peer(peer)
    return dict(refused=refused, recovered=recovery, restarted=restarted)


def receipt(profile, generation, rows):
    """Validate both journal slots and return the current generation's membership records."""
    observed = {}
    for path in profile.glob('album-members-*.pending'):
        data = path.read_bytes()
        number = int.from_bytes(data[40:48], 'big')
        assert data[:8] == b'IFWMEM01' and hashlib.sha256(data[:-32]).digest() == data[-32:]
        assert path.name.endswith(f'-{number%2}.pending') and number not in observed
        observed[number] = data[48:-32]
    assert max(observed) == generation and len(observed[generation]) == rows*120
    return observed[generation]


def extend_history(database):
    """Fill the gap before the seed worker's last PNG, preserving its JPEG receipt and row ID."""
    with closing(sqlite3.connect(database)) as db, db:
        db.execute("""
            WITH RECURSIVE seq(n) AS (VALUES(?) UNION ALL SELECT n+1 FROM seq WHERE n < ?),
            photos AS (SELECT n, printf('extra_%06d.png',n) AS name FROM seq)
            INSERT INTO sync_entries(rowid,account_scope,source_path,source_key,relative_path,relative_path_key,
                asset_id,album_name,file_size,last_write_time_utc,direction,status,last_synchronized_at_utc,
                tombstone_expires_at_utc)
            SELECT n,account_scope,source_path,source_key,name,
                   CASE WHEN relative_path_key=upper(relative_path) THEN upper(name) ELSE name END,
                   printf('4d9090c1-905f-40f2-808a-%012x',n),album_name,file_size,last_write_time_utc,
                   direction,status,last_synchronized_at_utc,NULL
            FROM sync_entries,photos WHERE rowid=1
        """, (COUNT, history.BOUNDARY-1))


def filter_change(session, peer, media, database, scope, worker, large, expect_limit):
    """Use a real prior receipt, optionally from the previous package, across two filter edits."""
    if large:
        edit_last(database, 'rowid=?', (history.BOUNDARY,))
    mirror.published(peer)
    scan(session, downloaded=1)
    original = receipt(session.profile, 1, 1)
    if large:
        extend_history(database)
    count = history.BOUNDARY if large else COUNT
    before = history.history(database, count, scope)
    selected, = before[1]
    assert selected[4] == 'remote.jpg' and selected[6] == 'remote-id'
    remote = media/'remote.jpg'
    identity = remote.stat().st_ino
    session.argv[0] = str(worker)

    def select(extension):
        _, draft = session.call('describe')
        draft['sources'][0]['extensions'] = [extension]
        _, saved = session.call('save', draft)
        assert saved['sources'][0]['extensions'] == [extension]

    select('.jpeg')
    error = 'Album membership history: mapping read exceeds its resource limit' if expect_limit else None
    excluded = scan(session, error=error)
    assert history.history(database, count, scope) == before
    if expect_limit:
        assert receipt(session.profile, 1, 1) == original
    else:
        receipt(session.profile, 2, 0)
    select('.jpg')
    restored = scan(session)
    assert restored['unchanged'] == 1 and history.history(database, count, scope) == before
    assert receipt(session.profile, 1 if expect_limit else 3, 1) == original
    assert remote.stat().st_ino == identity and remote.read_bytes() == mirror.REMOTE
    assert peer.originals == ['remote-id'] and not peer.uploads
    return dict(historyRows=count, historySha256=before[0], excluded=excluded, restored=restored,
                staleReceipt=expect_limit, originalMembershipRestored=True,
                membershipGenerations=[1, 1, 1] if expect_limit else [1, 2, 3])


def trial(worker, home, case, seed, large, expect_limit):
    media = home/'mirror'
    media.mkdir()
    with mirror.receiver() as peer:
        initial = seed if case == filter_change else worker
        session = mirror.Session(initial, home/'profile', media, peer)
        database = session.profile/'active/sync-state.db'
        scope, _ = history.seed_history(initial, home, media, peer, database, COUNT)
        extra = (worker, large, expect_limit) if case == filter_change else ()
        result = case(session, peer, media, database, scope, *extra)
        assert not (peer.creates or peer.renames or peer.removals or peer.trash or peer.delete_attempts)
        return dict(result, deletes=peer.delete_attempts, uploads=len(peer.uploads), originals=peer.originals)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--seed-worker', type=Path, help='create the membership receipt with the previous worker')
    parser.add_argument('--large-filter', action='store_true', help='run only the 100,001-row filter change')
    parser.add_argument('--expect-filter-limit', action='store_true', help='require the stale membership diagnostic')
    parser.add_argument('--temp-root', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if not __debug__ or args.expect_filter_limit and not args.large_filter:
        parser.error('enable assertions and use --expect-filter-limit only with --large-filter')
    worker = args.worker.resolve(strict=True)
    seed = (args.seed_worker or worker).resolve(strict=True)
    cases = [filter_change] if args.large_filter else [tombstone, duplicate, malformed, filter_change]
    result = {}
    for case in cases:
        with tempfile.TemporaryDirectory(dir=args.temp_root) as tmp:
            home = Path(tmp).resolve()
            env = dict(HOME=str(home))
            for key in ('XDG_RUNTIME_DIR', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME'):
                (home/key).mkdir(mode=0o700)
                env[key] = str(home/key)
            with patch.dict(os.environ, env):
                result[case.__name__] = trial(worker, home, case, seed, args.large_filter, args.expect_filter_limit)
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(dict(workerSha256=mirror.sha(worker.read_bytes()), seedSha256=mirror.sha(seed.read_bytes()),
                       excludedRows=history.BOUNDARY if args.large_filter else COUNT,
                       results=result), stream, indent=2)
        stream.write('\n')

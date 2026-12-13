"""Reopen a large, populated .NET v1 history and replace one expired album mapping."""
import argparse
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import socket
import sqlite3
import stat
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import imported_tombstone as fixture


COUNT = 320_000
HISTORY = hashlib.sha256(b'http://127.0.0.1:9/api\nsynthetic-retired-account').hexdigest()
SCHEMA = 'f75665855238aabbfb63bcd38f82c0287afc0e3d4675ae58bbfbbc87fb01938b'
EXPIRY = '2021-01-01T00:02:00.0000000+00:00'
DATABASE = 'sync-state.db'


def populate(db, schema, entry, account):
    """Keep the original C# catalog and replace its example records with two synthetic accounts."""
    assert fixture.digest(schema) == SCHEMA
    db.executescript(schema.read_text(encoding='utf-8'))
    assert db.execute('PRAGMA user_version').fetchone() == (1,)
    source = '/tmp/retired/Photos/Archive of uploaded originals/Family camera library'
    with db:
        for table in ('owned_albums', 'sync_timestamp_repairs', 'sync_entries', 'sync_account_status'):
            db.execute('DELETE FROM ' + table)
        db.execute("""
            WITH RECURSIVE sequence(n) AS (VALUES(1) UNION ALL SELECT n+1 FROM sequence WHERE n < ?),
            photos AS (
                SELECT n, 1420070400 + 420*n AS captured,
                       strftime('Camera roll %Y-%m', 1420070400 + 420*n, 'unixepoch') AS album
                FROM sequence
            ), names AS (
                SELECT *, album || strftime('/%Y-%m-%d/IMG_%Y%m%d_%H%M%S',captured,'unixepoch')
                                || printf('_%06d.jpg', n) AS relative
                FROM photos
            )
            INSERT INTO sync_entries
            SELECT ?, ?, ?, relative, relative, printf('6ad66723-f5af-4f34-963c-%012x',n), album,
                   1048576 + (n*7919 % 8388608),
                   strftime('%Y-%m-%dT%H:%M:%S.0000000+00:00',captured,'unixepoch'), n%2, 0,
                   strftime('%Y-%m-%dT%H:%M:%S.0000000+00:00',captured+60,'unixepoch'), NULL
            FROM names
        """, (COUNT, HISTORY, source, source))
        db.execute('INSERT INTO sync_account_status SELECT ?, max(last_synchronized_at_utc) FROM sync_entries',
                   (HISTORY,))
        db.execute('INSERT INTO sync_entries VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)', entry)
        db.execute('INSERT INTO sync_account_status VALUES (?,?)', account)
    # Exclude indexes, free space, SQLite headers, even the numeric columns from the lower bound.
    size, = db.execute("""
        SELECT sum(length(CAST(account_scope || source_path || source_key || relative_path ||
                   relative_path_key || asset_id || album_name || last_write_time_utc ||
                   last_synchronized_at_utc AS BLOB))) FROM sync_entries WHERE account_scope=?
    """, (HISTORY,)).fetchone()
    assert size > 128 * 1024**2 and db.execute('PRAGMA freelist_count').fetchone() == (0,)
    return size


def read_history(database, scope):
    """Read only a disposable copy. Hash all historical fields and row IDs in row order."""
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
        fixture.copy_database(database, Path(tmp))
        with closing(sqlite3.connect((Path(tmp)/database.name).as_uri() + '?mode=ro', uri=True)) as db:
            assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
            assert db.execute('PRAGMA user_version').fetchone() == (1,)
            digest = hashlib.sha256()
            rows = db.execute('SELECT rowid,* FROM sync_entries ORDER BY rowid')
            for number in range(1, COUNT+1):
                row = next(rows)
                assert row[:2] == (number, HISTORY)
                digest.update((repr(row) + '\n').encode('utf-8'))
            current, = rows
            assert current[1] == scope
            retired, active = db.execute('SELECT rowid,* FROM sync_account_status ORDER BY rowid')
            assert retired[1] == HISTORY and active[1] == scope
            digest.update(repr(retired).encode('utf-8'))
            for table in ('owned_albums', 'sync_timestamp_repairs'):
                assert db.execute('SELECT count(*) FROM ' + table).fetchone() == (0,)
            return digest.hexdigest(), current, active


def identity(path):
    info = path.lstat()
    assert stat.S_ISREG(info.st_mode) and info.st_nlink == 1
    return info.st_dev, info.st_ino, info.st_ctime_ns, fixture.digest(path)


def seal(profile, profile_id, record, revision, size):
    marker = profile/fixture.CHECKPOINT
    receipt = json.loads(marker.read_bytes())
    seq = receipt['sequence']
    assert receipt == dict(profile=profile_id, sequence=seq, reserved=True, donor=record['sourceGeneration'])
    folder = profile/'backups'/f'ifw-backup-{seq:016x}'
    config, snapshot, manifest = (folder/name for name in ('config.yaml', 'snapshot.db', 'recovery.manifest'))
    assert stat.S_ISDIR(folder.lstat().st_mode) and set(folder.iterdir()) == {config, snapshot, manifest}
    ids = [identity(p) for p in (marker, config, snapshot, manifest)]
    assert ids[1][-1] == revision and snapshot.stat().st_size == size
    assert not any(folder.glob('snapshot.db-*'))
    header = b'IFWREC01' + seq.to_bytes(8, 'big') + bytes.fromhex(profile_id) + bytes([1, 7, 0, 0])
    for path, key in ((config, ids[1]), (snapshot, ids[2])):
        header += path.stat().st_size.to_bytes(8, 'big') + bytes.fromhex(key[-1])
    assert manifest.read_bytes() == header
    return snapshot, ids, dict(sequence=seq, snapshotSha256=ids[2][-1], manifestSha256=ids[3][-1])


def trial(home, worker, schema, peer):
    env = fixture.private_environment(home)

    def call(*args, draft=None):
        run = subprocess.run([worker, *args], env=env, capture_output=True, timeout=150,
                             input=json.dumps(draft).encode() if draft else b'')
        assert run.returncode == 0, (args[0], run.returncode)
        return json.loads(run.stdout)

    media, seed = home/'media', home/'seed'
    media.mkdir()
    initial = ('--profile', seed)
    settings = call(*initial, 'describe')
    url = f'http://127.0.0.1:{peer.server_port}/api'
    scope = hashlib.sha256((url + '\n' + fixture.flow.KEY).encode()).hexdigest()
    settings.update(serverUrl=url, allowInsecureHttp=True, apiKey=fixture.flow.KEY, batchIntervalSeconds=1,
                    localization=dict(settings['localization'], language='en'),
                    sources=[dict(mode='sync', path=str(media), albumName='Summer', extensions=['.jpg'])])
    call(*initial, 'save', draft=settings)
    assert call(*initial, 'scan')['downloaded'] == 1
    photo = media/fixture.NAME
    assert photo.read_bytes() == fixture.flow.EXISTING and not peer.uploads
    with closing(sqlite3.connect((seed/'active'/DATABASE).as_uri()+'?mode=ro', uri=True)) as db:
        entry, = db.execute('SELECT * FROM sync_entries')
        account, = db.execute('SELECT * FROM sync_account_status')
        assert entry[0] == account[0] == scope and entry[5] == 'remote-id'

    donor = home/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    donor.mkdir(parents=True)
    shutil.copyfile(seed/'active/config.yaml', donor/'config.yaml')
    source = home/DATABASE
    with closing(sqlite3.connect(source)) as db:
        payload = populate(db, schema, entry, account)
        assert db.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',)
        db.execute('PRAGMA wal_autocheckpoint=0')
        db.execute('PRAGMA synchronous=FULL')
        with db:
            assert db.execute('UPDATE sync_entries SET status=1, last_synchronized_at_utc=?, '
                              'tombstone_expires_at_utc=? WHERE account_scope=?',
                              (fixture.MARKED, EXPIRY, scope)).rowcount == 1
            assert db.execute('UPDATE sync_account_status SET last_successful_sync_utc=? WHERE account_scope=?',
                              (fixture.MARKED, scope)).rowcount == 1
        fixture.copy_database(source, donor)
    files = {path: identity(path) for path in donor.iterdir()}
    assert set(p.name for p in files) == {'config.yaml', DATABASE, DATABASE+'-wal', DATABASE+'-shm'}
    with closing(sqlite3.connect((donor/DATABASE).as_uri()+'?immutable=1', uri=True)) as main:
        assert main.execute('SELECT * FROM sync_entries WHERE account_scope=?', (scope,)).fetchall() == [entry]
        assert main.execute('SELECT * FROM sync_account_status WHERE account_scope=?', (scope,)).fetchall() == [account]
    original = read_history(donor/DATABASE, scope)
    assert original[1] == (COUNT+1, *entry[:10], 1, fixture.MARKED, EXPIRY)
    assert original[2][-1] == fixture.MARKED
    former = home/'former.jpg'
    photo.rename(former)
    photo.write_bytes(fixture.flow.NEW)
    files.update({p: identity(p) for p in (former, photo)})
    peer.assets['remote-id']['trashed'] = True
    offer = call('select-profile', '--offer-import')['importOffer']
    profile = Path(offer['destination'])
    result = call('--profile', profile, 'import-legacy', donor, '--expect-offer', offer['token'])
    record = result['importedProfile']
    assert not result['alreadyImported'] and record['configSha256'] == fixture.digest(donor/'config.yaml')
    registry = home/'.local/share/immich-folder-watch-imports'
    claim = registry/'installed-profile-v1.json'
    for receipt in (claim, registry/'first-import-v1.json', profile/'legacy-import.json'):
        assert json.loads(receipt.read_bytes()) == record
        files[receipt] = identity(receipt)
    assert files[claim][-1] == result['selection']
    active = profile/'active'
    database = active/DATABASE
    staged = record['stagedDatabase']
    assert set(staged) == {DATABASE} and set(active.glob(DATABASE+'*')) == {database}
    size = database.stat().st_size
    assert size == source.stat().st_size and fixture.digest(database) == staged[DATABASE]['sha256']
    draft = call('describe')
    assert draft['revision'] == record['configSha256'] and not any((profile/'backups').iterdir())
    draft['localization']['language'] = 'de'
    revision = call('save', draft=draft)['revision']
    assert revision != draft['revision'] and fixture.digest(database) == staged[DATABASE]['sha256']
    assert read_history(database, scope) == original

    scans = []
    for attempt in range(2):
        report = call('scan')
        assert not any(report[k] for k in ('failed', 'pending', 'downloaded'))
        assert report['uploaded'] == 1-attempt and report['unchanged'] == attempt
        assert peer.uploads == [fixture.flow.NEW] and peer.originals == ['remote-id']
        assert peer.assets['local-id']['album'] == fixture.flow.COLLECTION and peer.assets['remote-id']['trashed']
        assert not (peer.trash or peer.creates or peer.renames or peer.removals)
        assert set(donor.iterdir()) == {p for p in files if p.parent == donor}
        assert all(identity(p) == evidence for p, evidence in files.items())
        assert fixture.digest(active/'config.yaml') == revision
        current = read_history(database, scope)
        history, row, clock = current
        assert history == original[0] and row[:6] == original[1][:6] and clock[:2] == original[2][:2]
        assert row[6:9] == ('local-id', 'Summer', len(fixture.flow.NEW))
        assert row[10:12] == (0, 0) and row[13] is None and row[12] > fixture.MARKED
        assert clock[-1] == report['lastSuccessfulSync'] == row[12]
        backup = seal(profile, draft['profileId'], record, revision, size)
        if attempt:
            assert backup == first_backup and current == first
        else:
            assert read_history(backup[0], scope) == original
            first_backup, first = backup, current
        scans.append({key: report[key] for key in ('uploaded', 'unchanged', 'failed', 'lastSuccessfulSync')})
    return dict(historicalRows=COUNT, historicalTextBytes=payload, databaseBytes=size,
                historicalRowsAndIdsSha256=history, historyAccountClockPreserved=True,
                donorWalBytes=(donor/(DATABASE+'-wal')).stat().st_size, donorPreserved=True,
                receiptSha256=files[claim][-1], stagedSha256=staged[DATABASE]['sha256'], configSha256=revision,
                initialSeal=backup[2], initialRowsAndIdsMatched=True, identitiesPreserved=True,
                importedRowId=original[1][0], uploadedRowId=row[0], synchronizedAt=row[12],
                uploadedBodies=len(peer.uploads), scans=scans)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('schema', type=Path, help='Pinned legacy/linux/sqlite/sensitive.sql fixture')
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Require a private loopback-only namespace and enabled assertions.')
    worker = args.worker.resolve(strict=True)
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp, fixture.album_peer() as peer:
        evidence = trial(Path(tmp), worker, args.schema.resolve(strict=True), peer)
    print(json.dumps(dict(workerSha256=fixture.digest(worker), schemaSha256=SCHEMA, **evidence), indent=2))


if __name__ == '__main__':
    main()

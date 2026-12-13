"""Reopen an expired .NET-shaped album tombstone with and without a pre-scan settings save."""
import argparse
from contextlib import closing, contextmanager
import hashlib
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import shutil
import socket
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
from first_claim import private_environment, snapshot
import sync_flow as flow


NAME = 'remote.jpg'
MARKED = '2021-01-01T00:00:00.0000000+00:00'
HOLD = 'a previous removal left the filename occupied'
CHECKPOINT = 'import-mapping-checkpoint-v1.json'


@contextmanager
def album_peer():
    with ThreadingHTTPServer(('127.0.0.1', 0), flow.Peer) as peer:
        peer.albums = {flow.COLLECTION: 'Summer'}
        peer.assets = {'remote-id': dict(name=NAME, bytes=flow.EXISTING, album=flow.COLLECTION, trashed=False)}
        peer.broken = False
        peer.creates, peer.renames, peer.removals, peer.originals = [], [], [], []
        peer.trash, peer.details, peer.uploads = [], [], []
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            yield peer
        finally:
            peer.shutdown()
            thread.join(timeout=5)
            assert not thread.is_alive()


def copy_database(path, destination, *, main_only=False):
    for suffix in ('',) if main_only else ('', '-wal', '-shm'):
        source = path.with_name(path.name + suffix)
        if not suffix or source.exists():
            shutil.copyfile(source, destination/source.name)


def mapping(path, *, main_only=False):
    # Even read-only SQLite can create sidecars. Keep the next worker's input untouched.
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
        copy_database(path, Path(tmp), main_only=main_only)
        with closing(sqlite3.connect((Path(tmp)/path.name).as_uri() + '?mode=ro', uri=True)) as db:
            assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
            row, = db.execute('SELECT relative_path, asset_id, album_name, status, tombstone_expires_at_utc, '
                              'last_synchronized_at_utc FROM sync_entries')
            clock, = db.execute('SELECT last_successful_sync_utc FROM sync_account_status')
            return row, clock[0]


def database_family(directory):
    return {p.name: dict(size=p.stat().st_size, sha256=digest(p))
            for p in sorted(directory.glob('sync-state.db*'))}


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def stopped_history(path):
    """Compare every column and row ID in the closed, standalone donor and its first backup."""
    assert not any(path.parent.glob(path.name + '-*'))
    return history_rows(path, '?mode=ro&immutable=1')


def history_rows(path, options):
    with closing(sqlite3.connect(path.as_uri() + options, uri=True)) as db:
        assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]
        return tuple(db.execute('SELECT rowid,* FROM ' + table).fetchall()
                     for table in ('sync_entries', 'sync_account_status'))


def current_history(path):
    """Startup may create new WAL sidecars. Inspect only a disposable copy of the complete family."""
    with tempfile.TemporaryDirectory(dir='/tmp') as tmp:
        copy_database(path, Path(tmp))
        return history_rows(Path(tmp)/path.name, '?mode=ro')


def initial_seal(profile, profile_id, donor, config_hash, history, size):
    """Bind the reservation to its first sealed directory and retain identities across both scans."""
    marker = profile/CHECKPOINT
    record = json.loads(marker.read_bytes())
    sequence = record['sequence']
    assert type(sequence) is int and record == dict(profile=profile_id, sequence=sequence, reserved=True, donor=donor)
    folder = profile/'backups'/f'ifw-backup-{sequence:016x}'
    settings, database, seal = (folder/name for name in ('config.yaml', 'snapshot.db', 'recovery.manifest'))
    assert stat.S_ISDIR(folder.lstat().st_mode) and set(folder.iterdir()) == {settings, database, seal}
    identities = []
    for path in (folder, marker, settings, database, seal):
        info = path.lstat()
        if path != folder:
            assert stat.S_ISREG(info.st_mode) and info.st_nlink == 1
        identities.append((info.st_dev, info.st_ino, info.st_ctime_ns))
    assert database.stat().st_size == size and digest(settings) == config_hash
    database_hash = digest(database)
    header = b'IFWREC01' + sequence.to_bytes(8, 'big') + bytes.fromhex(profile_id) + bytes([1, 7, 0, 0])
    for path, checksum in ((settings, config_hash), (database, database_hash)):
        header += path.stat().st_size.to_bytes(8, 'big') + bytes.fromhex(checksum)
    assert seal.read_bytes() == header and stopped_history(database) == history
    return identities, dict(sequence=sequence, manifestSha256=digest(seal), snapshotBytes=size,
                            snapshotSha256=database_hash, configSha256=config_hash, originalRowsMatched=True)


def pad_database(db):
    """Keep the original schema and rows while exercising a large SQLite freelist."""
    assert db.execute('PRAGMA auto_vacuum').fetchone() == (0,)
    catalog = 'SELECT name,sql FROM sqlite_master ORDER BY name'
    original = db.execute(catalog).fetchall()
    with db:
        db.execute('CREATE TABLE ifw_synthetic_pad(x BLOB)')
        db.execute('INSERT INTO ifw_synthetic_pad VALUES(zeroblob(134217728))')
    with db:
        db.execute('DROP TABLE ifw_synthetic_pad')
    assert db.execute(catalog).fetchall() == original
    assert db.execute('PRAGMA integrity_check').fetchall() == [('ok',)]


def trial(home, worker, peer, *, save, extra_tick, control, intervention, interrupt=None, after_scan=None, wal=False,
          large=False, after_scans=None, restore_original=None):
    env = private_environment(home)
    seed, media = home/'seed', home/'media'
    media.mkdir(mode=0o700)
    donor = home/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
    donor.mkdir(mode=0o700, parents=True)

    def call(*args, draft=None, refused=False):
        run = subprocess.run([worker, *args], env=env, capture_output=True, timeout=40,
                             input=json.dumps(draft).encode() if draft is not None else b'')
        assert run.returncode == int(refused), (save, extra_tick, args[-1], run.returncode)
        if refused:
            assert 'pending or failed files' in json.loads(run.stderr)['error']
        return json.loads(run.stdout)

    # Generate the account key, mapping and schema with the ordinary worker.
    initial = ('--profile', seed)
    draft = call(*initial, 'describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True,
                 apiKey=flow.KEY, batchIntervalSeconds=1, localization=dict(draft['localization'], language='en'),
                 sources=[dict(mode='sync', path=str(media), albumName='Summer', extensions=['.jpg'])])
    call(*initial, 'save', draft=draft)
    initial_scan = call(*initial, 'scan')
    assert initial_scan['downloaded'] == 1 and not initial_scan['failed']
    original = media/NAME
    assert original.read_bytes() == flow.EXISTING and peer.originals == ['remote-id'] and not peer.uploads

    # Model the two UtcNow samples in the shipping worker without waiting for wall time.
    expires = f'2021-01-01T00:02:00.000000{int(extra_tick)}+00:00'
    shutil.copyfile(seed/'active/config.yaml', donor/'config.yaml')
    source = (home if wal else donor)/'sync-state.db'
    with closing(sqlite3.connect((seed/'active/sync-state.db').as_uri() + '?mode=ro', uri=True)) as db:
        with closing(sqlite3.connect(source)) as copy:
            db.backup(copy)
            assert copy.execute('PRAGMA journal_mode=DELETE').fetchone() == ('delete',)
            if large:
                pad_database(copy)
                assert source.stat().st_size >= 128 * 1024**2
            if wal:
                assert copy.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',)
                assert copy.execute('PRAGMA wal_autocheckpoint=0').fetchone() == (0,)
                copy.execute('PRAGMA synchronous=FULL')
            with copy:
                updated = copy.execute('UPDATE sync_entries SET status=1, last_synchronized_at_utc=?, '
                                       'tombstone_expires_at_utc=? WHERE relative_path=? AND asset_id=?',
                                       (MARKED, expires, NAME, 'remote-id'))
                assert updated.rowcount == 1
                assert copy.execute('UPDATE sync_account_status SET last_successful_sync_utc=?', (MARKED,)).rowcount == 1
            if wal:
                # Freeze a committed family while the only connection is idle, before close checkpoints it.
                copy_database(source, donor)
    old = mapping(donor/'sync-state.db')
    assert old == ((NAME, 'remote-id', 'Summer', 1, expires, MARKED), MARKED)
    evidence = {'databaseBytes': source.stat().st_size} if large else {}
    if wal:
        main, clock = mapping(donor/'sync-state.db', main_only=True)
        assert main[:5] == (NAME, 'remote-id', 'Summer', 0, None) and clock > MARKED
        family = database_family(donor)
        assert set(family) == {'sync-state.db', 'sync-state.db-wal', 'sync-state.db-shm'}
        assert family['sync-state.db-wal']['size'] > 32 and family['sync-state.db-shm']['size'] >= 96
        evidence['walImport'] = dict(donor=family, mainStatus=main[3], mainClock=clock,
                                     committedStatus=old[0][3], committedClock=old[1])
    original.rename(home/'former.jpg')
    original.write_bytes(flow.NEW)
    peer.assets['remote-id']['trashed'] = True
    files, donor_files = snapshot(media), snapshot(donor)
    offer = call('select-profile', '--offer-import')['importOffer']
    profile = Path(offer['destination'])
    result = call('--profile', profile, 'import-legacy', donor, '--expect-offer', offer['token'])
    assert not result['alreadyImported']
    active = profile/'active'
    database = active/'sync-state.db'
    staged = result['importedProfile']['stagedDatabase']
    if wal:
        copied = database_family(active)
        assert set(copied) == set(staged) == {'sync-state.db'}, copied
        assert copied['sync-state.db'] != family['sync-state.db']
        assert mapping(database, main_only=True) == old
        evidence['walImport']['staged'] = copied
    draft = call('describe')
    assert draft['localization']['language'] == 'en' and not any((profile/'backups').iterdir())
    if save:
        draft['localization']['language'] = 'de'
        saved = call('save', draft=draft)
        assert saved['revision'] != draft['revision'] and saved['localization']['language'] == 'de'
        assert any((profile/'backups').iterdir())
    # The settings transaction must leave the entire staged DB family untouched.
    assert set(staged) == {p.name for p in active.glob('sync-state.db*')}
    for name, info in staged.items():
        assert digest(active/name) == info['sha256']
    if large:
        # With WAL, closing the seed connection has checkpointed the reference
        # copy. The imported profile must contain the same rows and row IDs
        # even though its frozen donor still needs the two sidecars.
        assert database.stat().st_size == evidence['databaseBytes']
        history = stopped_history(source)
        assert stopped_history(database) == history
        config_hash = digest(active/'config.yaml')
        assert result['importedProfile']['configSha256'] == digest(donor/'config.yaml')
        assert config_hash == (saved if save else draft)['revision']

    if intervention == 'replaced':
        former = home/'before.db'
        database.rename(former)
        shutil.copyfile(former, database)
        assert not former.samefile(database) and digest(former) == digest(database)
    elif intervention == 'directory':
        (profile/'backups'/('settings-' + '0'*64 + '.yaml')).mkdir()
    elif intervention == 'unknown':
        (profile/'backups'/'unrecognized.json').write_bytes(b'{}')
    if interrupt is not None:
        assert not (save or extra_tick) and intervention in (None, 'after-reservation')
        interrupt(worker, env, profile, draft['profileId'], result['importedProfile'], peer, old)
        assert snapshot(media) == files and snapshot(donor) == donor_files
    missing_provenance = control and not large and (save or interrupt is not None)
    blocked = bool(intervention) or ((missing_provenance or (large and control)) and not extra_tick)
    summaries = []
    for attempt in range(2):
        report = call('scan', refused=blocked)
        assert not report['downloaded'] and not report['pending']
        summaries.append({key: report[key] for key in ('uploaded', 'unchanged', 'failed')})
        row, clock = mapping(database)
        if blocked:
            assert report['failed'] and any(HOLD in error for error in report['errors'])
            assert report['uploaded'] == 0 and not peer.uploads and (row, clock) == old
        else:
            assert not report['failed'] and report['uploaded'] == 1 - attempt
            assert peer.uploads == [flow.NEW] and peer.assets['local-id']['album'] == flow.COLLECTION
            assert row[:5] == (NAME, 'local-id', 'Summer', 0, None) and clock > MARKED
            if attempt:
                assert report['unchanged'] == 1 and (row, clock) == first
        first = (row, clock)
        assert snapshot(media) == files and snapshot(donor) == donor_files
        assert peer.assets['remote-id']['trashed'] and peer.originals == ['remote-id']
        assert not (peer.trash or peer.creates or peer.renames or peer.removals)
        if large:
            assert digest(active/'config.yaml') == config_hash
            if intervention == 'replaced':
                assert not (profile/CHECKPOINT).exists()
            elif intervention == 'after-reservation':
                # The interrupted generation is absent or unsealed. The interruption
                # observer checks the original reservation and any retained pair.
                assert blocked and interrupt is not None and (profile/CHECKPOINT).is_file()
                assert current_history(database) == history
            else:
                sealed = initial_seal(profile, draft['profileId'], result['importedProfile']['sourceGeneration'],
                                      config_hash, history, evidence['databaseBytes'])
                if attempt:
                    assert sealed == first_seal
                    evidence['initialSeal'] = dict(sealed[1], identitiesPreserved=True)
                else:
                    first_seal = sealed
        if after_scan is not None:
            after_scan()
    checkpoint = (profile/CHECKPOINT).is_file()
    assert checkpoint == (intervention in (None, 'after-reservation') and not missing_provenance)
    if restore_original is not None:
        assert large and wal and blocked and intervention == 'after-reservation'
        evidence['restoredOriginal'] = restore_original(call)
        assert current_history(database) == history and digest(active/'config.yaml') == config_hash
        assert snapshot(media) == files and snapshot(donor) == donor_files
        assert not peer.uploads and peer.originals == ['remote-id'] and peer.assets['remote-id']['trashed']
        assert not (peer.trash or peer.creates or peer.renames or peer.removals)
    if after_scans is not None:
        assert not blocked
        evidence['shippingReturn'] = after_scans(call, profile, media, saved if save else draft, clock)
        assert snapshot(media) == files and snapshot(donor) == donor_files
        assert peer.uploads == [flow.NEW] and peer.originals == ['remote-id']
        assert peer.assets['remote-id']['trashed'] and peer.assets['local-id']['album'] == flow.COLLECTION
        assert not (peer.trash or peer.creates or peer.renames or peer.removals)
    return dict(preScanSave=save, lifetimeTicks=1200000000 + int(extra_tick), scans=summaries,
                heldAsInterruptedRemoval=blocked, uploadedBodies=len(peer.uploads),
                initialMappingCheckpoint=checkpoint, intervention=intervention,
                donorPreserved=True, replacementPreserved=True, databaseBytesMatchedBeforeScan=True, **evidence)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('--control', action='store_true', help='require refusal only for an exact 120 s mark after save')
    parser.add_argument('--large', action='store_true',
                        help='Use a donor larger than the history cache. With --control expect exact marks to stall.')
    parser.add_argument('--wal', action='store_true',
                        help='Keep the committed tombstone and account time in the donor WAL until import.')
    args = parser.parse_args()
    if not __debug__ or {name for _, name in socket.if_nameindex()} != {'lo'}:
        parser.error('Use a private loopback-only namespace and keep Python assertions enabled.')
    worker = args.worker.resolve(strict=True)
    result = dict(workerSha256=digest(worker), control=args.control)
    if args.wal:
        result['wal'] = True
    cases = ('noSave', 'oneTickLater', 'exact', 'replaced', 'directory', 'unknown')
    if args.large:
        cases = ('noSave', 'oneTickLater', 'exact', 'replaced')
    for label in cases:
        with tempfile.TemporaryDirectory(dir='/tmp') as tmp, album_peer() as peer:
            result[label] = trial(Path(tmp), worker, peer, save=label != 'noSave' and not (args.large and label == 'oneTickLater'),
                                  extra_tick=label == 'oneTickLater', large=args.large, wal=args.wal,
                                  control=args.control, intervention=label if label in ('replaced', 'directory', 'unknown') else None)
    print(json.dumps(result, indent=2))

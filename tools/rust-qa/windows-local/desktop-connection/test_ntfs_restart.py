"""Exercise restart evidence and refusal paths without a guest or application profile."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import ntfs_restart as restart


WORKER = 'a'*64


def evidence(*, worker=WORKER, large=False, wal=False):
    first = restart.EPOCH + 1_000_000_000_000
    pair = dict(directory=[2, 45], files={n: [2, 49, 2, 45056, 'b'*64] for n in restart.NAMES})
    scans = [dict(uploaded=int(i == 0), unchanged=int(i != 0), lastSequence=first+offset, checkpoint=i in (1, 3))
             for i, offset in enumerate((0, 2, 3, 5, 6))]
    report = dict(workerSha256=worker, syntheticReservation=True, firstSequence=first,
                  finishedTicks=first-restart.HOUR+123456, originalPair=pair, retainedPair=pair,
                  scans=scans, accountClock='2026-12-13T04:05:06.0000000+00:00',
                  fixturesRemoved=True, donorPreserved=True, historyPreserved=True,
                  uploads=[hashlib.sha256(restart.PHOTO).hexdigest()], seals=[str(n)*64 for n in range(7)])
    if large:
        report['largeImport'] = dict(workerSha256=worker, fixturesRemoved=True, donorPreserved=True,
            historyPreserved=True, firstSeal='e'*64, databaseBytes=134397952, snapshotBytes=134397952,
            marked=restart.MARKED, expires=restart.EXPIRES, assetId='local-id', accountClock=report['accountClock'],
            uploads=[hashlib.sha256(restart.REPLACEMENT).hexdigest()],
            scans=[dict(uploaded=1-i, unchanged=i, downloaded=0, failed=0, pending=0) for i in range(2)])
        if wal:
            family = {name: dict(bytes=size, sha256=str(i)*64)
                      for i, (name, size) in enumerate(zip(restart.WAL_FAMILY, (134397952, 8272, 32768)))}
            proof = dict(donor=family, stagedSha256='f'*64, mainStatus=0, mainClock=report['accountClock'],
                         committedStatus=1, committedClock=restart.MARKED)
            report['largeWalImport'] = dict(report['largeImport'], firstSeal='d'*64, wal=proof)
    return json.loads(json.dumps(report))


class RestartTests(unittest.TestCase):
    def test_require_complete_evidence(self):
        restart.verify(evidence(), WORKER)
        for key in evidence():
            data = evidence()
            del data[key]
            with self.subTest(missing=key), self.assertRaises(ValueError):
                restart.verify(data, WORKER)
        for data in (None, [], {'workerSha256': WORKER}, dict(evidence(), scans=[None]*5),
                     dict(evidence(), uploads=['0'*64]), dict(evidence(), historyPreserved=1),
                     dict(evidence(), seals=[None]*7), dict(evidence(), workerSha256='b'*64)):
            with self.assertRaises(ValueError):
                restart.verify(data, WORKER)

    def test_large_import_requires_a_large_seal_and_one_transfer_on_the_same_worker(self):
        restart.verify(evidence(large=True), WORKER, large=True)
        for large in (True, False):
            with self.assertRaisesRegex(ValueError, 'large-import evidence'):
                restart.verify(evidence(large=not large), WORKER, large=large)
        for mutate in (lambda r: r.update(databaseBytes=restart.HISTORY_BYTES),
                       lambda r: r.update(snapshotBytes=45056),
                       lambda r: r.update(firstSeal='1'*64),
                       lambda r: r.update(workerSha256='f'*64),
                       lambda r: r.update(expires='2021-01-01T00:02:00.0000001+00:00'),
                       lambda r: r.update(accountClock=r['marked']),
                       lambda r: r.update(assetId='remote-id'),
                       lambda r: r.update(uploads=[hashlib.sha256(restart.PHOTO).hexdigest()]),
                       lambda r: r.update(uploads=r['uploads']*2),
                       lambda r: r.update(fixturesRemoved=False),
                       lambda r: r.update(historyPreserved=False),
                       lambda r: r.update(donorPreserved=False),
                       lambda r: r['scans'].pop(),
                       lambda r: r['scans'][0].update(uploaded=0, failed=1),
                       lambda r: r['scans'][1].update(uploaded=1),
                       lambda r: r['scans'][1].update(unchanged=True)):
            data = evidence(large=True)
            mutate(data['largeImport'])
            with self.assertRaises(ValueError):
                restart.verify(data, WORKER, large=True)

    def test_wal_requires_a_separate_large_case_and_a_standalone_import(self):
        data = evidence(large=True, wal=True)
        restart.verify(data, WORKER, large=True, wal=True)
        for expected in (True, False):
            with self.assertRaisesRegex(ValueError, 'WAL evidence'):
                restart.verify(evidence(large=True, wal=not expected), WORKER, large=True, wal=expected)
        del data['largeImport']
        with self.assertRaises(ValueError):
            restart.verify(data, WORKER, wal=True)
        for mutate in (lambda c: c.pop('wal'),
                       lambda c: c.update(firstSeal='e'*64),
                       lambda c: c.update(snapshotBytes=c['snapshotBytes']+4096),
                       lambda c: c.update(donorPreserved=False),
                       lambda c: c['scans'][1].update(uploaded=1),
                       lambda c: c['wal'].update(mainStatus=1),
                       lambda c: c['wal'].update(committedStatus=True),
                       lambda c: c['wal'].update(mainClock=restart.MARKED),
                       lambda c: c['wal'].update(committedClock=restart.EXPIRES),
                       lambda c: c['wal'].update(stagedSha256='0'*64),
                       lambda c: c['wal']['donor'].pop('sync-state.db-wal'),
                       lambda c: c['wal']['donor']['sync-state.db-shm'].update(bytes=0),
                       lambda c: c['wal']['donor']['sync-state.db-wal'].update(bytes=32),
                       lambda c: c['wal']['donor']['sync-state.db'].update(sha256='invalid')):
            data = evidence(large=True, wal=True)
            mutate(data['largeWalImport'])
            with self.assertRaises(ValueError):
                restart.verify(data, WORKER, large=True, wal=True)

    def test_wal_freeze_preserves_main_and_compares_every_column_and_row_id(self):
        with tempfile.TemporaryDirectory() as name, patch.object(restart, 'HISTORY_BYTES', 65536):
            area = Path(name).resolve()
            donor, staged = area/'donor', area/'sync-state.db'
            donor.mkdir()
            with closing(sqlite3.connect(staged)) as db:
                db.executescript("""
                    CREATE TABLE sync_entries(relative_path, asset_id, file_size, status, direction, account_scope,
                        source_key, last_synchronized_at_utc, album_name, tombstone_expires_at_utc, extra);
                    CREATE TABLE sync_account_status(account_scope, last_successful_sync_utc);
                    INSERT INTO sync_entries VALUES('remote.jpg', 'remote-id', 7, 0, 1, 'account', 'source',
                        '2026-01-02T03:04:05.0000000+00:00', 'Summer', NULL, 'original');
                    INSERT INTO sync_account_status VALUES('account', '2026-01-02T03:04:05.0000000+00:00');
                """)
                restart._large_donor(db, wal=True)
                restart._freeze_wal(area, donor)
            # Closing the writer checkpointed the reference, leaving the frozen donor unchanged.
            original = restart.inventory(donor, restart.WAL_FAMILY, modified=True)
            def compare():
                return restart._wal_history(area, donor, original, staged, restart.identity(staged))

            before, history, proof = compare()
            self.assertEqual((proof['mainStatus'], proof['committedStatus']), (0, 1))
            self.assertEqual(before[0][0][8:], (restart.MARKED, 'Summer', restart.EXPIRES))
            self.assertEqual(history[1], [(1, 'account', restart.MARKED)])
            for change in ("UPDATE sync_entries SET extra='modified'", 'UPDATE sync_account_status SET rowid=9'):
                with closing(sqlite3.connect(staged)) as db, db:
                    db.execute(change)
                with self.assertRaisesRegex(ValueError, 'committed WAL history'):
                    compare()
                with closing(sqlite3.connect(staged)) as db, db:
                    db.execute("UPDATE sync_entries SET extra='original'")
            shutil.copyfile(donor/staged.name, staged)
            with self.assertRaisesRegex(ValueError, 'committed WAL history'):
                compare()
            self.assertEqual(restart.inventory(donor, restart.WAL_FAMILY, modified=True), original)

    def test_large_import_observes_timestamp_only_change(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)/'remote.jpg'
            path.write_bytes(restart.REPLACEMENT)
            before = restart.identity(path, modified=True)
            original = restart.identity(path)
            info = path.stat()
            os.utime(path, ns=(info.st_atime_ns, info.st_mtime_ns - 2_000_000_000))
            self.assertNotEqual(before, restart.identity(path, modified=True))
            self.assertEqual(original, restart.identity(path))

    def test_refuse_changed_identity_link_count_or_digest(self):
        for component, change in enumerate((7, 42, 3, 1, 'f'*64)):
            data = evidence()
            data['retainedPair']['files']['snapshot.db'][component] = change
            with self.subTest(component=component), self.assertRaises(ValueError):
                restart.verify(data, WORKER)
        data = evidence()
        for pair in ('originalPair', 'retainedPair'):
            for entry in data[pair]['files'].values():
                entry[2] = 3
        with self.assertRaises(ValueError):
            restart.verify(data, WORKER)

    def test_refuse_collisions_duplicate_transfer_and_missing_checkpoints(self):
        for mutate in (lambda r: r['scans'].pop(),
                       lambda r: r['scans'][3].update(uploaded=1),
                       lambda r: r['scans'][1].update(checkpoint=False),
                       lambda r: r['scans'][4].update(lastSequence=r['scans'][3]['lastSequence']),
                       lambda r: r['seals'].__setitem__(3, r['seals'][0]),
                       lambda r: r.update(finishedTicks=r['firstSequence']),
                       lambda r: r.update(uploads=r['uploads']*2)):
            data = evidence()
            mutate(data)
            with self.assertRaises(ValueError):
                restart.verify(data, WORKER)

    def test_no_use_of_existing_directories(self):
        for target in ('donor', 'registry'):
            for large in (False, True):
                with self.subTest(target=target, large=large), tempfile.TemporaryDirectory() as name:
                    root = Path(name)
                    existing = root/target
                    existing.mkdir()
                    (existing/'keep').write_bytes(b'preserve this synthetic file')
                    before = restart.inventory(existing, ['keep'])
                    with patch.object(restart.runpy, 'run_path') as launch, self.assertRaises(FileExistsError):
                        restart._run(root, root/'worker', {}, root/'donor', root/'registry', large=large)
                    launch.assert_not_called()
                    self.assertEqual(restart.inventory(existing, ['keep']), before)
                    self.assertFalse((root/('registry' if target == 'donor' else 'donor')).exists())

    def test_padding_preserves_schema_and_leaves_the_exact_tombstone(self):
        with closing(sqlite3.connect(':memory:')) as db, patch.object(restart, 'HISTORY_BYTES', 65536):
            db.executescript("""
                CREATE TABLE sync_entries(status, last_synchronized_at_utc, tombstone_expires_at_utc,
                                          relative_path, asset_id);
                CREATE TABLE sync_account_status(last_successful_sync_utc);
                INSERT INTO sync_entries VALUES(0, 'old', NULL, 'remote.jpg', 'remote-id');
                INSERT INTO sync_account_status VALUES('old');
            """)
            restart._large_donor(db)
            self.assertGreater(db.execute('PRAGMA freelist_count').fetchone()[0], 0)
            self.assertEqual(db.execute('SELECT * FROM sync_entries').fetchall(),
                             [(1, restart.MARKED, restart.EXPIRES, 'remote.jpg', 'remote-id')])
            self.assertEqual(db.execute('SELECT * FROM sync_account_status').fetchall(), [(restart.MARKED,)])
            self.assertEqual(db.execute('SELECT count(*) FROM sqlite_master').fetchone(), (2,))

    def test_reject_outside_guest(self):
        with patch.object(restart, '_run') as run, self.assertRaises(RuntimeError):
            restart.trial(Path('outside'), Path('worker'), {})
        run.assert_not_called()

    def test_real_links_survive_directory_move_and_third_name_is_detected(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name)/'unfinished'
            folder.mkdir()
            (folder/'snapshot.partial').write_bytes(b'synthetic database')
            os.link(folder/'snapshot.partial', folder/'snapshot.db')
            before = restart.inventory(folder, restart.NAMES, 2)
            moved = folder.rename(folder.with_name('retained'))
            self.assertEqual(restart.inventory(moved, restart.NAMES, 2), before)
            os.link(moved/'snapshot.db', Path(name)/'extra')
            with self.assertRaises(ValueError):
                restart.inventory(moved, restart.NAMES, 2)

    def test_seal_binds_profile_sequence_payload_and_database(self):
        with tempfile.TemporaryDirectory() as name:
            folder = Path(name).resolve()
            config = folder/'config.yaml'
            config.write_bytes(b'fixture')
            database = folder/'snapshot.db'
            with closing(sqlite3.connect(database)) as db:
                db.execute('CREATE TABLE sync_entries(relative_path,asset_id,file_size,status,direction,'
                           'account_scope,source_key,last_synchronized_at_utc)')
                db.execute('CREATE TABLE sync_account_status(account_scope,last_successful_sync_utc)')
            data = b'IFWREC01' + (7).to_bytes(8, 'big') + bytes(32) + b'\1\7\0\0'
            for path in (config, database):
                data += path.stat().st_size.to_bytes(8, 'big') + hashlib.sha256(path.read_bytes()).digest()
            seal = folder/'recovery.manifest'
            seal.write_bytes(data)
            args = (folder, 7, '0'*64, restart.digest(config), ([], []))
            restart.sealed(*args)
            for index in (0, 15, 16, 49, 59, 60, 99, 131):
                seal.write_bytes(data[:index] + bytes([data[index] ^ 1]) + data[index+1:])
                with self.subTest(index=index), self.assertRaises(ValueError):
                    restart.sealed(*args)
            seal.write_bytes(data)
            with self.assertRaises(ValueError):
                restart.sealed(*args[:-1], ([], [('account', 'clock')]))
            config.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                restart.sealed(*args)


if __name__ == '__main__':
    unittest.main()

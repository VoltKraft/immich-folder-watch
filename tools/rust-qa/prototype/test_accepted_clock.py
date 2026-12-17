"""Exercise the Windows clock observer without starting a guest or worker."""
from contextlib import closing, contextmanager
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest import mock

import accepted_clock as trial


class WindowsClockBarrier(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.db = Path(root.name) / 'test.db'
        self.writer = sqlite3.connect(self.db, isolation_level=None, timeout=0)
        self.addCleanup(self.writer.close)
        self.writer.execute('CREATE TABLE sync_account_status(account_scope TEXT, last_successful_sync_utc TEXT)')
        self.writer.execute("INSERT INTO sync_account_status VALUES ('account', '1')")

    def barrier(self):
        platform = mock.patch.object(trial, 'os')
        platform.start().name = 'nt'
        self.addCleanup(platform.stop)
        return trial.mapping_barrier(self.db, '1', 'account')

    def test_preflight_is_read_only_without_busy_wait(self):
        with mock.patch.object(trial.sqlite3, 'connect', wraps=sqlite3.connect) as connect:
            with self.barrier():
                self.assertEqual(connect.call_args.kwargs['timeout'], 0)
                self.assertTrue(connect.call_args.args[0].endswith('?mode=ro'))

    @contextmanager
    def simulated_reservation(self, db, release_reader):
        self.assertEqual(db, self.db)
        # A writer has changed a page but the fixture's shared reader still
        # prevents the commit. Simulate the OS handoff with another connection.
        with self.assertRaises(sqlite3.OperationalError) as caught:
            self.writer.commit()
        self.assertEqual(caught.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
        release_reader()
        self.writer.commit()
        with closing(sqlite3.connect(db, isolation_level=None)) as lock:
            lock.execute('BEGIN IMMEDIATE')
            yield

    def test_writer_cannot_advance_again_until_observation_finishes(self):
        with mock.patch.object(trial, 'ntfs_reservation', self.simulated_reservation):
            with self.barrier() as acquire:
                self.writer.execute('BEGIN IMMEDIATE')
                self.writer.execute("UPDATE sync_account_status SET last_successful_sync_utc='2'")
                acquire()
                with self.assertRaises(sqlite3.OperationalError) as caught:
                    self.writer.execute('BEGIN IMMEDIATE')
                self.assertEqual(caught.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
        self.writer.execute('BEGIN IMMEDIATE')

    def test_an_unrelated_commit_does_not_count(self):
        with mock.patch.object(trial, 'ntfs_reservation', self.simulated_reservation):
            with self.barrier() as acquire:
                self.writer.execute('BEGIN IMMEDIATE')
                self.writer.execute('CREATE TABLE unrelated(n INTEGER)')
                with self.assertRaises(AssertionError):
                    acquire()
        self.writer.execute('BEGIN IMMEDIATE')

    def test_missing_journal_times_out_and_releases_reader(self):
        with self.barrier() as acquire:
            with mock.patch.object(trial.time, 'monotonic', side_effect=[0, 1, 8]):
                with self.assertRaises(TimeoutError):
                    acquire()
        self.writer.execute('BEGIN EXCLUSIVE')

    def test_wal_is_refused_before_releasing_peer(self):
        self.assertEqual(self.writer.execute('PRAGMA journal_mode=wal').fetchone(), ('wal',))
        with self.assertRaises(AssertionError), self.barrier():
            pass

    @unittest.skipUnless(os.name == 'nt', 'requires Windows file locks')
    def test_native_lock_queues_behind_sqlite_and_allows_inspection(self):
        self.writer.execute('BEGIN IMMEDIATE')
        self.writer.execute("UPDATE sync_account_status SET last_successful_sync_utc='2'")
        with trial.ntfs_reservation(self.db, self.writer.commit):
            self.assertEqual(self.writer.execute('SELECT * FROM sync_account_status').fetchall(), [('account', '2')])
            with self.assertRaises(sqlite3.OperationalError) as caught:
                self.writer.execute('BEGIN IMMEDIATE')
            self.assertEqual(caught.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
        self.writer.execute('BEGIN IMMEDIATE')

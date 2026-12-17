"""Exercise the Windows clock observer without starting a guest or worker."""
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

    def test_polling_does_not_use_the_sqlite_busy_wait(self):
        with mock.patch.object(trial.sqlite3, 'connect', wraps=sqlite3.connect) as connect:
            with self.barrier():
                self.assertEqual(connect.call_args.kwargs['timeout'], 0)

    def test_busy_reader_and_writer_see_only_committed_progress(self):
        with self.barrier() as acquire:
            self.writer.execute('BEGIN EXCLUSIVE')
            self.writer.execute("UPDATE sync_account_status SET last_successful_sync_utc='2'")
            ticks = iter(range(8))

            def tick():
                n = next(ticks)
                if n == 2:
                    self.writer.execute('ROLLBACK')
                if n == 3:
                    self.writer.execute("UPDATE sync_account_status SET last_successful_sync_utc='3'")
                    self.writer.execute('BEGIN IMMEDIATE')
                if n == 4:
                    self.writer.execute('ROLLBACK')
                return n

            with mock.patch.object(trial.time, 'monotonic', side_effect=tick):
                acquire()
            self.assertEqual(next(ticks), 5)
            with self.assertRaises(sqlite3.OperationalError) as caught:
                self.writer.execute('BEGIN IMMEDIATE')
            self.assertEqual(caught.exception.sqlite_errorcode, sqlite3.SQLITE_BUSY)
        self.writer.execute('BEGIN IMMEDIATE')

    def test_constant_clock_times_out_without_taking_a_reservation(self):
        with self.barrier() as acquire:
            with mock.patch.object(trial.time, 'monotonic', side_effect=[0, 1, 8]):
                with self.assertRaises(TimeoutError):
                    acquire()
            self.writer.execute('BEGIN IMMEDIATE')

    def test_busy_deadline_and_immediate_schema_error(self):
        with self.barrier() as acquire:
            self.writer.execute('BEGIN EXCLUSIVE')
            with mock.patch.object(trial.time, 'monotonic', side_effect=[0, 1, 8]):
                with self.assertRaises(TimeoutError):
                    acquire()
            self.writer.execute('ROLLBACK')
            self.writer.execute('DROP TABLE sync_account_status')
            with self.assertRaises(sqlite3.OperationalError) as caught:
                acquire()
            self.assertEqual(caught.exception.sqlite_errorcode, sqlite3.SQLITE_ERROR)

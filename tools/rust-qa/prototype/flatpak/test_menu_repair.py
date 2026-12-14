"""Private lifecycle checks without a running GNOME session or a Flatpak installation."""
from copy import deepcopy
import errno
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import Mock, patch

import menu_repair as menu


class GridTests(unittest.TestCase):
    def test_watch_diagnostic_releases_the_descriptor_on_success_and_failure(self):
        for result in (1, -1):
            with self.subTest(result=result), patch.object(menu.ctypes, 'CDLL') as dll, \
                    patch.object(menu.ctypes, 'get_errno', return_value=errno.ENOSPC), \
                    patch.object(menu.os, 'close') as close:
                dll.return_value.inotify_init1.return_value = 57
                dll.return_value.inotify_add_watch.return_value = result
                self.assertEqual(menu.watch_errno(menu.EXPORTED.parent), errno.ENOSPC if result < 0 else 0)
                close.assert_called_once_with(57)

    def test_require_the_independent_build_receipt_and_desktop_file(self):
        pin = dict(ref=menu.REF, bundleBytes=123, commit='a'*64, revision='b'*40, files={menu.ENTRY:'c'*64})
        receipt = json.dumps(pin).encode()
        digest = hashlib.sha256(receipt).hexdigest()
        self.assertEqual(menu.verify_receipt(receipt, digest, 123)['entrySha256'], 'c'*64)
        with self.assertRaises(ValueError):
            menu.verify_receipt(receipt+b' ', digest, 123)
        with self.assertRaises(ValueError):
            menu.verify_receipt(receipt, digest, 124)
        for change in (dict(ref=menu.REF.replace('x86_64', 'aarch64')), dict(revision='a'*8),
                       dict(commit='b'*40), dict(files={menu.ENTRY:'bad'})):
            altered = json.dumps(dict(pin, **change)).encode()
            with self.subTest(change=change), self.assertRaises(ValueError):
                menu.verify_receipt(altered, hashlib.sha256(altered).hexdigest(), 123)

    def test_both_registry_and_grid_must_change(self):
        export = str(menu.EXPORTED)
        before = dict(entries=[], desktop=None, gridMapped=True, icon=False, mapped=False, windows=[], stopped=True)
        after = dict(before, entries=[export], desktop=export, icon=True, mapped=True)
        self.assertTrue(menu.grid_matches(before, False))
        self.assertTrue(menu.grid_matches(after, True))
        for key in ('desktop', 'icon', 'entries', 'mapped'):
            self.assertFalse(menu.grid_matches(dict(before, **{key:after[key]}), False))
            self.assertFalse(menu.grid_matches(dict(after, **{key:before[key]}), True))
        for change in (dict(stopped=False), dict(windows=['Immich Folder Watch']), dict(gridMapped=False)):
            self.assertFalse(menu.grid_matches(dict(before, **change), False))
            self.assertFalse(menu.grid_matches(dict(after, **change), True))
        for entries in ([export, export], ['/other/'+menu.DESKTOP]):
            self.assertFalse(menu.grid_matches(dict(after, entries=entries), True))

    def test_verify_export_checks_both_source_bytes_and_export_identity(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            source, actual = root/'files'/menu.ENTRY, root/'export'/menu.ENTRY
            for path in (source, actual):
                path.parent.mkdir(parents=True)
                path.write_bytes(b'entry')
            exported = root/menu.DESKTOP
            exported.symlink_to(actual)
            pin = dict(entrySha256=menu.sha(source))
            with patch.object(menu, 'EXPORTED', exported):
                menu.verify_export(dict(location=work), pin)
                exported.unlink()
                exported.write_bytes(actual.read_bytes())
                with self.assertRaises(AssertionError):
                    menu.verify_export(dict(location=work), pin)
                exported.unlink()
                exported.symlink_to(actual)
                source.write_bytes(b'new')
                with self.assertRaises(AssertionError):
                    menu.verify_export(dict(location=work), pin)


class RetentionTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.profile = self.root/'profile'
        active = self.profile/'active'
        active.mkdir(parents=True)
        self.config = active/'config.yaml'
        self.config.write_bytes(b'synthetic')
        self.db = active/'sync-state.db'
        self.photo = self.root/'menu.png'
        self.photo.write_bytes(b'photo')
        connection = sqlite3.connect(self.db)
        try:
            connection.executescript("""
                CREATE TABLE sync_entries (relative_path, asset_id, file_size);
                INSERT INTO sync_entries VALUES ('menu.png', 'asset', 5);
                CREATE TABLE sync_account_status (account_scope, last_successful_sync_utc);
                INSERT INTO sync_account_status VALUES ('account', 'clock');
            """)
        finally:
            connection.close()
        self.report = dict(profile=str(self.profile), photo=str(self.photo), shellPid=36, menuObservation='fresh-shell',
                           beforeRepair=menu.snapshot(self.profile, self.photo),
                           databaseBeforeUninstall=menu.sha(self.db))

    def test_reject_duplicate_requests_and_changed_ownership(self):
        transfer = dict(name='menu.png', id='asset', method='POST', status=201,
                        result='created', sha256=menu.sha(self.photo))
        verify = lambda requests: menu.verify_transfer(self.report['beforeRepair'], self.photo, requests)
        self.assertEqual(verify([transfer]), 'asset')
        for change in (dict(method='GET'), dict(id='other'), dict(sha256='other'), dict(status=409)):
            with self.subTest(change=change), self.assertRaises(AssertionError):
                verify([dict(transfer, **change)])
        with self.assertRaises(ValueError):
            verify([transfer, transfer])

    def test_only_live_refresh_in_the_original_shell_gets_credit(self):
        live = dict(self.report, menuObservation='live-refresh', beforeInstall={})
        for report, original in ((self.report, False), (live, True)):
            with self.subTest(mode=report['menuObservation']):
                menu.removed(report, Mock(pid=36 if original else 37))
                self.assertIs(report['liveMenuRefreshVerified'], original)
                with self.assertRaises(AssertionError):
                    menu.removed(report, Mock(pid=37 if original else 36))

    def test_reject_equal_bytes_at_a_new_inode(self):
        menu.removed(deepcopy(self.report), Mock())
        for path in (self.config, self.db, self.photo):
            with self.subTest(path=path):
                original = self.root/'parked'
                path.rename(original)
                path.write_bytes(original.read_bytes())
                with self.assertRaises(AssertionError):
                    menu.removed(deepcopy(self.report), Mock())
                original.replace(path)

    def test_reject_changed_row_clock_or_database_bytes(self):
        for sql in ("UPDATE sync_entries SET rowid=9", "UPDATE sync_account_status SET last_successful_sync_utc='later'",
                    "CREATE TABLE another (extra)"):
            with self.subTest(sql=sql):
                baseline = self.db.read_bytes()
                connection = sqlite3.connect(self.db)
                try:
                    connection.execute(sql)
                    connection.commit()
                finally:
                    connection.close()
                with self.assertRaises(AssertionError):
                    menu.removed(deepcopy(self.report), Mock())
                self.db.write_bytes(baseline)

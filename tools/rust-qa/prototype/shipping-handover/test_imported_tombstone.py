"""Distinguish a preserved first backup from new or inconsistent files at the same name."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import imported_tombstone as fixture


class FirstSeal(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.home = Path(area.name)
        self.profile = '12' * 32
        self.marker = self.home/fixture.CHECKPOINT
        self.marker.write_text(json.dumps(dict(profile=self.profile, sequence=42, donor='first', reserved=True)))
        self.folder = self.home/'backups'/'ifw-backup-000000000000002a'
        self.folder.mkdir(parents=True)
        self.config = self.folder/'config.yaml'
        self.config.write_bytes(b'language: de\n')
        self.db = self.folder/'snapshot.db'
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript("""
                CREATE TABLE sync_entries(asset_id TEXT);
                INSERT INTO sync_entries VALUES ('remote-id');
                CREATE TABLE sync_account_status(clock TEXT);
                INSERT INTO sync_account_status VALUES ('old');
            """)
        self.manifest = self.folder/'recovery.manifest'
        self.args = (self.home, self.profile, 'first', fixture.digest(self.config),
                     fixture.stopped_history(self.db), self.db.stat().st_size)
        self.seal()

    def seal(self):
        self.manifest.write_bytes(struct.pack('>8sQ32s4sQ32sQ32s', b'IFWREC01', 42, bytes.fromhex(self.profile),
                                              b'\x01\x07\0\0', self.config.stat().st_size,
                                              hashlib.sha256(self.config.read_bytes()).digest(),
                                              self.db.stat().st_size, hashlib.sha256(self.db.read_bytes()).digest()))

    def test_equal_bytes_at_new_identity_are_detected(self):
        original = fixture.initial_seal(*self.args)
        self.assertEqual(original, fixture.initial_seal(*self.args))
        former = self.home/'former.db'
        self.db.rename(former)
        shutil.copyfile(former, self.db)
        replacement = fixture.initial_seal(*self.args)
        self.assertEqual(original[1], replacement[1])
        self.assertNotEqual(original[0], replacement[0])

    def test_changed_row_id_under_a_valid_seal_is_refused(self):
        with closing(sqlite3.connect(self.db)) as db:
            db.executescript('UPDATE sync_entries SET rowid=9;')
        self.seal()
        with self.assertRaises(AssertionError):
            fixture.initial_seal(*self.args)

    def test_changed_configuration_under_a_valid_seal_is_refused(self):
        self.config.write_bytes(b'language: en\n')
        self.seal()
        with self.assertRaises(AssertionError):
            fixture.initial_seal(*self.args)

    def test_marker_cannot_replace_manifest_checks(self):
        valid = self.manifest.read_bytes()
        for offset in (15, 16, 49, 59, 60, 99, 100):
            with self.subTest(offset=offset):
                damaged = bytearray(valid)
                damaged[offset] ^= 1
                self.manifest.write_bytes(damaged)
                with self.assertRaises(AssertionError):
                    fixture.initial_seal(*self.args)


if __name__ == '__main__':
    unittest.main()

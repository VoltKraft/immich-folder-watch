"""Host checks for the two generations of synthetic repeat-import evidence."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

from successor_reservation import NAME, ROOT_ONLY, reservation_index, verify_index, verify_reservation


HERE = Path(__file__).resolve().parent
OLD = '8d7729c04309ac289e354e0e0addcf272e35d57ae00373401f6844af2f591b55'
CURRENT = '4' * 64


class Reservation(unittest.TestCase):
    def setUp(self):
        private = tempfile.TemporaryDirectory()
        self.addCleanup(private.cleanup)
        self.root = Path(private.name)
        active = self.root / 'active'
        active.mkdir()
        volume = list(range(8))
        self.prior = dict(destinationId=volume + list(self.root.stat().st_ino.to_bytes(16, 'big')),
                          activeId=volume + list(active.stat().st_ino.to_bytes(16, 'big')))
        self.next = dict(destination='C:/Fotos/Änderung', previousSelection='a' * 64)
        data = dict(activeId=self.prior['activeId'], successor=self.next)
        self.raw = json.dumps(data, ensure_ascii=False, separators=(',', ':')).encode()
        (self.root / NAME).write_bytes(self.raw)
        self.baseline = {'active/config.yaml': [5, 'c' * 64]}
        self.files = {**self.baseline, NAME: [6, hashlib.sha256(self.raw).hexdigest()]}

    def test_guest_and_host_require_current_reservation(self):
        for location in (self.root, None):
            files = self.files.copy()
            digest = verify_reservation(files, CURRENT, self.prior, self.next, location)
            self.assertEqual(digest, self.files[NAME][1])
            self.assertEqual(files, self.baseline)
            with self.assertRaises(AssertionError):
                verify_reservation(files, CURRENT, self.prior, self.next, location)

    def test_older_worker_must_not_add_a_reservation(self):
        self.assertIsNone(verify_reservation(self.baseline, OLD, {}, self.next))
        with self.assertRaises(AssertionError):
            verify_reservation(self.files, OLD, {}, self.next)

    def test_second_copy_matches_the_authenticated_root_across_restart(self):
        token = self.next['previousSelection']
        link = self.root / ('successor-' + token + '.json')
        digest = self.files[NAME][1]
        self.assertIsNone(reservation_index(link))
        with self.assertRaises(AssertionError):
            verify_index(CURRENT, token, digest, None, None)
        directory = self.root / 'pending-v1'
        directory.mkdir()
        self.assertIsNone(reservation_index(link))
        entry = directory / link.name
        entry.write_bytes(self.raw)
        before = reservation_index(link)
        verify_index(CURRENT, token, digest, before, reservation_index(link))
        for old in (OLD, *ROOT_ONLY):
            verify_index(old, token, digest, None, None)
            with self.assertRaises(AssertionError):
                verify_index(old, token, digest, before, before)
        for wrong in (dict(before, name='successor-other.json'), dict(before, sha256='d' * 64),
                      dict(before, fileId=0), dict(before, directoryId=0)):
            with self.assertRaises(AssertionError):
                verify_index(CURRENT, token, digest, wrong, wrong)
        entry.rename(directory / 'original')
        entry.write_bytes(self.raw)
        with self.assertRaises(AssertionError):
            verify_index(CURRENT, token, digest, before, reservation_index(link))
        os.link(entry, directory / 'alias')
        with self.assertRaises(AssertionError):
            reservation_index(link)

    def test_previous_import_without_active_id_requires_live_directory(self):
        del self.prior['activeId']
        with self.assertRaises(AssertionError):
            verify_reservation(self.files, CURRENT, self.prior, self.next)
        verify_reservation(self.files, CURRENT, self.prior, self.next, self.root)
        self.assertEqual(self.files, self.baseline)

    def test_mismatch_rejected_before_removing_evidence(self):
        for prior, successor in ((dict(self.prior, activeId=self.prior['destinationId']), self.next),
                                 (self.prior, dict(self.next, previousSelection='b' * 64))):
            for location in (None, self.root):
                with self.assertRaises(AssertionError):
                    verify_reservation(self.files, CURRENT, prior, successor, location)
                self.assertIn(NAME, self.files)
        (self.root / 'active').rename(self.root / 'parked')
        (self.root / 'active').mkdir()
        with self.assertRaises(AssertionError):
            verify_reservation(self.files, CURRENT, self.prior, self.next, self.root)

    @unittest.skipUnless(os.name == 'posix', 'The VM supervisor runs on Linux')
    def test_repeat_observer_can_load_the_staged_helper(self):
        stage = runpy.run_path(str(HERE.parents[1] / 'windows-local/desktop-connection/install.py'))['observer_files']
        medium = self.root / 'medium'
        staged = stage(medium, 'guided-repeat', self.root)
        prefix = 'tools/rust-qa/prototype/shipping-handover/'
        self.assertIn(prefix + 'successor_reservation.py', staged)
        with patch.dict(os.environ, LOCALAPPDATA=str(self.root)):
            observer = runpy.run_path(str(medium / prefix / 'windows/repeat_import.py'))
        observer['verify_reservation'](self.files, CURRENT, self.prior, self.next, self.root)
        self.assertEqual(self.files, self.baseline)
        self.assertNotIn(prefix + 'successor_reservation.py', stage(self.root / 'first', 'guided-handover', self.root))


if __name__ == '__main__':
    unittest.main()

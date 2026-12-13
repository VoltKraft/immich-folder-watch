"""Rehearse file moves and the guided Windows worker protocol without starting a product."""
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch


class FirstRegistration(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        with patch.dict(os.environ, LOCALAPPDATA=str(root)):
            m = runpy.run_path(str(Path(__file__).with_name('repeat_import.py')))
        self.trial = m['first_registration_trial']
        self.worker = root/'worker'
        self.worker.write_bytes(b'not executable')
        self.claim, self.witness = m['CLAIM'], m['FIRST_IMPORT']
        self.media, self.donor = m['MEDIA'], m['SOURCE']
        self.first = root/'immich-folder-watch-imported'
        self.next = root/'immich-folder-watch-imported-2'
        for folder in (self.first/'active', self.claim.parent, self.donor, self.media):
            folder.mkdir(parents=True)
        (self.donor/'config.yaml').write_bytes(b'test configuration')
        (self.media/'photo.jpg').write_bytes(b'synthetic media')
        identity = lambda p: [1]*8 + list(p.stat().st_ino.to_bytes(16, 'big'))
        record = dict(destination=str(self.first), source=str(self.donor),
                      destinationId=identity(self.first), activeId=identity(self.first/'active'))
        for p in (self.claim, self.witness, self.first/'legacy-import.json'):
            p.write_bytes(json.dumps(record).encode())
        self.token = m['trial']['digest'](self.claim)
        self.expected = dict(path=str(self.first), selection=self.token)
        self.files = m['inventory'](self.claim.parent)
        self.calls = []
        self.enterContext(patch.dict(self.trial.__globals__, selected=self.observe))

    def observe(self, worker, *args, refused=False):
        self.assertEqual(worker, self.worker)
        self.assertEqual(refused, not self.claim.exists())
        present = self.witness.exists()
        self.calls.append((refused, present, args))
        if not refused:
            if args == ('select-profile', '--offer-import'):
                return dict(importOffer=dict(destination=str(self.next)))
            self.assertEqual(args, ('select-profile',))
            return self.expected
        if self.first/'child' in args:
            return 'Restore the previous import before choosing this directory.'
        if present:
            return 'Restore the original installed-profile registration before starting the desktop.'
        return 'Restore the missing registration for the existing imported profile.'

    def check_restored(self):
        self.assertEqual(self.trial.__globals__['inventory'](self.claim.parent), self.files)
        self.assertEqual(list(self.media.parent.glob('first-registration-*')), [])

    def exercise(self):
        return self.trial(self.worker, self.first, self.token)

    def test_older_registration_and_each_missing_record(self):
        report = self.exercise()
        verify = runpy.run_path(str(Path(__file__).with_name('verify_fresh_handover.py')))['verify_first_registration']
        args = (report['workerSha256'], report['before']['claim'], json.loads(self.claim.read_bytes()))
        verify(report, *args)
        for field in ('childSelection', 'successor', 'boundLogin'):
            changed = dict(report['missingBoth'], **{field: 'unexpected error'})
            with self.assertRaises(AssertionError):
                verify(dict(report, missingBoth=changed), *args)
        self.check_restored()
        self.assertEqual(report['before'], report['after'])
        self.assertNotEqual(report['before']['claim'][0], report['before']['witness'][0])
        for key in ('older', 'original', 'restored'):
            self.assertEqual(report[key], self.expected)
        self.assertIn((False, False, ('select-profile', '--offer-import')), self.calls)
        for present, key in [(True, 'missingClaim'), (False, 'missingBoth')]:
            self.assertEqual(set(report[key]), {'ordinary', 'background', 'boundLogin', 'offer',
                                                 'childSelection', 'childDescribe', 'successor'})
            self.assertCountEqual([args for refused, seen, args in self.calls if refused and seen == present], [
                ('select-profile',), ('select-profile', '--background'), ('select-profile', '--offer-import'),
                ('--profile', self.first, '--expect-profile', self.token, 'select-profile', '--background'),
                ('--profile', self.first/'child', 'select-profile'), ('--profile', self.first/'child', 'describe'),
                ('--profile', self.next, 'import-legacy', self.donor)])

    def test_corrupt_or_aliased_witness_rejected_before_launch(self):
        self.witness.write_bytes(b'{}')
        with self.assertRaises(AssertionError):
            self.exercise()
        self.witness.unlink()
        self.witness.hardlink_to(self.claim)
        with self.assertRaises(AssertionError):
            self.exercise()
        self.assertFalse(self.calls)

    def test_mutation_or_unrelated_error_must_not_pass(self):
        def altered(*args, **kwargs):
            result = self.observe(*args, **kwargs)
            if kwargs.get('refused'):
                (self.first/'active/empty').mkdir()
            return result

        with patch.dict(self.trial.__globals__, selected=altered), self.assertRaises(AssertionError):
            self.exercise()
        self.check_restored()
        def unrelated(*args, **kwargs):
            return 'access denied' if kwargs.get('refused') else self.observe(*args, **kwargs)

        with patch.dict(self.trial.__globals__, selected=unrelated), self.assertRaises(AssertionError):
            self.exercise()
        self.check_restored()

    def test_exception_restores_both_original_files(self):
        def interrupted(*args, **kwargs):
            if not self.claim.exists() and not self.witness.exists():
                raise TimeoutError
            return self.observe(*args, **kwargs)

        with patch.dict(self.trial.__globals__, selected=interrupted), self.assertRaises(TimeoutError):
            self.exercise()
        self.check_restored()


if __name__ == '__main__':
    unittest.main()

"""Rehearse file moves and the guided Windows worker protocol without starting a product."""
import json
import os
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace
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
        self.lock = m['TRANSFERS']
        self.media, self.donor = m['MEDIA'], m['SOURCE']
        self.first = root/'immich-folder-watch-imported'
        self.next = root/'immich-folder-watch-imported-2'
        for folder in (self.first/'active', self.claim.parent, self.donor, self.media):
            folder.mkdir(parents=True)
        (self.donor/'config.yaml').write_bytes(b'test configuration')
        (self.media/'photo.jpg').write_bytes(b'synthetic media')
        (self.first/'prototype-v1').write_bytes(b'Immich Folder Watch imported profile v1\n')
        self.lock.touch()
        self.lock_id = self.lock.stat().st_ino
        self.held = False
        self.custom, self.lease, self.reserved = [], [], []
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
        crt = SimpleNamespace(locking=self.locking, LK_NBLCK=2, LK_UNLCK=0)
        self.enterContext(patch.dict(sys.modules, msvcrt=crt))

    def locking(self, fd, operation, length):
        info = os.fstat(fd)
        self.assertEqual(info.st_ino, self.lock.stat().st_ino)
        self.assertNotEqual(info.st_ino, self.lock_id)
        self.assertEqual((info.st_size, length, os.lseek(fd, 0, os.SEEK_CUR)), (0, 1, 0))
        self.assertEqual(operation, 0 if self.held else 2)
        self.held = not self.held

    def observe(self, worker, *args, refused=False):
        self.assertEqual(worker, self.worker)
        self.assertEqual(refused, not self.claim.exists())
        present = self.witness.exists()
        if not self.lock.exists():
            action, dest, verb, donor = args
            self.assertEqual((action, verb, donor), ('--profile', 'import-legacy', self.donor))
            self.assertFalse(any(self.claim.parent.iterdir()) or any(dest.parent.iterdir()))
            self.assertEqual(dest.parent.parent.parent, self.media.parent)
            self.assertEqual(self.trial.__globals__['inventory'](dest.parent.parent/'original-registry'), self.files)
            self.reserved.append(dest.name)
            return 'Choose a different profile name. This name is reserved for an interrupted import.'
        if not self.first.exists():
            moved, = self.first.parent.glob('QA Archive *')
            self.assertFalse(present or self.claim.exists())
            self.assertEqual(json.loads((moved/'legacy-import.json').read_bytes())['destination'], str(self.first))
            self.assertEqual(self.lock.stat().st_ino, self.lock_id)
            self.custom.append(args)
            return 'Restore the missing registration for the existing imported profile.'
        if self.lock.stat().st_ino != self.lock_id:
            self.assertEqual(list(self.claim.parent.iterdir()), [self.lock])
            self.lease.append((self.held, args))
            if self.held:
                return 'Quit the imported watcher and restore its missing registration before continuing.'
            return 'Restore the missing registration for the existing imported profile.'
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
        self.assertTrue(self.first.is_dir())
        self.assertFalse(self.held)
        self.assertEqual(list(self.first.parent.glob('QA Archive *')), [])

    def exercise(self):
        return self.trial(self.worker, self.first, self.token)

    def test_older_registration_and_each_missing_record(self):
        report = self.exercise()
        verify = runpy.run_path(str(Path(__file__).with_name('verify_fresh_handover.py')))['verify_first_registration']
        args = (report['workerSha256'], report['before']['claim'], json.loads(self.claim.read_bytes()))
        verify(report, *args)
        self.assertEqual(self.reserved, ['ifw-import-42-314', 'IfW-ImPoRt-42-314'])
        reserved = report['reservedNames']
        first, second = reserved['attempts']
        for attempts in ([first], [first, first], [first, dict(second, error='access denied')],
                         [first, dict(second, after=dict(second['after'], registryAndParentEmpty=False))]):
            with self.assertRaises(AssertionError):
                verify(dict(report, reservedNames=dict(reserved, attempts=attempts)), *args)
        for field in ('childSelection', 'successor', 'boundLogin'):
            changed = dict(report['missingBoth'], **{field: 'unexpected error'})
            with self.assertRaises(AssertionError):
                verify(dict(report, missingBoth=changed), *args)
        for section, field, value in [
                ('customSibling', 'path', str(self.next)),
                ('customSibling', 'moved', dict(report['customSibling']['before'], firstId=17)),
                ('customSibling', 'checks', report['transferLock']['checks']),
                ('transferLock', 'file', report['transferLock']['original']),
                ('transferLock', 'checks', report['customSibling']['checks']),
                ('transferLock', 'released', 'access denied'),
                ('reservedNames', 'parent', str(self.first.parent))]:
            changed = dict(report[section], **{field: value})
            with self.assertRaises(AssertionError):
                verify(dict(report, **{section: changed}), *args)
        self.check_restored()
        self.assertEqual(report['before'], report['after'])
        self.assertNotEqual(report['before']['claim'][0], report['before']['witness'][0])
        for key in ('older', 'original', 'restored'):
            self.assertEqual(report[key], self.expected)
        self.assertIn((False, False, ('select-profile', '--offer-import')), self.calls)
        operations = [('select-profile',), ('select-profile', '--offer-import'),
                      ('--profile', self.next, 'import-legacy', self.donor)]
        self.assertEqual(self.custom, operations)
        self.assertEqual(self.lease, [(False, operations[0]), *((True, args) for args in operations),
                                     (False, operations[0])])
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

    def test_timeout_during_rename_or_lock_restores_original_identities(self):
        first_id = self.first.stat().st_ino
        for case in ('rename', 'lock', 'reserved'):
            def interrupted(*args, **kwargs):
                if ((case == 'rename' and not self.first.exists()) or (case == 'lock' and self.held)
                        or (case == 'reserved' and not self.lock.exists())):
                    raise TimeoutError
                return self.observe(*args, **kwargs)

            with patch.dict(self.trial.__globals__, selected=interrupted), self.assertRaises(TimeoutError):
                self.exercise()
            self.check_restored()
            self.assertEqual(self.first.stat().st_ino, first_id)

    def test_reserved_names_refusal_must_leave_no_stage_or_registration(self):
        for case in ('stage', 'claim', 'other-error'):
            def contaminated(worker, *args, **kwargs):
                result = self.observe(worker, *args, **kwargs)
                if not self.lock.exists():
                    if case == 'claim':
                        self.claim.write_bytes(b'{}')
                    elif case == 'stage':
                        (args[1].parent/'ifw-import-99-42').mkdir()
                    else:
                        return 'Restore the missing registration for the existing imported profile.'
                return result

            with patch.dict(self.trial.__globals__, selected=contaminated), self.assertRaises(AssertionError):
                self.exercise()
            self.check_restored()

    def test_equal_bytes_with_replaced_file_id_fail_the_sibling_check(self):
        def replace_marker(*args, **kwargs):
            result = self.observe(*args, **kwargs)
            if not self.first.exists() and len(self.custom) == 1:
                marker, = self.first.parent.glob('QA Archive */prototype-v1')
                retained = self.media.parent/'retained-marker'
                marker.rename(retained)
                marker.write_bytes(retained.read_bytes())
            return result

        with patch.dict(self.trial.__globals__, selected=replace_marker), self.assertRaises(AssertionError):
            self.exercise()
        self.check_restored()


if __name__ == '__main__':
    unittest.main()

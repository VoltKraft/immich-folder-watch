"""Private synthetic trials without an external recipient, real program or network."""
import hashlib
from io import BytesIO
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

module = runpy.run_path(str(Path(__file__).with_name('recipient_record.py')))
observe = module['observe']
check = module['check']


def sha(data):
    return hashlib.sha256(data).hexdigest()


class RecipientRecordTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.artifact = '1700'
        self.inventory = self.root / 'inventory.json'
        self.archive = self.root / 'original.zip'
        self.received = self.root / 'received'
        self.rebuilt = self.root / 'rebuilt'
        self.log = self.root / 'log'
        self.source = self.root / 'source'
        self.record = self.root / 'record.json'
        self.source.write_bytes(b'filtered input')
        self.received.write_bytes(b'example')
        self.rebuilt.write_bytes(b'example')
        self.log.write_bytes(b'private notes from the trial')
        self.pin()

    def pin(self, member='example.bin', revision=module['REVISION']):
        content = BytesIO()
        with ZipFile(content, 'w') as archive:
            archive.writestr(member, b'example')
        raw = content.getvalue()
        self.archive.write_bytes(raw)
        item = dict(id=self.artifact, name='example-zip', bytes=len(raw), digest='sha256:' + sha(raw))
        inventory = json.dumps(dict(runs=[dict(revision=revision, artifacts=[item])])).encode()
        self.inventory.write_bytes(inventory)
        trials = {self.artifact: ('example-zip', 'example.bin', [{'source': sha(b'filtered input')}])}
        context = patch.dict(observe.__globals__, SNAPSHOT=sha(inventory), TRIALS=trials)
        context.start()
        self.addCleanup(context.stop)

    def capture(self):
        observe(self.artifact, self.root, self.received, self.rebuilt, self.log, self.record)

    def review(self):
        return check(self.inventory, self.archive, self.record, self.log)

    def test_windows_profiles_require_all_original_packaging_records(self):
        pin = runpy.run_path(str(Path(__file__).with_name('windows') / 'recipient_package.py'))['PINS']
        expected = {'facts/' + name: value for name, value in pin.items()}
        self.assertEqual(len(expected), 7)
        for profile in module['WINDOWS']:
            self.assertEqual({name: value for name, value in profile.items() if name != 'filtered.tar'}, expected)

    def test_only_hashes_are_confirmed(self):
        self.capture()
        raw = self.record.read_bytes()
        self.assertNotIn(str(self.root).encode(), raw)
        self.assertNotIn(self.log.read_bytes(), raw)
        self.assertEqual(self.review(), dict(artifactId='1700', recordSha256=sha(raw), fileHashesMatched=True,
                                             independentRecipientVerified=False, accessVerified=False,
                                             distributionApproved=False))
        with self.assertRaises(FileExistsError):
            self.capture()
        self.assertEqual(self.record.read_bytes(), raw)

    def test_changed_log_is_rejected(self):
        self.capture()
        self.log.write_bytes(b'replacement')
        with self.assertRaisesRegex(ValueError, 'digests'):
            self.review()

    def test_changed_source_is_rejected_even_when_programs_match(self):
        self.source.write_bytes(b'another cache')
        self.capture()
        with self.assertRaisesRegex(ValueError, 'inputs'):
            self.review()

    def test_equal_but_incorrect_results_are_rejected(self):
        self.rebuilt.write_bytes(b'other')
        self.received.write_bytes(b'other')
        self.capture()
        with self.assertRaisesRegex(ValueError, 'digests'):
            self.review()

    def test_failed_build_digest_is_preserved(self):
        self.rebuilt.write_bytes(b'different result')
        self.capture()
        with self.assertRaisesRegex(ValueError, 'digests'):
            self.review()
        self.assertEqual(json.loads(self.record.read_bytes())['rebuiltSha256'], sha(b'different result'))

    def test_aliased_program_is_rejected(self):
        alias = self.root / 'alias'
        alias.hardlink_to(self.received)
        self.rebuilt = alias
        with self.assertRaisesRegex(ValueError, 'distinct'):
            self.capture()
        self.assertFalse(self.record.exists())

    def test_program_or_input_cannot_substitute_for_trial_notes(self):
        for other in (self.rebuilt, self.source):
            self.log.write_bytes(other.read_bytes())
            with self.assertRaisesRegex(ValueError, 'separate'):
                self.capture()

    def test_empty_log_is_rejected(self):
        self.log.write_bytes(b'')
        with self.assertRaisesRegex(ValueError, 'nonempty'):
            self.capture()

    def test_wrong_edition_and_archive_are_rejected(self):
        self.capture()
        self.inventory.write_bytes(b'{}')
        with self.assertRaisesRegex(ValueError, 'inventory'):
            self.review()
        self.pin(revision='9' * 40)
        with self.assertRaisesRegex(ValueError, 'row'):
            self.review()
        self.pin(member='different.bin')
        with self.assertRaisesRegex(ValueError, 'member'):
            self.review()
        self.archive.write_bytes(b'other ZIP')
        with self.assertRaisesRegex(ValueError, 'archive'):
            self.review()

    def test_mixed_record_or_added_claim_is_rejected(self):
        self.capture()
        original = json.loads(self.record.read_bytes())
        for field, value in [('artifactId', '1701'), ('member', 'other'), ('revision', 'f' * 40),
                             ('receivedSha256', '1' * 64), ('distributionApproved', True)]:
            with self.subTest(field=field):
                self.record.write_bytes(module['encode']({**original, field: value}))
                with self.assertRaises(ValueError):
                    self.review()


if __name__ == '__main__':
    unittest.main()

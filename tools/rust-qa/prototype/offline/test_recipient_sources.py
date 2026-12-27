"""Private source staging must exclude acquisition files and reject altered or partial inputs."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import recipient_sources as stage


class RecipientSourcesTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.folder = self.base / 'source'
        self.folder.mkdir()
        self.target = self.base / 'review'
        self.member = self.folder / 'source.rs'
        self.member.write_bytes(b'fn main() {}')
        self.pins = {'source.rs': hashlib.sha256(self.member.read_bytes()).hexdigest()}
        self.enterContext(patch.object(stage, 'EXPECTED', self.pins))

    def test_acquisition_or_executable_files_do_not_enter_the_set(self):
        for name in ('originals.tar', 'worker.zip', 'installer.msi', 'nested'):
            with self.subTest(name=name):
                (self.folder / name).write_bytes(b'')
                with self.assertRaisesRegex(ValueError, 'layout'):
                    stage.finish_private(self.folder, self.target, {})
                (self.folder / name).unlink()
        self.assertFalse(self.target.exists())

    def test_altered_member_and_inconsistent_record_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'source manifest'):
            stage.finish_private(self.folder, self.target, {'windows': {'distributionApproved': True}})
        self.assertFalse(self.target.exists())
        (self.folder / 'sources.json').unlink()
        self.member.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Changed source.rs'):
            stage.finish_private(self.folder, self.target, {})
        self.assertFalse(self.target.exists())

    def test_exact_set_writes_a_private_readback_manifest(self):
        facts = dict(revision=stage.REVISION, inputs=self.pins, transferSha256=stage.TRANSFER,
                     distributionApproved=False, projections={}, independentRecipient=False, nativeMsiRebuilt=False)
        report = (json.dumps(facts, indent=2, sort_keys=True) + '\n').encode()
        raw = (self.pins['source.rs'] + '  source.rs\n' + hashlib.sha256(report).hexdigest() + '  sources.json\n').encode()
        digest = hashlib.sha256(raw).hexdigest()
        with patch.object(stage, 'MANIFEST', digest):
            self.assertEqual(stage.finish_private(self.folder, self.target, {}), digest)
        self.assertEqual((self.target / 'SHA256SUMS').read_bytes(), raw)
        self.assertEqual((self.target / 'sources.json').read_bytes(), report)
        if os.name == "posix":
            self.assertEqual(self.target.stat().st_mode & 0o077, 0)

    def test_wrong_transfer_never_opens_a_zip_or_reuses_a_destination(self):
        with patch.object(stage, 'CLI', self.pins['source.rs']), patch.object(stage, 'ZipFile') as archive:
            with self.assertRaisesRegex(ValueError, 'QA transfer'):
                stage.stage(self.member, self.member, self.target)
            with self.assertRaises(FileExistsError):
                stage.stage(self.member, self.member, self.folder)
            archive.assert_not_called()
        self.assertFalse(self.target.exists())

    def test_missing_or_symlinked_input_fails_before_read(self):
        with self.assertRaisesRegex(ValueError, 'regular'):
            stage.check(self.folder / 'missing', self.pins['source.rs'])
        try:
            self.target.symlink_to(self.member)
        except OSError:
            self.skipTest('Creating local symlinks requires permission')
        with self.assertRaisesRegex(ValueError, 'regular'):
            stage.check(self.target, self.pins['source.rs'])

"""The three separate build rehearsals must not expose unrelated producer inputs."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import recipient_trials as trials


class TrialTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = self.base / 'source'
        self.new = self.base / 'trials'
        self.source.mkdir()
        expected = {}
        for name in trials.STAGE['EXPECTED']:
            raw = name.encode()
            (self.source / name).write_bytes(raw)
            expected[name] = hashlib.sha256(raw).hexdigest()
        (self.source / 'SHA256SUMS').write_bytes(b'trial')
        self.enterContext(patch.dict(trials.STAGE, EXPECTED=expected, MANIFEST=hashlib.sha256(b'trial').hexdigest()))

    def test_only_the_needed_files_and_separate_copies(self):
        (self.source / 'originals.tar').write_bytes(b'unfiltered')
        checksum = trials.split(self.source, self.new)
        self.assertEqual(checksum, hashlib.sha256((self.new / 'SHA256SUMS').read_bytes()).hexdigest())
        self.assertEqual(len((self.new / 'SHA256SUMS').read_text().splitlines()), 14)
        for folder, expected in {
            'linux-x64': 'LICENSE projected.tar native-x86_64.txt project.pack base64-recipient.patch rebuild_filtered.sh',
            'windows-x64': 'LICENSE filtered.tar',
            'wix-x64': 'LICENSE project.pack cli.zip recipient_msi.py wix_sources.py wix_recipient.py',
        }.items():
            self.assertEqual({p.name for p in (self.new / folder).iterdir()}, set(expected.split()))
        (self.new / 'linux-x64/project.pack').write_bytes(b'changed')
        for path in (self.source, self.new / 'wix-x64'):
            self.assertEqual((path / 'project.pack').read_bytes(), b'project.pack')

    def test_changed_late_input_does_not_leave_partial_trial(self):
        for name in ('cli.zip', 'SHA256SUMS'):
            with self.subTest(name=name):
                path = self.source / name
                old = path.read_bytes()
                path.write_bytes(b'changed')
                with self.assertRaisesRegex(ValueError, 'Changed'):
                    trials.split(self.source, self.new)
                self.assertFalse(self.new.exists())
                path.write_bytes(old)

    def test_untrusted_script_and_reused_directory(self):
        with patch.dict(trials.OBSERVERS, {'wix_sources.py': (self.source, '0' * 64)}):
            with self.assertRaisesRegex(ValueError, 'regular'):
                trials.split(self.source, self.new)
        self.assertFalse(self.new.exists())
        with self.assertRaisesRegex(ValueError, 'separate'):
            trials.split(self.source, self.source / 'nested')
        self.new.mkdir()
        with self.assertRaises(FileExistsError):
            trials.split(self.source, self.new)

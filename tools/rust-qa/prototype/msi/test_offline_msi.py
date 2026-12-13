"""Small input and result checks for the disconnected native packaging step."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import offline_msi as offline


class OfflineMsi(unittest.TestCase):
    def setUp(self):
        area = tempfile.TemporaryDirectory()
        self.addCleanup(area.cleanup)
        self.root = Path(area.name)
        (self.root / 'message-resource').mkdir()
        for name in (offline.PORTABLE, offline.MESSAGE, offline.COMPILER):
            (self.root / name).write_bytes(name.encode())
        self.facts = dict(revision=offline.REVISION, architecture='x64',
                          sha256=offline.REFERENCE['prototype.msi'], repeatedSha256=offline.REFERENCE['prototype.msi'],
                          archiveSha256=offline.digest(self.root / offline.PORTABLE),
                          eventMessages=dict(sha256=offline.digest(self.root / offline.MESSAGE),
                                             compilerSha256=offline.digest(self.root / offline.COMPILER)))
        metadata = dict(revision=offline.REVISION, packageSha256=self.facts['archiveSha256'],
                        repeatSha256=self.facts['archiveSha256'])
        (self.root / 'windows-package.json').write_text(json.dumps(metadata))

    def test_payload_and_message_inputs_belong_to_the_original_pair(self):
        offline.validate_payload(self.root, self.facts)
        for key in ('architecture', 'revision', 'sha256', 'repeatedSha256', 'archiveSha256'):
            with self.subTest(field=key), patch.dict(self.facts, {key: 'different'}), self.assertRaises(ValueError):
                offline.validate_payload(self.root, self.facts)
        for name in (offline.PORTABLE, offline.MESSAGE, offline.COMPILER):
            path = self.root / name
            before = path.read_bytes()
            path.write_bytes(b'changed')
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'SHA-256'):
                offline.validate_payload(self.root, self.facts)
            path.write_bytes(before)

    def test_an_untrusted_archive_cannot_create_output_or_start_git(self):
        output = self.root / 'disc'
        with patch.object(offline, 'git') as git, self.assertRaisesRegex(ValueError, 'SHA-256'):
            offline.prepare(self.root / offline.PORTABLE, None, None, None, output)
        git.assert_not_called()
        self.assertFalse(output.exists())

    def test_rebuild_checks_both_output_files_even_after_successful_compilation(self):
        # Exercise only the driver. The fake compiler returns normally in all cases.
        expected = {name: hashlib.sha256(name.encode()).hexdigest() for name in offline.REFERENCE}
        with zipfile.ZipFile(self.root / 'tools.zip', 'w'):
            pass
        for wrong in expected:
            work = self.root / wrong
            (work / 'python').mkdir(parents=True)

            def compiler(args, *, cwd, check):
                self.assertEqual(cwd, work / 'project')
                self.assertEqual(args[2:5], ['tools/rust-qa/prototype/msi/candidate.py', 'x64', offline.REVISION])
                self.assertTrue(check)
                args[-1].mkdir()
                for name in expected:
                    (args[-1] / name).write_bytes(b'wrong' if name == wrong else name.encode())

            with self.subTest(file=wrong), patch.object(offline, 'HERE', self.root), \
                    patch.object(offline.sys, 'platform', 'win32'), patch.object(offline, 'REFERENCE', expected), \
                    patch.dict(offline.os.environ, SystemRoot=str(self.root)), patch.object(offline, 'restore'), \
                    patch.object(offline.subprocess, 'run', side_effect=compiler), self.assertRaisesRegex(ValueError, wrong):
                offline.rebuild(work)


if __name__ == '__main__':
    unittest.main()

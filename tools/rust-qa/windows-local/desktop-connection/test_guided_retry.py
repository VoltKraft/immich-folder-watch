"""Verify replacement media before another Windows first-profile observation."""
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

import install


@unittest.skipUnless(shutil.which('xorriso') and shutil.which('7z'), 'Requires the local Windows DVD tools.')
class GuidedRetryTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.job = self.root/'job'
        self.job.mkdir()
        self.runtime = self.job/'powershell.zip'
        self.runtime.write_bytes(b'synthetic runtime')
        self.digest = install.bootstrap.digest(self.runtime)
        self.enterContext(patch.object(install, 'PWSH_SHA', self.digest))
        self.retry = self.root/'retry-inputs-2'
        self.retry.mkdir()
        self.files = {}

    def stage(self, expected=None, changed=False):
        disc = self.root/'guided.iso'
        install.make_dvd(disc, 'IFWGUIJOB', self.job)
        inputs = dict(observerDiscSha256=install.bootstrap.digest(disc),
                      files={'powershell.zip': expected or self.digest})
        if changed:
            with disc.open('ab') as stream:
                stream.write(b'changed')
        install.stage_guided_retry(self.root, inputs, self.retry, self.files)

    def test_exact_runtime_in_retry_manifest(self):
        self.stage()
        self.assertEqual(self.files, {'powershell.zip': self.digest})
        self.assertEqual((self.retry/self.runtime.name).read_bytes(), self.runtime.read_bytes())

    def test_changed_disc_rejected_before_copy(self):
        with self.assertRaisesRegex(ValueError, 'original'):
            self.stage(changed=True)
        self.assertFalse(any(self.retry.iterdir()))

    def test_wrong_original_runtime_record(self):
        with self.assertRaisesRegex(ValueError, 'original'):
            self.stage(expected='0'*64)
        self.assertFalse(any(self.retry.iterdir()))

    def test_different_member_in_a_matching_disc_is_refused(self):
        self.runtime.write_bytes(b'other runtime')
        with self.assertRaisesRegex(ValueError, 'replacement'):
            self.stage()
        self.assertEqual(self.files, {})


if __name__ == '__main__':
    unittest.main()

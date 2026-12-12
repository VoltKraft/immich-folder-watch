"""Refuse untrusted or occupied staging locations during native reconstructions."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from build_linux import staging_directory


class StagingDirectory(unittest.TestCase):
    name = 'ifw-prototype-build-abc012_3'

    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch('tempfile.gettempdir', return_value=str(self.base)))

    def test_exact_name_private_and_cleaned_after_failure(self):
        with self.assertRaisesRegex(RuntimeError, 'interrupted'):
            with staging_directory(self.name) as stage:
                self.assertEqual(stage, self.base / self.name)
                self.assertEqual(stage.stat().st_mode & 0o777, 0o700)
                (stage / 'output').write_bytes(b'test')
                raise RuntimeError('interrupted')
        self.assertFalse(stage.exists())

    def test_refuse_existing_and_linked_directories(self):
        with staging_directory(self.name) as stage:
            marker = stage / 'existing'
            marker.write_bytes(b'untouched')
            link = 'ifw-prototype-build-00000000'
            (self.base / link).symlink_to(stage, target_is_directory=True)
            for name in [self.name, link]:
                with self.assertRaises(FileExistsError), staging_directory(name):
                    self.fail('unexpected reuse')
                self.assertEqual(marker.read_bytes(), b'untouched')
                self.assertTrue((self.base / link).is_symlink())

    def test_require_exact_basename(self):
        for name in ['../' + self.name, '/' + self.name, self.name + '/child',
                     self.name + '\n', self.name[:-1], 'ifw-prototype-build-........']:
            with self.subTest(name=name), self.assertRaises(ValueError), staging_directory(name):
                self.fail('accepted invalid path')


if __name__ == '__main__':
    unittest.main()

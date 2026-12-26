"""Host constraints for the Rust migration rehearsal. No guest or real installer."""
from contextlib import redirect_stderr
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import install
import cutover_rust as trial
import cutover_disc as disc


class TestRustCutover(unittest.TestCase):
    def test_only_installed_encrypted_without_minor(self):
        base = ['install.py', 'iso', 'py', 'zip', 'receipt', 'output', '--trial', 'installed-cutover',
                '--msi', 'old', '--powershell', 'observer', '--rust-cutover-inputs', 'client', 'build', 'trial']
        for extra in (['--storage', 'encrypted-local'], ['--installed-profile', '--storage', 'ram-zstd'],
                      ['--storage', 'encrypted-local', '--installed-profile', '--minor-update', 'zip', 'source']):
            error = io.StringIO()
            with patch('sys.argv', base + extra), redirect_stderr(error), self.assertRaises(SystemExit):
                install.main()
            self.assertIn('Rust successor requires', error.getvalue())

    def test_manifest(self):
        info = dict(trial='installed-cutover', revision=trial.REVISION, packageSha256=trial.ARCHIVE,
                    installedProfile=True, files={'app/'+n: 'ab'*32 for n in install.PACKAGE_FILES})
        self.assertNotIn('rustCutover', install.manifest(info, {}))
        self.assertTrue(install.manifest(dict(info, rustCutover=True), {})['rustCutover'])
        with self.assertRaises(ValueError):
            disc.check_package(trial.ARCHIVE, True)

    def test_new_package_is_independent_of_legacy_inputs(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            seed = root/'seed'
            seed.mkdir()
            args = []
            for name in ('new.zip', trial.UPGRADE, 'client-build.json', 'successor.msi', 'release.msi'):
                source = root/name
                source.write_bytes(b'wrong')
                args.append(source)
            with self.assertRaisesRegex(ValueError, 'release.msi'):
                trial.stage(root, seed, *args)

    def test_only_the_reviewed_eleven_files(self):
        with self.assertRaisesRegex(ValueError, 'Different x64 portable files'):
            trial.description({'immich-folder-watch-worker.exe': 'aa'*32})

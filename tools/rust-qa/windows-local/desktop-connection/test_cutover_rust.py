"""Host constraints for the Rust migration rehearsal. No guest or real installer."""
import ast
from contextlib import redirect_stderr
import io
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import candidate_msi_pair
import candidate_pair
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

    def test_corrected_installer_uses_the_portable_manifest_and_trial_package_code(self):
        files = {
            'LICENSE': '8486a10c4393cee1c25392769ddd3b2d6c242d6ec7928e1414efff7dfb2f07ef',
            'README.md': '4ed5046e091b7dc11934a59b3c9a18c03cc6d08cc7a944ba3dc74201f8982047',
            'REVISION.txt': '05aaac8d094c05a2cdc6a4fdc9880020335ddb83b7c0dcc3094299eaee8701dc',
            'SHA256SUMS': '61091ceaabb706f677a290100136d8c5efc3d9e503e61d8aeae453e74da35920',
            'Start-Immich-Folder-Watch-compiler.json': '075120f060c5c1bce102bd1fdc3a94c6557e515171ffcf3e3fadc0adcdeee52f',
            'Start-Immich-Folder-Watch.exe': 'a127a2c0b5aba15f8ae0750ab5a6b1dbc04b574147aeaaf0901be00c652a29b7',
            'immich-folder-watch-compiler.json': '0d41c8a8e76315c7251c81198fc7af12092c2f7732a43e79a168ce187469b450',
            'immich-folder-watch-worker-compiler.json': '4af518aa938f7d43d7c5f3e51de3d7d80b7eec20d754fa6f464fdf2624280248',
            'immich-folder-watch-worker.exe': '386142b29966f40da79ead825a757a2bc61d2c302dca7c49556ebcc9f4e6f230',
            'immich-folder-watch.exe': '4f00c8c4b456a8bc6c3340c6a1299689ad2e14d3d0db73ce85a0b4fd9970fd76',
            'third-party-notices.zip': '3a3e962986266fe0c8bdcc5914d67e54da8841b46885d10523919dbb773e0937',
        }
        record = trial.description(files)
        self.assertEqual(record['files'], files)
        self.assertEqual(record['revision'], candidate_pair.RUST_2862)
        self.assertEqual(record['archiveSha256'], candidate_pair.RUST_2862_PACKAGE)
        for name, digest in candidate_pair.RUST_2862_PAIR.items():
            self.assertEqual(files[name], digest)
        source = ast.parse((trial.BUILDER/'wpf_trial.py').read_text())
        pins = {node.targets[0].id: node.value.value for node in source.body
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)}
        self.assertEqual(record['packageCode'], pins['PACKAGE'])
        self.assertEqual(record['sha256'], pins['TRIAL'])
        self.assertEqual(pins['ORIGINAL'], candidate_msi_pair.RUST_2862['new.msi'])
        for name in files:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Different x64 portable files'):
                trial.description({**files, name: '00'*32})

    def test_only_the_reviewed_eleven_files(self):
        with self.assertRaisesRegex(ValueError, 'Different x64 portable files'):
            trial.description({'immich-folder-watch-worker.exe': 'aa'*32})

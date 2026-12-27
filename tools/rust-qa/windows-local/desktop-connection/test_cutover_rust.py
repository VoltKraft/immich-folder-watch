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
            'README.md': 'a2bb5dbaa9b72bb4cb6fdbd8e9f9d2b35e37531b51f71dd003e782ed0d093820',
            'REVISION.txt': 'a311a144872b489b0328638ef50f6f1d66747e6b4d5ddf6f3533e5cb1a1aa8eb',
            'SHA256SUMS': 'fc06d27a4418423994e85b8c8d22ddd3e3580d248527cccbc120881e11bc72ad',
            'Start-Immich-Folder-Watch-compiler.json': 'e45b35954bf8fb6d7d8c58f9a6a76c142c60290b5b56b16baa2fca3c953fe29d',
            'Start-Immich-Folder-Watch.exe': 'a127a2c0b5aba15f8ae0750ab5a6b1dbc04b574147aeaaf0901be00c652a29b7',
            'immich-folder-watch-compiler.json': 'b390b4cf255793e6413f18bb4bde959aad432264f2a3dd35debf0abc3cf9557a',
            'immich-folder-watch-worker-compiler.json': '4343c5d0c09a67dba47a6744b119da4454a42fcbe67f9f4c360b57b3cbdb6cc7',
            'immich-folder-watch-worker.exe': '7afa856261cb995b83141252e27178cc489ea3d354a19b257e424bb541e6a2ca',
            'immich-folder-watch.exe': '54190168df73f93850fa99316e91ceeeca04a029eedef042d4766c81d9ae5df8',
            'third-party-notices.zip': '001b2b4bab10dccc57426bb361943ded2acee7a284765c2e939ee97f044a2012',
        }
        record = trial.description(files)
        self.assertEqual(record['files'], files)
        self.assertEqual(record['revision'], candidate_pair.RUST_2930)
        self.assertEqual(record['archiveSha256'], candidate_pair.RUST_2930_PACKAGE)
        for name, digest in candidate_pair.RUST_2930_PAIR.items():
            self.assertEqual(files[name], digest)
        source = ast.parse((trial.BUILDER/'wpf_trial.py').read_text())
        pins = {node.targets[0].id: node.value.value for node in source.body
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)}
        self.assertEqual(record['packageCode'], pins['PACKAGE'])
        self.assertEqual(record['sha256'], pins['TRIAL'])
        self.assertEqual(pins['ORIGINAL'], candidate_msi_pair.RUST_2930['new.msi'])
        seal = ast.parse((trial.BUILDER/'seal_client.py').read_text())
        sealed = {node.targets[0].id: node.value.value for node in seal.body
                  if isinstance(node, ast.Assign) and isinstance(node.value, ast.Constant)}
        self.assertEqual(sealed['TRIAL_REVISION'], record['revision'])
        self.assertEqual(sealed['TRIAL_PACKAGE'], record['archiveSha256'])
        writer = (trial.BUILDER.parents[2]/'rust-msi/examples/wpf_trial.rs').read_text()
        self.assertIn(f'"{pins["ORIGINAL"]}"', writer)
        code = record['packageCode'].strip('{}').replace('-', '').lower()
        self.assertIn(f'Uuid::from_u128(0x{code})', writer)
        self.assertNotEqual(record['packageCode'], '{2B7A7A32-BCFC-5D80-88B6-B397D16DE8E2}')
        self.assertNotEqual(record['packageCode'], '{24DD6108-EEFB-5ADE-94F5-AA5FF458263C}')
        for name in files:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Different x64 portable files'):
                trial.description({**files, name: '00'*32})

    def test_only_the_reviewed_eleven_files(self):
        with self.assertRaisesRegex(ValueError, 'Different x64 portable files'):
            trial.description({'immich-folder-watch-worker.exe': 'aa'*32})

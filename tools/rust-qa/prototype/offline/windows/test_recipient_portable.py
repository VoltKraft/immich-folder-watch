"""Inert tests of the current portable handoff and the Windows comparison metadata."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import recipient_portable as trial


class PortableTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.revision = '1' * 40
        self.output = self.root / 'immich-folder-watch-windows-x64.zip'
        self.pair = self.root / 'pair'
        self.files = {trial.launcher.BINARY: b'starter', trial.LAUNCH: b'native\r\n'}
        for role, name in trial.gnullvm.BINARY.items():
            folder = self.pair / ('prototype-' + role)
            folder.mkdir(parents=True)
            (folder / name).write_bytes(role.encode())
            receipt = dict(revision=self.revision, target='x86_64-pc-windows-gnullvm', compilerUnits=dict(binary=name))
            label = 'compiler.json' if role == 'desktop' else 'build.json'
            (folder / label).write_bytes(json.dumps(receipt).encode())

    def test_native_record_matches_known_crlf_bytes(self):
        # The named starter and target toolchain are unchanged from the historical reference.
        revision = 'e2845a6cfe4b4f342c2170cfa41317ab2933a243'
        pins = json.loads((trial.ROOT / 'rust/toolchain-inputs.json').read_bytes())
        image = self.root / trial.launcher.BINARY
        sha = trial.code.sha
        imports = trial.launcher.IMPORTS
        metadata = dict(coffTimestamp=0, debugDirectoryBytes=0)
        with patch.object(trial.code, 'sha', lambda p: trial.launcher.IMAGE_SHA256['x64'] if p == image else sha(p)), \
                patch.object(trial.code, 'verify_image', return_value=metadata), \
                patch.object(trial.launcher, 'inspect_image', return_value=imports):
            raw = trial.launcher_record(revision, pins, image, trial.named_imports.hashes(imports))
            self.assertEqual(trial.native_metadata(pins, image), json.loads(raw)['codegen'])
            self.assertEqual(trial.rust.digest(raw), '76d8c30db3aa1b179a12bee73749552b15903d913353686e911368f81bd41ca2')
            with self.assertRaisesRegex(ValueError, 'starter metadata'):
                with patch.dict(trial.REFERENCE_RECEIPTS, x64='0'*64):
                    trial.launcher_record(self.revision, pins, image, trial.named_imports.hashes(imports))
            current = trial.launcher_record(self.revision, pins, image, trial.named_imports.hashes(imports))
            self.assertEqual(current, raw.replace(revision.encode(), self.revision.encode()))
            with self.assertRaisesRegex(ValueError, 'named starter'):
                trial.launcher_record(self.revision, pins, image, {})

    def test_experimental_starter_and_imports_are_architecture_specific(self):
        target = 'aarch64-pc-windows-gnullvm'
        library = trial.gnullvm_notices.PINS[target]['library']
        link = dict(inputs={'libwindows.0.52.0.a': library}, imports=[], objects=[])
        self.assertEqual(trial.link_evidence('desktop', link, 'arm64')['windowsRsLibrarySha256'], library)
        self.assertEqual(trial.link_evidence('worker', link, 'arm64')['windowsRsLibrarySha256'], library)
        with self.assertRaisesRegex(ValueError, 'windows-rs'):
            trial.link_evidence('worker', dict(link, inputs={}), 'arm64')
        with self.assertRaisesRegex(ValueError, 'windows-rs'):
            trial.link_evidence('desktop', link)
        with self.assertRaisesRegex(ValueError, 'identity'):
            trial.application(self.pair, 'worker', self.revision, 'arm64')
        pins = json.loads((trial.ROOT / 'rust/toolchain-inputs.json').read_bytes())
        image = self.root / trial.launcher.BINARY
        sha = trial.code.sha
        imports = trial.launcher.IMPORTS
        with patch.object(trial.code, 'sha', lambda p: trial.launcher.IMAGE_SHA256['arm64'] if p == image else sha(p)), \
                patch.object(trial.code, 'verify_image', return_value=dict(coffTimestamp=0, debugDirectoryBytes=0)), \
                patch.object(trial.launcher, 'inspect_image', return_value=imports):
            raw = trial.launcher_record(trial.REFERENCE, pins, image, trial.named_imports.hashes(imports), 'arm64')
            self.assertEqual(trial.rust.digest(raw), trial.REFERENCE_RECEIPTS['arm64'])
            self.assertEqual(json.loads(raw)['target'], 'aarch64-pc-windows-msvc')

    def test_require_both_links_and_exact_supplied_receipt(self):
        receipt = self.root / trial.LAUNCH
        receipt.write_bytes(self.files[trial.LAUNCH])
        def inputs(path, pin):
            return path.read_bytes() if path.name == 'toolchain-inputs.json' else b'std'

        with patch.object(trial.rust, 'HOST', {}), patch.object(trial.rust, 'checked', side_effect=inputs), \
                patch.object(trial.rust, 'metadata'), patch.object(trial, 'link', return_value=self.files) as link:
            def compare(name):
                work = self.root / name
                work.mkdir()
                return trial.starter(work, self.root, self.root / 'std', self.revision, receipt)

            self.assertEqual(compare('ok'), self.files)
            self.assertEqual(link.call_count, 2)
            receipt.write_bytes(b'native\n')
            with self.assertRaisesRegex(ValueError, 'native launcher receipt'):
                compare('changed')
            link.side_effect = [self.files, self.files | {trial.launcher.BINARY: b'other'}]
            with self.assertRaisesRegex(ValueError, 'repeated starter'):
                compare('different')

    def test_check_host_and_msvc_archive_before_link(self):
        fake = self.root / 'input'
        fake.write_bytes(b'wrong')
        with patch.object(trial, 'link') as link:
            with patch.object(trial.rust, 'HOST', {'input': 'a' * 64}), self.assertRaisesRegex(ValueError, 'tool'):
                trial.starter(self.root, self.root, fake, self.revision, None)
            with patch.object(trial.rust, 'HOST', {}), self.assertRaisesRegex(ValueError, 'SHA-256'):
                trial.starter(self.root, self.root, fake, self.revision, None)
            link.assert_not_called()

    def test_windows_rs_is_an_editor_input_not_a_worker_runtime(self):
        library = trial.gnullvm_notices.PINS['x86_64-pc-windows-gnullvm']['library']
        link = dict(inputs={'libwindows.0.52.0.a': library}, imports=['api-ms-win-crt-test.dll', 'user32.dll'],
                    objects=[dict(library=None, object='crt2.o'), dict(library='libmsvcrt.a'),
                             dict(library='libring-1234567890abcdef.rlib')])
        result = trial.link_evidence('desktop', link)
        self.assertEqual(result['retainedObjects'], {'crt2.o': 1, 'libmsvcrt.a': 1, 'libring.rlib': 1})
        self.assertEqual(result['crtImports'], ['api-ms-win-crt-test.dll'])
        self.assertEqual(result['windowsRsLibrarySha256'], library)
        with self.assertRaisesRegex(ValueError, 'windows-rs'):
            trial.link_evidence('worker', link)
        link['inputs'].clear()
        self.assertIsNone(trial.link_evidence('worker', link)['windowsRsLibrarySha256'])
        with self.assertRaisesRegex(ValueError, 'windows-rs'):
            trial.link_evidence('desktop', link)

    def test_prebuilt_starter_and_foreign_receipts_rejected_before_link(self):
        starter = self.pair / 'prototype-worker' / trial.launcher.BINARY
        starter.write_bytes(b'old')
        with self.assertRaisesRegex(ValueError, 'worker inputs'):
            trial.application(self.pair, 'worker', self.revision)
        with self.assertRaisesRegex(ValueError, 'identity'):
            trial.application(self.pair, 'desktop', '2' * 40)
        with patch.object(trial.gnullvm, 'validate', side_effect=ValueError('bad replay')):
            with self.assertRaisesRegex(ValueError, 'bad replay'):
                trial.application(self.pair, 'desktop', self.revision)

    def rebuild(self, *outputs):
        builds = iter(outputs)

        def assemble(work, inventory, folder, arch):
            self.assertEqual(arch, 'x64')
            with ZipFile(work / 'desktop.zip') as desktop, ZipFile(work / 'worker.zip') as worker:
                self.assertEqual(set(desktop.namelist()), {'immich-folder-watch.exe', 'compiler.json'})
                self.assertEqual(set(worker.namelist()), {'immich-folder-watch-worker.exe', 'build.json', *self.files})
                for key, data in self.files.items():
                    self.assertEqual(worker.read(key), data)
            folder.mkdir()
            result = folder / 'immich-folder-watch-windows-x64.zip'
            result.write_bytes(next(builds))
            return result

        with patch.object(trial.subprocess, 'check_output', return_value=self.revision), \
                patch.object(trial.gnullvm, 'validate'), patch.object(trial, 'starter', return_value=self.files), \
                patch.object(trial, 'assemble', assemble):
            inventory = self.root / 'inventory.json'
            inventory.write_bytes(b'{}')
            return trial.rebuild(self.revision, self.pair, self.root, self.root, inventory, self.output)

    def test_publish_only_matching_packages_without_overwriting(self):
        with self.assertRaisesRegex(ValueError, 'repeated portable'):
            self.rebuild(b'first', b'second')
        self.assertFalse(self.output.exists())
        with patch.object(trial, 'review', side_effect=ValueError('bad notices')):
            with self.assertRaisesRegex(ValueError, 'bad notices'):
                self.rebuild(b'equal', b'equal')
        self.assertFalse(self.output.exists())
        with patch.object(trial, 'review', return_value={'checked': True}):
            report = self.rebuild(b'equal', b'equal')
        self.assertEqual(report['licenseEvidence'], {'checked': True})
        self.assertEqual(report['portableSha256'], trial.rust.digest(b'equal'))
        self.assertTrue(report['reconstructedNativeReceipt'])
        for key in ('launcherReceiptMatched', 'nativeBuilt', 'independentRecipient', 'distributionApproved'):
            self.assertFalse(report[key])
        with self.assertRaisesRegex(ValueError, 'new ZIP'):
            self.rebuild(b'changed', b'changed')
        self.assertEqual(self.output.read_bytes(), b'equal')


if __name__ == '__main__':
    unittest.main()

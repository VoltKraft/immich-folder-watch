"""Exercise the direct WiX comparison with synthetic inputs. No executable runs."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import recipient_direct as trial
import wix_sdk_bind as binding


class DirectReplay(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        recipe = dict(architecture='x64', upgradeCode='00000000-0000-0000-0000-000000000001',
                      sdkSha256='archive', sourceBinder=dict(compilerSha256='compiler', host='x64'))
        code = trial.historical.code(recipe)
        self.original = b'header' + code.encode() + b'end'
        digest = trial.digest(self.original)
        self.facts = dict(recipe, packageCode=code, sha256=digest, repeatedSha256=digest)
        self.expected = trial.prediction(self.facts)
        self.rebuilt = b'header' + self.expected['expectedPackageCode'].encode() + b'end'
        self.expected['expectedSha256'] = trial.digest(self.rebuilt)

    def test_helpers_match(self):
        for name, pin in trial.HELPERS.items():
            self.assertEqual(trial.digest(Path(__file__).with_name(name + '.py').read_bytes()), pin)

    def test_projection_preserves_old_inputs(self):
        archive = self.root / 'old.zip'
        with ZipFile(archive, 'w') as z:
            z.writestr('build.json', json.dumps(self.facts))
            z.writestr('prototype.msi', self.original)
        before = archive.read_bytes()
        with self.assertRaisesRegex(ValueError, 'original ZIP'):
            trial.project('x64', archive)
        with patch.dict(trial.historical.ORIGINAL, x64=trial.digest(before)), patch.dict(
                trial.EXPECTED, x64=trial.digest(self.rebuilt)):
            report = trial.project('x64', archive)
        self.assertFalse(report['productMsiBuilt'])
        self.assertEqual(report['projection'], self.expected)
        self.assertEqual(archive.read_bytes(), before)
        self.assertEqual(self.facts['sourceBinder']['compilerSha256'], 'compiler')
        self.assertEqual(self.expected['expectedRecipe']['sourceBinder']['compilerSha256'], trial.CLI)

    def test_identity_restored_after_exception_and_wrong_baseline_refused(self):
        candidate = SimpleNamespace(PRIVATE_SDK='archive')
        binder = SimpleNamespace(candidate=candidate, BINDER='compiler')
        with self.assertRaises(RuntimeError), trial.direct_identity(candidate, binder, self.facts):
            self.assertEqual((candidate.PRIVATE_SDK, binder.BINDER), (trial.ARCHIVE, trial.CLI))
            raise RuntimeError
        self.assertEqual((candidate.PRIVATE_SDK, binder.BINDER), ('archive', 'compiler'))
        with self.assertRaisesRegex(ValueError, 'Original compiler'), trial.direct_identity(
                candidate, binder, dict(self.facts, sdkSha256='other')):
            self.fail()

    def test_archive_checks_whole_image_names_and_content(self):
        archive = self.root / 'cli.zip'
        members = {'a': trial.digest(b'1')}
        for names in (['a'], ['a', 'b'], ['a', 'a']):
            with ZipFile(archive, 'w') as z:
                z.writestr('a', b'1')
                if names == ['a', 'a']:
                    with self.assertWarns(UserWarning):
                        z.writestr('a', b'1')
                elif len(names) > 1:
                    z.writestr('b', b'2')
            with self.assertRaisesRegex(ValueError, 'compiler ZIP'):
                trial.check_archive(archive, members)
            with patch.object(trial, 'ARCHIVE', trial.digest(archive.read_bytes())):
                if len(names) == 1:
                    trial.check_archive(archive, members)
                with self.assertRaisesRegex(ValueError, 'entries'):
                    trial.check_archive(archive, members if len(names) > 1 else {'a': 'wrong'})

    def test_require_retained_sources_and_terms(self):
        folder = self.root / 'native'
        folder.mkdir()
        selection = self.root / 'cli.zip'
        with ZipFile(selection, 'w') as z:
            for name in ('LICENSE.TXT', 'OSMFEULA.txt'):
                z.writestr(name, b'terms')
                (folder / name).write_bytes(b'terms')
        (folder / 'receipt.json').write_bytes(b'{"changes":[]}')
        (folder / 'wixnative.exe').write_bytes(b'inert')
        work = self.root / 'work'
        work.mkdir()
        for i in range(143):
            for base in (folder, work):
                (base / str(i)).write_bytes(b'source')
        sdk = SimpleNamespace(original=lambda path, pin: BytesIO(path.read_bytes()))
        native = SimpleNamespace(cli=SimpleNamespace(sdk=sdk, SELECTION='s'), REPORT='r', IMAGE='i',
                                 prepare=lambda archive, destination: (None, []))
        args = native, selection, folder, work
        self.assertEqual(trial.native_inputs(*args), b'inert')
        for name in ('LICENSE.TXT', 'OSMFEULA.txt', '10'):
            path = folder / name
            original = path.read_bytes()
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'sources or terms'):
                trial.native_inputs(*args)
            path.write_bytes(original)
        (folder / '10').unlink()
        with self.assertRaisesRegex(ValueError, 'file set'):
            trial.native_inputs(*args)

    def test_inert_windows_templates(self):
        facts = trial.fixture_inputs(binding, self.root)
        self.assertEqual(facts['x64']['package'], '{A9E125EB-7D18-5E1B-B75E-DCD4542C3819}')
        self.assertEqual(facts['arm64']['package'], '{94794AA6-37FA-5E33-826A-0284998B6E93}')

    def test_fixture_hashes_and_database_checked_separately(self):
        facts = {arch: dict(architecture=arch) for arch in ('x64', 'arm64')}
        with patch.object(trial, 'FIXTURES', binding.canonical(facts)):
            results = {k: dict(v, sha256='a'*64, repeatedSha256='a'*64) for k, v in facts.items()}
            trial.check_targets(binding, results)
            for change in (dict(sha256='b'*64), dict(sha256='x', repeatedSha256='x'), dict(package='other')):
                with self.assertRaises(ValueError):
                    trial.check_targets(binding, dict(results, x64=dict(results['x64'], **change)))
            with self.assertRaisesRegex(ValueError, 'target'):
                trial.check_targets(binding, dict(x64=results['x64']))

    def test_exact_build_receipt_and_reversible_msi_required(self):
        receipt = self.root / 'build.json'
        image = self.root / 'prototype.msi'
        record = self.expected
        image.write_bytes(self.rebuilt)
        facts = dict(record['expectedRecipe'], packageCode=record['expectedPackageCode'],
                     sha256=record['expectedSha256'], repeatedSha256=record['expectedSha256'])
        receipt.write_bytes(json.dumps(facts).encode())
        with patch.object(trial, 'BUILD', trial.digest(receipt.read_bytes())):
            self.assertEqual(trial.readback(self.root, record)['packageCodeOffset'], 6)
            image.write_bytes(self.rebuilt + b'other')
            with self.assertRaisesRegex(ValueError, 'MSI'):
                trial.readback(self.root, record)
            receipt.write_bytes(receipt.read_bytes() + b' ')
            with self.assertRaisesRegex(ValueError, 'receipt'):
                trial.readback(self.root, record)
            receipt.write_bytes(json.dumps(facts).encode())
            with self.assertRaisesRegex(ValueError, 'facts'):
                trial.readback(self.root, dict(record, expectedPackageCode='other'))

    def test_guest_required_before_input_access(self):
        for platform, ci in (('linux', ''), ('win32', 'true')):
            with patch.object(trial.sys, 'platform', platform), patch.dict(trial.os.environ, CI=ci):
                with self.assertRaisesRegex(ValueError, 'VM required'):
                    trial.replay(None, None, None, [self.root], self.root)

"""Portable controls for the compiler-only synthetic MSI build."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import wix_sdk_bind as bind
import wix_sdk_build as sdk


class BindingTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)

    def test_synthetic_files_and_recipe_stable_by_target(self):
        a, b, arm = [bind.fixture(self.root / label, arch, 'a'*64)[0]
                     for label, arch in [('first', 'x64'), ('repeat', 'x64'), ('arm', 'arm64')]]
        self.assertEqual(a, b)
        self.assertEqual(len(a['inputs']), 13)
        self.assertNotEqual(a['product'], arm['product'])
        self.assertNotEqual(a['package'], arm['package'])
        other, _ = bind.fixture(self.root/'new-compiler', 'x64', 'b'*64)
        self.assertNotEqual(a['package'], other['package'])

    def test_unreviewed_template_is_rejected_before_binding(self):
        with patch.object(bind.wix_microsoft, 'TEMPLATES', {'x64': '0'*64}), \
                patch.object(bind.subprocess, 'run') as invoke:
            with self.assertRaisesRegex(ValueError, 'installer source'):
                bind.compile_one(self.root/'changed', 'x64', self.root, bind.BINDER)
            invoke.assert_not_called()

    def test_no_merge_library_in_reduced_runtime(self):
        raw = sdk.deps(self.root, binder=True)
        self.assertNotIn(b'mergemod', raw)
        self.assertEqual(raw.count(b'wixnative.exe'), 3)

    def test_binder_omits_subdirectories_and_rejects_altered_files_and_merge_assets(self):
        path = self.root / 'sdk.zip'
        names = ['wix.exe', 'wixnative.exe', 'wix.exe.config', 'x64/burn.exe', *[f'{i}.dll' for i in range(31)]]
        files = {bind.HOST + name: sdk.sha(b'input') for name in names}
        with ZipFile(path, 'w') as archive:
            for name in files:
                archive.writestr(name, b'input')
        report = dict(sha256=bind.build.digest(path), files=files)
        selected = bind.extract(path, report, self.root/'tools')
        self.assertEqual(len(selected), 34)
        for name in ('cubes/darice.cub', 'mergemod.dll', 'wix.exe'):
            with self.subTest(name=name), patch.dict(files, {bind.HOST+name: '0'*64}), self.assertRaises(ValueError):
                bind.extract(path, report, self.root/'reject')
        path.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'Different SDK archive'):
            bind.extract(path, report, self.root/'unused')

    def test_branding_platform_and_package_are_required(self):
        facts = dict(architecture='arm64', package='code')
        summary = {6: bind.wix_sdk_text.NOTICE, 7: 'Arm64;1033', 9: 'code', 18: 'WiX Dev Build (6.0.2.0)'}
        bind.check_summary(facts, summary)
        for key, changed in [(6, 'old comment'), (7, 'x64;1033'), (9, 'other'), (18, '[AssemblyProduct] (6.0.2.0)')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                bind.check_summary(facts, {**summary, key: changed})

    def test_all_validation_keys_and_only_empty_descriptions(self):
        rows = [dict(Table='File', Column=str(i), Description='') for i in range(106)]
        bind.check_descriptions(rows)
        for changed in (rows[:-1], rows[:-1] + rows[:1], rows[1:] + [dict(rows[0], Description='old')]):
            with self.assertRaisesRegex(ValueError, 'validation rows'):
                bind.check_descriptions(changed)

    def test_changed_compiler_is_never_invoked(self):
        with patch.object(bind, 'extract', return_value={}), patch.object(bind, 'compile_one') as compiler:
            with self.assertRaisesRegex(ValueError, 'compiler digest'):
                bind.qualify(None, None, self.root)
            compiler.assert_not_called()

    @patch.object(bind, 'BINDER', bind.canonical({}))
    def test_repeat_mismatch_fails_build(self):
        with patch.object(bind, 'extract', return_value={}), patch.object(bind, 'compile_one', side_effect=[
                dict(sha256='a'*64), dict(sha256='b'*64)]):
            with self.assertRaisesRegex(ValueError, 'compilations differ'):
                bind.qualify(None, None, self.root)

    def test_pinned_windows_sdk_notices_refuse_mixed_or_partial_downloads(self):
        def compress(data):
            return sdk.zlib.compress(data)[2:-4]

        license_text = compress(b'license')
        archive = license_text + b'header' + compress(b'notices')
        bounds = (0, len(license_text)-1, len(license_text)+6, len(archive)-1, 200)
        inputs = {'sample': (*bounds, sdk.sha(archive), sdk.sha(b'notices'))}
        with (patch.object(sdk, 'SDK_TEXTS', inputs), patch.object(sdk, 'SDK_LICENSE', sdk.sha(b'license')),
              patch.object(sdk, 'urlopen') as fetch):
            response = fetch.return_value.__enter__.return_value
            response.headers = {'Content-Range': f'bytes 0-{len(archive)-1}/200'}
            response.status = 206
            response.read.return_value = archive
            sdk.windows_texts(self.root)
            folder = self.root/'notices/windows-sdk-sample'
            self.assertEqual((folder/'LICENSE.txt').read_bytes(), b'license')
            self.assertEqual((folder/'ThirdPartyNotices.txt').read_bytes(), b'notices')
            response.read.return_value = archive[:-1]
            with self.assertRaisesRegex(ValueError, 'archive bytes'):
                sdk.windows_texts(self.root)
            response.status = 200
            with self.assertRaisesRegex(ValueError, 'byte range'):
                sdk.windows_texts(self.root)

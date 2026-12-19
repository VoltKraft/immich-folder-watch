"""Portable controls for the distinction between the SDK layouts and actual product evidence."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import private_receipts as review


class PrivateReceipts(unittest.TestCase):
    def setUp(self):
        self.extra = {f'host{i}/mergemod.dll': str(i % 5) for i in range(14)}
        self.reduced = {'common': 'same', review.DEPS: 'reduced'}
        self.full = {**self.reduced, **self.extra, review.DEPS: 'full'}

    def test_only_the_deps_file_changes_between_layouts(self):
        self.assertEqual(review.compare_layouts(self.full, self.reduced), self.extra)
        for key, value in [('common', 'changed'), (review.DEPS, 'full'), ('extra', 'file')]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'dependency list'):
                review.compare_layouts(self.full, {**self.reduced, key: value})

    def test_reject_renamed_validation_input_or_collapsed_architectures(self):
        extra = dict(self.extra)
        del extra['host0/mergemod.dll']
        for key, value in [('unused.dll', '0'), ('host0/mergemod.dll', '6')]:
            with self.assertRaisesRegex(ValueError, 'ICE'):
                review.compare_layouts({**self.reduced, **extra, key: value}, self.reduced)
        with self.assertRaisesRegex(ValueError, 'ICE'):
            review.compare_layouts(self.full, {**self.reduced, 'cubes/darice.cub': '1'})

    def test_equal_packaged_files_do_not_cover_other_compiler_changes(self):
        record = dict(native={}, managed={}, binding={'compilerFiles': 34})
        for key in ('managed', 'native'):
            with patch.object(review, 'verify', side_effect=[self.full, self.reduced]), \
                    self.assertRaisesRegex(ValueError, 'compilation'):
                review.compare(record, {**record, key: {'other': 1}})

    def test_normalized_hash_is_independently_pinned(self):
        for reduced in (False, True):
            package = dict(id=review.sdk.ID, version=review.sdk.VERSION, files={},
                           sha256=review.FULL if reduced else review.candidate.PRIVATE_SDK)
            record = dict(package=package, sourceRevision=review.sdk.WIX_REVISION,
                          sourceSha256=review.sdk.WIX_SOURCE)
            with patch.object(review.sdk, 'verify_layout'), self.assertRaisesRegex(ValueError, 'identity'):
                review.verify(record, reduced)

    def test_require_the_reviewed_build_host_and_each_target_environment(self):
        record = dict(native={arch: dict(versions=dict(
            UCRTVERSION='10.0.26100.0', WINDOWSSDKVERSION='10.0.26100.0', VCTOOLSVERSION='14.52.37025',
            VSCMD_ARG_HOST_ARCH='x64', VSCMD_ARG_TGT_ARCH=arch)) for arch in review.sdk.ARCHES})
        review.hosted_build(review.HOST, record)
        for key in review.HOST:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'Visual Studio'):
                review.hosted_build({**review.HOST, key: 'other'}, record)
        for arch, data in record['native'].items():
            for key in data['versions']:
                with patch.dict(data['versions'], {key: 'other'}), self.assertRaisesRegex(ValueError, 'native SDK'):
                    review.hosted_build(review.HOST, record)

    def test_starter_requires_the_same_kernel_import_library_as_the_guard(self):
        for arch, libs in review.STARTER_LIBS.items():
            imports = {'kernel32.dll': ['ExitProcess']}
            expected = {**libs, 'kernel32.lib': review.process_guard.LIBRARIES[arch]['kernel32.lib']}
            record = dict(imports=imports, windowsSdk='10.0.26100.0', sdkImportLibrarySha256=expected)
            self.assertEqual(review.check_starter(arch, record, imports), expected)
            for key in expected:
                with patch.dict(expected, {key: 'other'}), self.assertRaisesRegex(ValueError, 'starter'):
                    review.check_starter(arch, record, imports)
            with self.assertRaisesRegex(ValueError, 'starter'):
                review.check_starter(arch, record, {})

    def test_new_starter_no_longer_uses_the_shell_import_library(self):
        for arch, libs in review.STARTER_LIBS.items():
            imports = review.starter.IMPORTS
            expected = {'user32.lib': libs['user32.lib'],
                        'kernel32.lib': review.process_guard.LIBRARIES[arch]['kernel32.lib']}
            record = dict(imports=imports, windowsSdk=review.process_guard.SDK, sdkImportLibrarySha256=expected)
            self.assertEqual(review.check_starter(arch, record, imports, legacy=False), expected)
            with patch.dict(expected, libs), self.assertRaisesRegex(ValueError, 'starter'):
                review.check_starter(arch, record, imports, legacy=False)

    def test_compare_every_link_and_native_resource_with_both_archives(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            payload = folder / 'windows-payload-arm64'
            linked = folder / 'private-rust-msi-arm64-experimental'
            selected = []
            for name in ('process-guard/compiler.json', 'process-guard/process-guard.dll',
                         'message-resource/compiler.json', 'message-resource/ImmichFolderWatchMessages.dll',
                         'prototype.msi', 'sdk.json', 'host.json', 'build.json'):
                if '/' in name:
                    dirs = (folder / 'windows-compiler-arm64', payload)
                else:
                    dirs = (folder / 'windows-linked-arm64', linked)
                for directory in dirs:
                    path = directory / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_text(name)
                selected.append(path)
            self.assertEqual(len(review.native_inputs(folder, 'arm64', payload, linked)), 3)
            import shutil
            support = folder / 'windows-support-arm64'
            compiler = folder / 'windows-compiler-arm64'
            (compiler / 'prototype-worker').mkdir()
            for name in [review.starter.BINARY, 'launcher-compiler.json']:
                (compiler / 'prototype-worker' / name).write_text(name)
            shutil.copytree(compiler, support)
            review.native_inputs(folder, 'arm64', payload, linked, gnu=True)
            (support / 'prototype-worker' / 'launcher-compiler.json').write_text('different')
            with self.assertRaisesRegex(ValueError, 'support archive'):
                review.native_inputs(folder, 'arm64', payload, linked, gnu=True)
            for path in selected:
                original = path.read_bytes()
                path.write_bytes(b'changed')
                with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'Different'):
                    review.native_inputs(folder, 'arm64', payload, linked)
                path.write_bytes(original)

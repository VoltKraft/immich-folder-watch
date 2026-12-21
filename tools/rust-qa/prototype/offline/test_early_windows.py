"""Synthetic checks for the historical readback. No candidate downloads needed."""
import io
from pathlib import Path
import runpy
import sys
import unittest
from unittest.mock import patch
import zipfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
audit = runpy.run_path(str(HERE / 'early_windows.py'))
sys.path.pop(0)


class EarlyWindows(unittest.TestCase):
    def test_require_the_original_snapshot_before_opening_files(self):
        with self.assertRaisesRegex(ValueError, 'snapshot'):
            audit['review'](b'{}', None, None)

    def test_import_names_do_not_replace_runtime_or_ordinal_categories(self):
        libraries = {'Kernel32.DLL': ['Sleep', 'sleep', '#1'],
                     'vcruntime140.dll': ['memcpy'], 'api-ms-win-crt-runtime-l1-1-0.dll': ['exit']}
        reference = {(dll.lower(), symbol) for dll, names in libraries.items() for symbol in names}
        reference.remove(('kernel32.dll', 'sleep'))
        self.assertEqual(audit['classify'](libraries, reference),
                         dict(sameName=1, other=1, ordinal=1, vc=1, ucrt=1))

    def test_x64_worker_lock_is_not_a_compiler_receipt(self):
        path = audit['IMAGES']['worker'][0]
        target = 'x86_64-pc-windows-msvc'
        units = [dict(package=name, kinds=['lib'], compiledFor=[target])
                 for name in ('windows-link v0.2.1', 'windows-sys v0.61.2')]
        doc = dict(compilerUnits=dict(binary=Path(path).name, target=target, units=units))
        self.assertEqual(audit['check_unit'](doc, target, 'x86_64', path), 'windows-link')
        units.append(dict(package='windows_x86_64_msvc v0.52.6', kinds=['lib'], compiledFor=[target]))
        with self.assertRaisesRegex(ValueError, 'worker libraries'):
            audit['check_unit'](doc, target, 'x86_64', path)

    def test_host_unit_does_not_prove_target_compilation(self):
        path = audit['IMAGES']['editor'][0]
        target = 'aarch64-pc-windows-msvc'
        unit = dict(package='windows_aarch64_msvc v0.52.6', kinds=['lib'], compiledFor=['host'])
        doc = dict(compilerUnits=dict(binary=Path(path).name, target=target, units=[unit]))
        with self.assertRaisesRegex(ValueError, 'compiled'):
            audit['check_unit'](doc, target, 'aarch64', path)
        unit['compiledFor'].append(target)
        self.assertEqual(audit['check_unit'](doc, target, 'aarch64', path), 'compiled-msvc')

    def test_import_builder_and_sdk_are_distinct(self):
        sdk = {'kernel32.lib': '1' * 64}
        generated = {'kernel32.dll': '2' * 64}
        self.assertEqual(audit['helper'](dict(sdkImportLibrarySha256=sdk), 'old'), 'sdk')
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            audit['helper'](dict(sdkImportLibrarySha256=sdk, generatedImportSha256=generated), 'old')
        doc = dict(generatedImportSha256=generated, importBuilderSha256=audit['sha'](b'builder'))
        with patch.dict(audit['helper'].__globals__, blob=lambda revision, path: b'builder'):
            self.assertEqual(audit['helper'](doc, 'new'), 'generated')
            with self.assertRaisesRegex(ValueError, 'builder'):
                audit['helper'](dict(doc, importBuilderSha256='0' * 64), 'new')

    def test_unexpected_and_duplicated_archive_members(self):
        with zipfile.ZipFile(io.BytesIO(), 'w') as archive:
            archive.writestr('program', b'bytes')
            self.assertEqual(audit['members'](archive, ['program']), {'program': audit['sha'](b'bytes')})
            with self.assertWarns(UserWarning):
                archive.writestr('program', b'bytes')
            with self.assertRaisesRegex(ValueError, 'members'):
                audit['members'](archive, ['program'])

    def test_payload_cannot_borrow_a_message_from_another_revision(self):
        with zipfile.ZipFile(io.BytesIO(), 'w') as archive:
            archive.writestr('immich-folder-watch-windows-arm64.zip', b'not opened')
            for path in audit['IMAGES']['messages']:
                archive.writestr(path, b'copy')
            compiler = {path: audit['sha'](b'other') for path in audit['IMAGES']['messages']}
            with self.assertRaisesRegex(ValueError, 'message copy'):
                audit['payload'](archive, compiler, 'old', {})

    def test_require_the_source_pin_in_a_private_link_workflow(self):
        command = b'python candidate.py artifacts/payload $sdk --private'
        with patch.dict(audit['downstream'].__globals__, blob=lambda revision, path: command):
            with self.assertRaisesRegex(ValueError, 'WiX'):
                audit['downstream']('rev')
            command += b'\n' + audit['WIX'].encode()
            self.assertEqual(audit['downstream']('rev'), 'source')


if __name__ == '__main__':
    unittest.main()

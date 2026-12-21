"""Regression cases for the private cross-build. No compiler or Windows host needed."""
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch

import wix_mingw as w


class NativeTests(unittest.TestCase):
    def test_assignment_keeps_original_position_and_pointer_type(self):
        before = 'jump();\n    const T *obj = find();\nend:\n'
        self.assertEqual(w.separate(before, [2]), 'jump();\n    const T *obj; obj = find();\nend:\n')
        with self.assertRaises(ValueError):
            w.separate(before, [1])

    def test_replacements_require_one_match(self):
        for text in ['x', 'old old']:
            with self.assertRaisesRegex(ValueError, 'one source match'):
                w.replace(text, 'old', 'new')

    def test_bad_zip_rejected_before_extraction(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'cli.zip'
            path.write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError, 'archive SHA-256'):
                w.prepare(path, Path(tmp))
            self.assertEqual(list(Path(tmp).iterdir()), [path])

    def test_output_requires_checked_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, 'Unauthenticated'):
                w.retain(root, root / 'missing', root / 'test', b'{}')
            self.assertFalse((root / 'test').exists())

    def test_no_external_link_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaisesRegex(ValueError, 'External link input'):
                w.link_inputs('ld.lld: Reading ../external.lib', {}, root / 'llvm', root, [])

    def test_no_duplicate_input_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ['a', 'b']:
                (root / name).mkdir()
                (root / name / 'crt.o').write_bytes(b'test')
            with self.assertRaisesRegex(ValueError, 'Ambiguous input'):
                w.link_inputs('ld.lld: Reading a/crt.o\nld.lld: Reading b/crt.o', {}, root, root, [])

    def test_image_shape_does_not_replace_import_check(self):
        raw = bytearray(512)
        raw[:2] = b'MZ'
        struct.pack_into('<I', raw, 60, 64)
        struct.pack_into('<4sHH', raw, 64, b'PE\0\0', 0x8664, 4)
        struct.pack_into('<H', raw, 88, 0x20b)
        struct.pack_into('<HH', raw, 88+68, 3, 0x4140)
        raw.extend('smartcab extractcab enumcab certhashes'.encode('utf-16le'))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'fake.exe'
            path.write_bytes(raw)
            with patch.object(w.gnu, 'pe_imports', return_value={'VCRUNTIME140.dll': []}):
                with self.assertRaisesRegex(ValueError, 'Unexpected native imports'):
                    w.inspect(path)
            struct.pack_into('<I', raw, 88+112+13*8, 1)
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, 'delayed imports'):
                w.inspect(path)
            struct.pack_into('<H', raw, 88+70, 0x0140)
            path.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, 'CFG'):
                w.inspect(path)


class CombinedTests(unittest.TestCase):
    def test_exactly_the_two_reviewed_changes(self):
        import wix_mingw_cli as combined
        old = {'wixnative.exe': 'msvc', 'wix.exe.config': 'old', 'wix.exe': 'same'}
        new = dict(old, **{'wixnative.exe': w.IMAGE, 'wix.exe.config': w.cli.CONFIG})
        with patch.object(combined.binding, 'BINDER', combined.binding.canonical(old)), \
                patch.object(combined, 'BINDER', combined.binding.canonical(new)):
            self.assertEqual(combined.check(new, old), ['wix.exe.config', 'wixnative.exe'])
            for changed in [old, dict(new, extra='unknown'), dict(new, **{'wix.exe': 'changed'})]:
                with self.assertRaisesRegex(ValueError, 'alternative compiler'):
                    combined.check(changed, old)
            with self.assertRaisesRegex(ValueError, 'original compiler'):
                combined.check(new, new)

    def test_no_binding_outside_guest(self):
        import wix_mingw_cli as combined
        with patch.object(combined.platform, 'machine', return_value='arm64'):
            with self.assertRaisesRegex(ValueError, 'Windows x64'):
                combined.fixtures(None, None, {})

    def test_fixture_repeat_mismatch_stops(self):
        import wix_mingw_cli as combined
        with patch.object(combined, 'os', name='os') as system, \
                patch.object(combined.platform, 'machine', return_value='AMD64'), \
                patch.object(combined, 'inventory'), patch.object(combined, 'check'), \
                patch.object(combined.binding, 'compile_one', side_effect=[{'sha256': 'x'}, {'sha256': 'y'}]):
            system.name = 'nt'
            with self.assertRaisesRegex(ValueError, 'Different synthetic packages for x64'):
                combined.fixtures(Path(), None, {})

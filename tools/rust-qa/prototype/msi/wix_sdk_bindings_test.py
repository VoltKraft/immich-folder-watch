"""Inert controls for the windows-sys constants and their MIT notice."""
from io import BytesIO
import tarfile
import unittest
from unittest.mock import patch

import wix_sdk_bindings as bindings


class BindingTests(unittest.TestCase):
    def test_numeric_literals_preserve_windows_types(self):
        for name, kind, number, expected in (
                ('BS_COMMANDLINK', 'i32', '21i32', '#define BS_COMMANDLINK (21L)'),
                ('EXAMPLE', 'u32', '321u32', '#define EXAMPLE (321)'),
                ('FACILITY_WIN32', 'FACILITY_CODE', '12u32', '        internal const ushort FACILITY_WIN32 = (ushort)12U;')):
            module = f'pub const {name}: {kind} = {number};\n'.encode()
            self.assertEqual(bindings.declaration(module, name), expected)
            with self.assertRaises(ValueError):
                bindings.declaration(module * 2, name)

    def test_refuse_expression_mismatch_and_overflow(self):
        for data in (b'1u32 + 2u32', b'65536u32', b'-1i32', b'1u16'):
            with self.assertRaises(ValueError):
                bindings.declaration(b'pub const FACILITY_WIN32: u32 = ' + data + b';', 'FACILITY_WIN32')

    def test_archive_and_license_pins_and_preserved_guards(self):
        with self.assertRaisesRegex(ValueError, 'archive'):
            bindings.inputs(b'untrusted')
        module = b'pub const DEMO: i32 = 125i32;\n'
        buf = BytesIO()
        with tarfile.open(fileobj=buf, mode='w:gz') as tree:
            for name, data in [('license-mit', b'MIT'), ('src/Windows/Win32/UI/mod.rs', module)]:
                entry = tarfile.TarInfo('windows-sys-0.61.2/' + name)
                entry.size = len(data)
                tree.addfile(entry, BytesIO(data))
        source = b'// credit\n#ifndef DEMO\nold\n#endif\n'
        result = source.replace(b'old', b'#define DEMO (125)')
        raw = buf.getvalue()
        with patch.multiple(bindings, CRATE=bindings.sha(raw), SITES={'a.h': [(3, 'DEMO', 'UI')]},
                            ORIGINAL={'a.h': bindings.sha(source)}, EDITED={'a.h': bindings.sha(result)}):
            with self.assertRaisesRegex(ValueError, 'notice'):
                bindings.inputs(raw)
            with patch.object(bindings, 'MIT', bindings.sha(b'MIT')):
                files, changes = {'a.h': source}, {}
                bindings.regenerate(files, changes, raw)
                self.assertEqual(files, {'a.h': result, bindings.NOTICE: b'MIT'})
                self.assertEqual(changes['a.h']['generated'], [dict(line=3, name='DEMO', module='UI')])
                with self.assertRaisesRegex(ValueError, 'Unexpected source'):
                    bindings.regenerate({'a.h': result}, {}, raw)

    def test_patch_aliases_keep_wix_names_and_unsigned_values(self):
        for name, public, number in [('PATCH_OPTION_USE_LXZ_B', 'PATCH_OPTION_USE_LZX_B', 2),
                                     ('ERROR_PATCH_IMAGEHLP_FALURE', 'ERROR_PATCH_IMAGEHLP_FAILURE', 3222155526)]:
            data = f'pub const {public}: u32 = {number}u32;\n'.encode()
            result = bindings.declaration(data, name)
            self.assertEqual(result, f'        internal const uint {name} = {number}U;')
            row = f'        internal const uint {name} = 0x{number:08X};'.encode()
            bindings.check_original(row, name, result, bindings.PATCH)
            with self.assertRaisesRegex(ValueError, 'value'):
                bindings.check_original(row, name, result + '0', bindings.PATCH)
            with self.assertRaisesRegex(ValueError, 'declaration'):
                bindings.check_original(row, public, result, bindings.PATCH)

    def test_enum_and_locale_types(self):
        for name, key, value, row, expected in (
                ('PatchSymbolReserved', bindings.SYMBOL, 2147483648, b'        PatchSymbolReserved = 0x80000000,',
                 '        PatchSymbolReserved = 2147483648U,'),
                ('MUI_LANGUAGE_ID', bindings.LOCALE, 4, b'#define MUI_LANGUAGE_ID   0x4', '#define MUI_LANGUAGE_ID (4)')):
            data = f'pub const {bindings.ALIASES.get(name, name)}: u32 = {value}u32;'.encode()
            self.assertEqual(bindings.declaration(data, name), expected)
            bindings.check_original(row, name, expected, key)
            for different in (data.replace(b'u32', b'i32'), data.replace(str(value).encode(), b'4294967296')):
                with self.assertRaises(ValueError):
                    bindings.declaration(different, name)

    def test_omit_only_xml_text(self):
        lines = [b'    /// <summary>', b'    /// Description', b'    /// </summary>']
        with patch.object(bindings, 'SUMMARIES', (2,)):
            bindings.omit_summaries(lines)
            self.assertEqual(lines, [b'    /// <summary>', b'    ///', b'    /// </summary>'])
            for row in (b'    /// </summary>', b'    // ordinary', b'code /// text', b'/// '):
                with self.assertRaisesRegex(ValueError, 'commentary'):
                    bindings.omit_summaries([b'', row])

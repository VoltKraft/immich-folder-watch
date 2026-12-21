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

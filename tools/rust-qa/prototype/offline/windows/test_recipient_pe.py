"""Inert inputs for the operator's Windows file check."""
import io
import unittest
from zipfile import ZipFile

import recipient_pe as reader


class LocalImages(unittest.TestCase):
    HEADER = 'image: file format pei-x86-64\nEntry d 0000000000000000 00000000 Delay Import Directory\n'

    def test_imports_and_resource_only(self):
        self.assertEqual(reader.table(self.HEADER, {})['imports'], [])
        name = 'api-ms-win-crt-math-l1-1-0.dll'
        output = self.HEADER + '  DLL Name: KERNEL32.dll\n  DLL Name: ' + name + '\n'
        result = reader.table(output, {'kernel32.dll': [], name: []})
        self.assertEqual(result['crtContracts'], [name])
        self.assertEqual(result['imports'], [name, 'kernel32.dll'])

    def test_rejects_different_imports_delay_tables_and_runtime(self):
        ordinary = 'DLL Name: kernel32.dll\n'
        for output, expected in [(self.HEADER + ordinary, {}), (self.HEADER, ['kernel32.dll']),
                                 (self.HEADER + ordinary * 2, ['kernel32.dll'] * 2),
                                 (self.HEADER.replace('00000000 ', '00000001 '), {}),
                                 (self.HEADER.replace('x86-64', 'i386'), {})]:
            with self.subTest(output=output), self.assertRaises(ValueError):
                reader.table(output, expected)
        for runtime in ['VCRUNTIME140.dll', 'MSVCP140.dll', 'ucrtbase.dll', 'msvcr100.dll', 'concrt140.dll']:
            with self.subTest(runtime=runtime), self.assertRaisesRegex(ValueError, 'runtime'):
                reader.table(self.HEADER + 'DLL Name: ' + runtime + '\n', [runtime])

    def test_complete_match_in_raw_and_expanded_bytes(self):
        reference = {b'original binary' * 100}
        image = b'prefix' + next(iter(reference)) + b'suffix'
        with self.assertRaisesRegex(ValueError, 'complete WiX'):
            reader.scan(image, reference)
        stream = io.BytesIO()
        with ZipFile(stream, 'w', compression=8) as z:
            z.writestr('renamed.txt', image)
        raw = stream.getvalue()
        reader.scan(raw, reference)
        with self.assertRaisesRegex(ValueError, 'complete WiX'):
            reader.unpack(raw, reference)
        self.assertEqual(reader.unpack(raw, {b'other'}), {'renamed.txt': image})

    def test_rejects_different_revision_before_input_access(self):
        with self.assertRaisesRegex(ValueError, 'revision'):
            reader.inspect('a' * 40, None, dict(revision='a' * 40), dict(revision='b' * 40), None)

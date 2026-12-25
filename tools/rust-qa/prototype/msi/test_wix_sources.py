"""Portable controls for the WiX text selection, without any vendor archive or compiler."""
from pathlib import Path
import struct
import tempfile
import unittest
from xml.etree import ElementTree as ET

import wix_sources as sources


class WixSourceTests(unittest.TestCase):
    def test_string_table_indices_offsets_and_long_values(self):
        long = b'x' * 128
        count, data = sources.error_table(b'\xef\xbb\xbf; test\n\n2102=' + long + b'\n2101=a=b\n')
        self.assertEqual(count, 2)
        self.assertEqual(struct.unpack_from('<III', data, 157), (2, 2, 0))
        values = struct.unpack_from('<I', data, 176 + 8 * count)[0]
        self.assertEqual(values, 196 + 13 * count)
        self.assertEqual(data[values:], b'\x01\x03a=b\x01\x80\x01' + long)
        for i in range(count):
            index, = struct.unpack_from('<I', data, 176 + i * 4)
            offset, = struct.unpack_from('<I', data, 176 + count * 4 + i * 4)
            name = data[196 + offset:196 + offset + 13]
            self.assertEqual(name[0], 8)
            key = name[1:9].decode('utf-16le')
            self.assertEqual((index, struct.unpack('<I', name[-4:])[0]),
                             {'2101': (0x7c5497c7, 0), '2102': (0x7c5497c4, 5)}[key])

    def test_reject_ambiguous_strings(self):
        for text in (b'2101=test\n2101=changed', b'011=short', b'x234=text', b'2101=' + b'x' * 16384):
            with self.subTest(data=text[:15]), self.assertRaises(ValueError):
                sources.error_table(text)

    def test_preserve_prolog_notice_when_restoring_redirects(self):
        header = b'<?xml version="1.0"?>\n<!-- Test. Microsoft Reciprocal License. -->\n'
        source = header + b'<configuration><runtime/></configuration>'
        with tempfile.TemporaryDirectory() as work:
            config = Path(work) / 'wix.exe.config'
            config.write_bytes(source)
            sources.sdk.apply_bindings(config, {'library': {'token': 'a' * 16}}, {'library': '1.0.0.0'})
            generated = config.read_bytes()
        restored = sources.with_notice(source, generated)
        self.assertTrue(restored.startswith(header))
        self.assertEqual(ET.tostring(ET.fromstring(restored)), ET.tostring(ET.fromstring(generated)))
        self.assertIn(b'newVersion="1.0.0.0"', restored)

    def test_reject_missing_or_repeated_header(self):
        clear = b'<configuration></configuration>'
        covered = b'<!-- Microsoft Reciprocal License -->' + clear
        for before, after in ((clear, clear), (covered, covered), (covered, b''), (covered, clear * 2)):
            with self.subTest(before=before, after=after), self.assertRaises(ValueError):
                sources.with_notice(before, after)

    def test_keep_only_source_text(self):
        sources.check_texts({'src/source.cs': b'\xef\xbb\xbf// source\n', 'LICENSE.TXT': b'License'})
        for name, value in [('stub.ico', b'icon'), ('Errors.resources', b'payload'), ('tool.dll', b'MZ'),
                            ('file.txt', b'\xff'), ('file.cs', b'MZ\0'), ('../x.h', b'x'),
                            ('/x.h', b'x'), (r'..\x.h', b'x')]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                sources.check_texts({name: value})

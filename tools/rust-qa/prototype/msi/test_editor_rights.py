"""Portable controls for relocated Fontations tables, independent of the candidate archives."""
import io
import json
import struct
import tarfile
import unittest

import editor_rights as rights


class FontDataTests(unittest.TestCase):
    def setUp(self):
        self.base = 0x140012000
        self.scripts = [dict(name='Book', std_chars='ø', tag='TEST', group=2, hint_top_to_bottom=False,
                             blues=[('Ŷ', 'TOP | LONG')])]
        self.styles = [('Book', 0, ''), ('Bold', 0, 'wght')]
        self.data = bytearray(172)
        self.data[160:] = 'BookBoldøŶ'.encode()
        ptr = self.base + 160
        struct.pack_into('<6Q4sBB', self.data, 0, ptr, 4, ptr + 8, 2, self.base + 56, 1, b'Test', 2, 0)
        struct.pack_into('<QQH', self.data, 56, ptr + 10, 2, 66)
        struct.pack_into('<4QB4s', self.data, 80, ptr, 4, self.base, 0, 0, bytes(4))
        struct.pack_into('<4QB4s', self.data, 120, ptr + 4, 4, self.base, 1, 1, b'wght')

    def check(self, data):
        return rights.verify_copy(data, self.base, 0, self.scripts, self.styles)

    def test_relocated_strings_and_links(self):
        self.assertEqual(self.check(self.data), 80)
        with self.assertRaisesRegex(ValueError, 'linked style array'):
            self.check(self.data + self.data[80:120])

    def test_utf8_bytes_and_addresses(self):
        for offset in (0, 16, 24, 56, 64, 170):
            with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, 'UTF-8'):
                changed = self.data.copy()
                changed[offset] ^= 1
                self.check(changed)

    def test_zone_and_script_properties(self):
        for offset in (32, 40, 48, 52, 53, 72):
            with self.subTest(offset=offset), self.assertRaises(ValueError):
                changed = self.data.copy()
                changed[offset] ^= 1
                self.check(changed)

    def test_feature_must_point_at_the_correct_script(self):
        for offset in (136, 144, 152, 153):
            with self.subTest(offset=offset), self.assertRaisesRegex(ValueError, 'style class'):
                changed = self.data.copy()
                changed[offset] ^= 1
                self.check(changed)

    def test_negative_pointers_do_not_index_the_tail(self):
        struct.pack_into('<Q', self.data, 16, self.base - 4)
        with self.assertRaisesRegex(ValueError, 'UTF-8'):
            self.check(self.data)

    def test_range_overlap_and_marks(self):
        scripts = [dict(name='A', base_ranges=[(10, 12)], non_base_ranges=[(9, 10)]),
                   dict(name='B', base_ranges=[(9, 13)], non_base_ranges=[(12, 14)])]
        styles = [('A', 0, ''), ('B extras', 1, 'test'), ('B', 1, '')]
        self.assertEqual(rights.character_ranges(scripts, styles),
                         [(9, 9, 2), (10, 10, 256), (11, 12, 0), (13, 13, 258)])

    def test_signed_lengths_and_exact_count(self):
        buf = io.BytesIO()
        lengths = b'-1, -2, ' + b'1, ' * 254
        members = {'LICENSE-MIT': b'example',
                   'src/tables/glyf/bytecode/opcode.rs': b'const OPCODE_LENGTHS: [i8; 256] = [' + lengths + b'];'}
        with tarfile.open(fileobj=buf, mode='w') as package:
            for name, value in members.items():
                entry = tarfile.TarInfo('read-fonts-0.41.0/' + name)
                entry.size = len(value)
                package.addfile(entry, io.BytesIO(value))
        inputs = {'read-fonts.crate': buf.getvalue(), 'updated-LICENSE-MIT': b'example'}
        for row in (lengths, lengths[1:], lengths[:-3]):
            inputs['ttinterp.c'] = b'opcode_length[256] = {' + row + b'};'
            if row == lengths:
                self.assertEqual(rights.instruction_lengths(inputs), bytes([255, 254] + [1]*254))
            else:
                with self.assertRaisesRegex(ValueError, 'opcode lengths'):
                    rights.instruction_lengths(inputs)

    def test_transformed_opcode_source_needs_a_new_decision(self):
        class Notices:
            def read(self, name):
                return json.dumps({'revision': 'some', 'packages': {
                    'skrifa v0.44.0': {'archiveSha256': rights.INPUTS['skrifa.crate'],
                                      'compilerTree': {'transformations': []}, 'reviewedTopLevelLicense': 'MIT'},
                    'read-fonts v0.41.0': {
                        'archiveSha256': rights.INPUTS['read-fonts.crate'], 'reviewedTopLevelLicense': 'MIT',
                        'sourceProjection': {'archiveSha256': rights.READ_FONTS_KIT},
                        'notices': ['crates/read-fonts-0.41.0/LICENSE-MIT'],
                        'compilerTree': {'transformations': [{'path': 'src/tables/glyf/bytecode/opcode.rs'}]}}
                }})

        with self.assertRaisesRegex(ValueError, 'Different read-fonts source'):
            rights.grants(Notices(), 'some', {})

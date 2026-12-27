"""Portable controls for the outline and blend observations."""
import struct
import unittest
from unittest.mock import patch

import editor_outline as outline


class OutlineTests(unittest.TestCase):
    def test_packed_division_and_mask(self):
        forms = {'sse4_2': [(0, [4], [7])]}
        with patch.object(outline, 'X64', forms):
            code = bytes.fromhex('0fc2c000 0f5ec2 660fdfc3')
            self.assertEqual(outline.x64_sites(code, 'sse4_2')[0]['masks'], [7])
            for pos in (2, 3, 5, 9):
                altered = bytearray(code)
                altered[pos] = 1
                with self.assertRaisesRegex(ValueError, 'blend instruction'):
                    outline.x64_sites(altered, 'sse4_2')

    def test_fallback_requires_inverse_predicate(self):
        code = bytes.fromhex('410fc2cf04 0f5ef1 0f54d3')
        with patch.object(outline, 'X64', {'fallback': [(0, [5], [8])]}):
            self.assertEqual(outline.x64_sites(code, 'fallback')[0]['divisions'], [5])
            with self.assertRaisesRegex(ValueError, 'blend instruction'):
                outline.x64_sites(code.replace(b'\x04', b'\x00'), 'fallback')

    def test_neon_shared_tail(self):
        code = bytearray(0x2f4)
        struct.pack_into('<I', code, 0x248, 0x14000012)
        for start in (0x214, 0x25c):
            words = [0x4e20f400] * 4 + [0x4ea0f400] * 4 + [0x4ea0d400] * 5
            struct.pack_into('<13I', code, start, *words)
        code[0x2a4:0x2a8] = bytes.fromhex('d5daa04e')
        for pos, raw in [(0x298, '94fe366e'), (0x29c, 'f7fe366e'), (0x2b0, '73fe366e'),
                         (0x2c0, '941e754e'), (0x2c4, 'f71e754e'), (0x2f0, '731e754e')]:
            code[pos:pos + 4] = bytes.fromhex(raw)
        self.assertEqual(outline.neon_sites(code)['shared'], 0x290)
        for pos in (0x248, 0x25e, 0x29c, 0x2a4, 0x2f0):
            wrong = code.copy()
            wrong[pos] ^= 0x80
            with self.assertRaisesRegex(ValueError, 'NEON'):
                outline.neon_sites(wrong)

    def test_coordinates_are_resolved_via_complete_source_path(self):
        name = ('/ifw/source/' + outline.GUI + '/' + outline.SKRIFA + '/src/outline/test.rs').encode()
        files = {'test.rs': ['abcd']}

        def read(pointer, line, column):
            buf = struct.pack('<QQII', pointer, len(name), line, column) + name
            return outline.positions(buf, 1024, 30, files)

        self.assertEqual(read(1048, 1, 3), {'test.rs': [[1, 3, 30]]})
        self.assertFalse(read(1049, 1, 3))
        for line, column in [(2, 1), (1, 6), (0, 0)]:
            with self.assertRaisesRegex(ValueError, 'source position'):
                read(1048, line, column)

    def test_all_referenced_headers_required(self):
        doc = '#### sample.c (2020)\nCopyright 2020 FreeType'
        ref = {'source': ['abc/src/sample.c']}
        self.assertEqual(outline.headers(doc, ref)['names'], ['sample.c'])
        with self.assertRaisesRegex(ValueError, 'Missing FreeType'):
            outline.headers(doc, {'source': ['abc/src/file.c']})
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            outline.headers(doc.replace('Copyright', ''), ref)

    def test_extra_patent_terms_not_implied_by_freetype(self):
        doc = ('#### ps.c (2020)\nCopyright Adobe Systems Incorporated\nFreeType '
               'royalty-free patent litigation shall terminate')
        ref = {'source': ['abc/ps.c']}
        self.assertEqual(outline.headers(doc, ref)['adobe'], ['ps.c'])
        for key in ('royalty-free', 'patent litigation', 'shall terminate'):
            with self.assertRaisesRegex(ValueError, 'patent'):
                outline.headers(doc.replace(key, ''), ref)

    def test_signed_call_displacements_and_boundaries(self):
        calls = outline.charstring.calls
        x64 = bytes.fromhex('00e8faffffffe801000000')
        self.assertEqual(list(calls(x64, 'x64', 1, 11)), [(1, 0), (6, 12)])
        self.assertEqual(list(calls(x64, 'x64', 1, 10)), [(1, 0)])
        arm = struct.pack('<III', 0x94000003, 0x97ffffff, 0x14000001)
        self.assertEqual(list(calls(arm, 'arm64', 0, len(arm))), [(0, 12), (4, 0)])

    def test_notice_requires_exact_adobe_terms_and_named_copyright(self):
        grant = 'This software, subject to patent litigation terms, shall terminate.'
        name = 'Copyright 2007-2014 Adobe Systems Incorporated.'
        source = '/*\n * ' + name + '\n * ' + grant + '\n */'
        notice = name + ' See `psintrp.c`.\n' + grant
        outline.charstring.credit('psintrp.c', source, notice)
        with self.assertRaisesRegex(ValueError, 'Adobe terms'):
            outline.charstring.credit('psintrp.c', source, notice.replace('subject', 'changed'))
        with self.assertRaisesRegex(ValueError, 'copyright'):
            outline.charstring.credit('psft.c', source, notice)

    def test_freetype_must_be_named_in_original(self):
        copyright_line = 'Copyright (C) 1996-2023 by David Turner, Robert Wilhelm, and Werner Lemberg.'
        doc = copyright_line + ' See `cffgload.c`.'
        outline.charstring.credit('cffgload.c', copyright_line + ' FreeType project LICENSE.TXT', doc)
        with self.assertRaisesRegex(ValueError, 'FreeType reference'):
            outline.charstring.credit('cffgload.c', copyright_line, doc)


class StackTests(unittest.TestCase):
    def test_stack_ranges_are_bound_to_symbol_names_and_the_next_address(self):
        symbols = [('_10read_fonts2ps3cff5stackNtB2_5Stack3div', 0), ('next', 4)]
        expected = {'x64': {'3div': outline.digest(b'div1')}}
        with patch.object(outline.charstring, 'STACK_CODE', expected):
            record = outline.charstring.stack_code(b'div1other', 'x64', 500, symbols)
            self.assertEqual(record['3div']['offset'], 500)
            for raw, names in [(b'div2', symbols), (b'div1', [symbols[0], ('next', 3)]),
                               (b'div1', [('other5Stack3div', 0), symbols[1]])]:
                with self.assertRaises(ValueError):
                    outline.charstring.stack_code(raw, 'x64', 500, names)

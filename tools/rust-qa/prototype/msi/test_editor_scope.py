"""Portable controls for the additional editor data checks."""
import struct
import unittest

import editor_scope as scope


class EditorScopeTests(unittest.TestCase):
    def setUp(self):
        names = ['C' + str(j) for j in range(30)]
        self.lib = '\n'.join(f'GeneralCategory::{n} => "{n}"' for n in names)
        self.table = '\n'.join('    ' + n + ',' for n in names)
        self.table += '\n(0, 255, GeneralCategory::C1),\n(256, 1114111, GeneralCategory::C2)'
        self.ucd = '0000..00FF ; C1\n0100..10FFFF ; C2'

    def test_equal_blocks_share_offsets_and_keep_last_codepoint(self):
        facts, (index, blocks) = scope.categories(self.ucd, self.table, self.lib)
        self.assertEqual(facts['blocks'], 2)
        self.assertEqual(index, bytes(2) + b'\x00\x01' * 4351)
        self.assertEqual(blocks, bytes([1]) * 256 + bytes([2]) * 256)

    def test_changed_or_overlapping_ucd_is_rejected(self):
        for text in (self.ucd + '\n0001 ; C1', self.ucd.replace('C1', 'C3'), self.ucd.replace('0100', '0101')):
            with self.subTest(text=text), self.assertRaises(ValueError):
                scope.categories(text, self.table, self.lib)

    def test_gap_in_rust_ranges_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'Rust category range'):
            scope.categories(self.ucd, self.table.replace('256,', '257,'), self.lib)

    def test_arm_address_uses_matching_registers(self):
        code = struct.pack('<II', 0xb0000008, 0x91000108 | (77 << 10))
        self.assertEqual(scope.reference('arm64', code, 0x3020, 0), 0x404d)
        with self.assertRaisesRegex(ValueError, 'ADRP'):
            scope.reference('arm64', bytes([9]) + code[1:], 0x3020, 0)

    def test_relative_cursor_table_and_length_are_both_required(self):
        variants = [f'Name{i}' for i in range(36)]
        source = 'pub enum CursorIcon {\n' + '\n'.join('    ' + v + ',' for v in variants) + '\n}'
        names = [('_11cursor_icon10CursorIcon_10egui_winit', 0)]
        code = bytes(9) + b'\x48\x8d\x15' + struct.pack('<i', -16)
        code += bytes(5) + b'\x4c\x8d\x0d' + struct.pack('<i', 8)
        pointers = bytearray(map(len, variants))
        body = b''
        for v in variants:
            pointers.extend(struct.pack('<i', 144 + len(body)))
            body += v.encode()
        data = pointers + body
        self.assertEqual(scope.cursor('x64', code, 0, data, 0, 0, names, source)['names'], 36)
        for pos in (0, 36, len(data)-1):
            changed = data.copy()
            changed[pos] ^= 1
            with self.subTest(pos=pos), self.assertRaisesRegex(ValueError, 'cursor name'):
                scope.cursor('x64', code, 0, changed, 0, 0, names, source)

"""Mutation tests for the physical MSI layout and summary."""
import struct
import unittest

import msi_layout as layout


class LayoutTests(unittest.TestCase):
    def test_summary_order_and_padding_match_both_originals(self):
        for arch, code, sha in [
                ('x64', '{D5302DDE-F66F-5534-A17D-C8737ED62117}',
                 'a0f039ac9640592958882fc67b961ba5a674a7aacd40c68b49d6a153549a76d0'),
                ('arm64', '{D26ECFAD-942B-5482-9163-C19200BAFD64}',
                 '83e22e98d7e0764d60982e0d8cc557f0fb226fa8d0959cdfa8dca6251bc260ae')]:
            self.assertEqual(layout.digest(layout.summary_bytes(arch, code)), sha)
            self.assertNotEqual(layout.digest(layout.summary_bytes(arch, code.lower())), sha)

    def test_reserved_slot_changes_later_ids(self):
        raw = struct.pack('<I8H', 65001, 1, 1, 1, 1, 0, 0, 1, 1)
        self.assertEqual(layout.indexes(raw, b'ABC'), {'A': 1, 'B': 2, 'C': 4})
        with self.assertRaises(ValueError):
            layout.indexes(raw[:12] + raw[16:], b'ABC')

    def test_sorted_by_encoded_keys_with_column_major_storage(self):
        schema = {'Table': 0x2800, 'Column': 0x2800, 'Number': 0x1002}
        rows = [dict(Table='A', Column='A', Number='-1'), dict(Table='C', Column='A', Number='0'),
                dict(Table='A', Column='C', Number='')]
        ids = {'C': 1, 'A': 256}
        self.assertEqual(layout.serialize(schema, rows, ids),
                         struct.pack('<9H', 1, 256, 256, 256, 1, 256, 32768, 0, 32767))
        with self.assertRaises(ValueError):
            layout.serialize(schema, rows + [dict(rows[0], Number='1')], ids)

    def test_null_range_and_binary_reference(self):
        self.assertEqual(layout.field(0x104, '-2147483647', {}), b'\1\0\0\0')
        self.assertEqual(layout.field(0x900, layout.GUARD_STREAM, {}), b'\1\0')
        for kind, value in [(0x104, '-2147483648'), (0x102, '32768'), (0x102, ''), (0x900, 'other')]:
            with self.subTest(value=value), self.assertRaises(ValueError):
                layout.field(kind, value, {})

    def test_validation_requires_exact_domain_and_nullability(self):
        columns = [dict(Table='T', Name='C', Type='4098')]
        rows = [dict(Table='_SummaryInformation', Column=k, Nullable='N', Description='')
                for k in ('PropertyId', 'Value')]
        last = dict(Table='T', Column='C', Nullable='Y', Description='')
        layout.constraints(columns, rows + [last])
        for changed in [dict(Nullable='N'), dict(Column='D'), dict(Description='prose')]:
            with self.assertRaises(ValueError):
                layout.constraints(columns, rows + [last | changed])
        with self.assertRaises(ValueError):
            layout.constraints(columns, rows[1:] + [last])

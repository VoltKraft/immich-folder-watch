"""Portable controls for the MSI string accounting."""
from copy import deepcopy
import struct
import unittest
from unittest.mock import patch

import msi_strings as strings


class StringTests(unittest.TestCase):
    def test_pool_entries_count_bytes_and_allow_an_unused_slot(self):
        data = 'Aé'.encode()
        pool = struct.pack('<I6H', 65001, 1, 3, 0, 0, 2, 1)
        self.assertEqual(strings.parse(pool, data), {'A': 3, 'é': 1})
        for altered, body in [(pool, data + b'x'), (pool, data[:-1]), (pool[1:], data),
                              (bytes(4) + pool[4:], data), (pool + pool[4:8], data + b'A'),
                              (pool + struct.pack('<HH', 1, 0), data + b'B'),
                              (pool + struct.pack('<HH', 0, 1), data)]:
            with self.subTest(pool=altered), self.assertRaises(ValueError):
                strings.parse(altered, body)

    def test_schema_fields_numeric_and_streams(self):
        cols = [dict(Table='Binary', Name=k, Type=t) for k, t in
                [('Name', '11592'), ('Data', '2304'), ('Number', '2')]]
        rows = {'Binary': [dict(Name='Name', Data='Binary.stream', Number='1')]}
        actual = strings.uses([dict(Name='Binary')], cols, rows)
        expected = dict(Binary=4, Name=2, Data=1, Number=1)
        strings.verify(expected, actual)
        self.assertEqual(actual['Name'], {'_Columns.Name': 1, 'Binary.Name': 1})
        for wrong in [dict(expected, Name=1), dict(expected, hidden=1), dict(expected, Data=2), {}]:
            with self.assertRaises(ValueError):
                strings.verify(wrong, actual)

    def test_derive_the_four_allowed_value_lists(self):
        rows = [dict(Table=table, Column=field, Set=items) for table, field, items in [
            ('_Validation', 'Category', ';'.join(reversed(strings.CATEGORIES))),
            ('_Validation', 'Nullable', 'Y;N'), ('Shortcut', 'ShowCmd', '1;3;7'),
            ('Feature', 'Attributes', '0;1;2;4;5;6;8;9;10;16;17;18;20;21;22;24;25;26;32;33;34;36;37;38;48;49;50;52;53;54')]]
        self.assertEqual(len(strings.allowed_values(rows)['Feature.Attributes']), 30)
        for i, extra in [(0, ';Identifier'), (1, ';X'), (2, ';2'), (3, ';3'), (3, ';12'), (3, ';40')]:
            altered = deepcopy(rows)
            altered[i]['Set'] += extra
            with self.assertRaises(ValueError):
                strings.allowed_values(altered)

    def test_limit_substitutions_to_product_fields_and_predecessor_descriptions(self):
        old = {'id': {'Property.Value': 1}, 'ver': {'Upgrade.VersionMin': 1},
               'body': {'_Validation.Description': 104}}
        new = {'other': {'Property.Value': 1}, 'next': {'Upgrade.VersionMin': 1}}
        expected = strings.normalized(old, 'id', 'ver', True)
        self.assertEqual(expected, strings.normalized(new, 'other', 'next', False))
        changed = deepcopy(old)
        changed['body']['Property.Value'] = 1
        for wrong in [changed, dict(old, body={'_Validation.Description': 103}),
                      {**old, '<product>': {'Property.Value': 1}}]:
            with self.assertRaises(ValueError):
                strings.normalized(wrong, 'id', 'ver', True)
        new['other'] = {'Feature.Title': 1}
        self.assertNotEqual(expected, strings.normalized(new, 'other', 'next', False))

    def test_named_pair_cannot_drop_more_strings(self):
        before = dict(strings=100, references=150)
        def compare(named, row):
            with patch.object(strings, 'inspect', side_effect=[(before, {}, {}), (row, {}, {})]*2) as read:
                result = strings.review('new', 'old', named=named)
                self.assertEqual(read.call_args_list[0].args[1], result['previous'])
                self.assertEqual(read.call_args_list[1].args[1], result['revision'])
                return result['revision']
        reduced = dict(strings=12, references=46)
        self.assertEqual(compare(False, reduced), strings.CURRENT)
        self.assertEqual(compare(True, before), strings.NAMED_REVISION)
        for named, row in [(True, reduced), (True, dict(before, references=149)), (False, before)]:
            with self.assertRaisesRegex(ValueError, 'pool difference'):
                compare(named, row)

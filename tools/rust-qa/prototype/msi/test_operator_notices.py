"""Mutation checks for classic PE resources and copyright attribution."""
import struct
import unittest

import operator_notices as audit


class OperatorChecks(unittest.TestCase):
    def test_wide_text_counted_once(self):
        for encoding in ('utf-16le', 'utf-16be'):
            raw = b'\0' + 'Copyright example'.encode(encoding)
            hits = audit.attribute(raw, {'font': (0, len(raw))})
            self.assertEqual(hits, {'font': [raw.index(b'C')]})

    def test_reject_outside_partial_or_ambiguous_marker(self):
        raw = b'Copyright'
        for ranges in ({}, {'a': (0, 8)}, {'a': (0, 9), 'b': (0, 9)}):
            with self.assertRaisesRegex(ValueError, 'ambiguous'):
                audit.attribute(raw, ranges)

    def test_changed_dictionary(self):
        manifest = {'packages': {'brotli-decompressor v6.4.2': {
            'standardDictionary': {'bytes': 1, 'sha256': audit.digest(b'a')}}}}
        with self.assertRaisesRegex(ValueError, 'dictionary'):
            audit.account('x64', audit.WORKER, b'', manifest)

    def test_resource_directory(self):
        raw = bytearray(256)
        raw[:2] = b'MZ'
        struct.pack_into('<I4sH', raw, 60, 64, b'PE\0\0', 0x8664)
        struct.pack_into('<HxxH', raw, 84, 136, 0x20b)
        struct.pack_into('<I', raw, 88+108, 3)
        self.assertEqual(audit.resources(raw, 'x64', audit.STARTER), [])
        with self.assertRaisesRegex(ValueError, 'header'):
            audit.resources(raw, 'arm64', audit.STARTER)
        struct.pack_into('<II', raw, 88+128, 4096, 136)
        with self.assertRaisesRegex(ValueError, 'resources'):
            audit.resources(raw, 'x64', audit.STARTER)
        with self.assertRaises(ValueError):
            audit.resources(raw, 'x64', audit.MESSAGE)

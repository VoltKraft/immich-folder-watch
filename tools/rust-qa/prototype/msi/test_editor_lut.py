"""Portable controls for the editor colour-table comparison."""
import struct
import unittest

import editor_lut as review


class TableTests(unittest.TestCase):
    def test_complete_table_and_forced_symbol(self):
        tables = review.tables()
        original = b'baseline'
        sha = review.digest(original)
        self.assertEqual(review.compare(original, sha, '', ['call'], tables, False)['tableOffsets'], {})
        forced = original + tables['pq'] + tables['hlg']
        offsets = review.compare(forced, sha, 'call', ['call'], tables, True)['tableOffsets']
        self.assertEqual(offsets, {'pq': 8, 'hlg': 8200})
        for altered in (forced[:-1], forced + tables['hlg']):
            with self.assertRaises(ValueError):
                review.compare(altered, sha, 'call', ['call'], tables, True)
        with self.assertRaises(ValueError):
            review.compare(forced, sha, '', ['call'], tables, True)

    def test_changed_original_or_new_table(self):
        data = {'example': b'abc'}
        for image in (b'different', b'abc'):
            with self.assertRaises(ValueError):
                review.compare(image, review.digest(b'original'), '', [], data, False)

    def test_exact_unrelocated_data(self):
        header = struct.pack('<HHIIII', 0x8664, 1, 0, 0, 0, 0)
        data = b'test'
        row = struct.pack('<8s6I2HI', b'.rdata', 0, 0, 4, 60, 0, 0, 0, 0, 0x40)
        obj = header + row + data
        self.assertEqual(review.match_data(obj, data, 0x8664)['sha256'], review.digest(data))
        for changed in (obj[:-1], obj[:-1] + b'x', obj[:52] + b'\1' + obj[53:], b'xx' + obj[2:]):
            with self.assertRaises(ValueError):
                review.match_data(changed, data, 0x8664)

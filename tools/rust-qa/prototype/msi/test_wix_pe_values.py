"""Small synthetic controls for WiX PE source comparisons."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import wix_pe_values as values


class ValuesTests(unittest.TestCase):
    def test_require_the_pinned_archives_before_parsing(self):
        with TemporaryDirectory() as name, patch.object(values, 'ZipFile') as opened:
            root = Path(name)
            (root / 'cli-originals.zip').write_bytes(b'other')
            with self.assertRaisesRegex(ValueError, 'Different input'):
                values.report(root, root / 'other')
            opened.assert_not_called()

    def test_compare_comments_bits_and_binding(self):
        rows = [''] * 1122
        refs = dict(FILE_ALL_ACCESS=dict(value=5), SPECIFIC_RIGHTS_ALL=dict(value=3))
        rows[1116:1118] = ['// FILE_ALL_ACCESS for value 0x05', 'bits[0] = bits[2] = true;']
        rows[1120:] = ['// SPECIFIC_RIGHTS_ALL for value 0x03', 'bits[0] = bits[1] = true;']
        self.assertEqual(values.check_masks(rows, refs)['FILE_ALL_ACCESS']['bits'], [0, 2])
        for bad in ('bits[0] = bits[1] = true;', 'bits[0] = bits[2] = false;',
                    'bits[0] = bits[1] = bits[1] = true;'):
            with self.assertRaisesRegex(ValueError, 'Different bit'):
                values.check_masks(rows[:1117] + [bad] + rows[1118:], refs)
        refs['SPECIFIC_RIGHTS_ALL']['value'] = 7
        with self.assertRaisesRegex(ValueError, 'SPECIFIC_RIGHTS_ALL'):
            values.check_masks(rows, refs)

    def test_reject_incomplete_layout(self):
        with self.assertRaises(ValueError):
            values.layout('pub type IMAGE_TEST = u32;')

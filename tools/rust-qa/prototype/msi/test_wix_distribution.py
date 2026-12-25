"""Synthetic checks for the isolated FireGiant source comparison."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import wix_distribution as review


class DistributionTests(unittest.TestCase):
    def setUp(self):
        self.images = dict(zip(review.ASSETS, (bytes([i]) for i in range(6)), strict=True))
        self.action = 'Brand\0Credit\xa0holder\0Product\0'.encode('utf-16le')
        self.source = {
            'src/common/WixDistribution.h': b'#define VER_COMPANY_NAME "Brand"\n'
                                            b'#define VER_LEGAL_COPYRIGHT "Credit\\240holder"\n'
                                            b'#define VER_PRODUCT_NAME "Product"\n',
            'src/common/wix.rc': b'template',
            **{review.UI + 'ca/' + str(i): bytes([i]) for i in range(8)},
            **{review.UI + 'wixlib/Bitmaps/' + path: self.images[key] for key, path in review.ASSETS.items()},
        }
        self.release = self.source.copy()

    def compare(self):
        def stream(package, kind, name):
            self.assertEqual(kind, 'Compound')
            if name == 'Binary.WixUIWixca':
                return self.action
            return self.images[name.removeprefix('Binary.WixUI_')]

        with patch.object(review, 'extract', stream), patch.object(review, 'ACTION', review.sha(self.action)):
            return review.compare_ui(b'package', self.source, self.release)

    def test_compare_all_files_and_exact_credit(self):
        self.assertEqual(len(self.compare()), 15)
        self.action = self.action.replace(b'\xa0', b' ')
        with self.assertRaisesRegex(ValueError, 'LEGAL_COPYRIGHT'):
            self.compare()

    def test_swapped_graphics_are_not_interchangeable(self):
        self.images['Bmp_Up'] = self.images['Bmp_New']
        with self.assertRaisesRegex(ValueError, 'Up.ico'):
            self.compare()

    def test_each_project_file_must_match(self):
        self.release[review.UI + 'ca/1'] = b'other'
        with self.assertRaisesRegex(ValueError, 'sources'):
            self.compare()

    def test_unexpected_source_tree_rejected_before_staging(self):
        with tempfile.TemporaryDirectory() as area:
            root = Path(area)
            (root / 'firegiant.tar.gz').write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                review.prepare(root, root / 'out')
            self.assertFalse((root / 'out').exists())


if __name__ == '__main__':
    unittest.main()

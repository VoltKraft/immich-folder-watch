"""Portable controls for the distinction between the SDK layouts and actual product evidence."""
import unittest
from unittest.mock import patch

import private_receipts as review


class PrivateReceipts(unittest.TestCase):
    def setUp(self):
        self.extra = {f'host{i}/mergemod.dll': str(i % 5) for i in range(14)}
        self.reduced = {'common': 'same', review.DEPS: 'reduced'}
        self.full = {**self.reduced, **self.extra, review.DEPS: 'full'}

    def test_only_the_deps_file_changes_between_layouts(self):
        self.assertEqual(review.compare_layouts(self.full, self.reduced), self.extra)
        for key, value in [('common', 'changed'), (review.DEPS, 'full'), ('extra', 'file')]:
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'dependency list'):
                review.compare_layouts(self.full, {**self.reduced, key: value})

    def test_reject_renamed_validation_input_or_collapsed_architectures(self):
        extra = dict(self.extra)
        del extra['host0/mergemod.dll']
        for key, value in [('unused.dll', '0'), ('host0/mergemod.dll', '6')]:
            with self.assertRaisesRegex(ValueError, 'ICE'):
                review.compare_layouts({**self.reduced, **extra, key: value}, self.reduced)
        with self.assertRaisesRegex(ValueError, 'ICE'):
            review.compare_layouts(self.full, {**self.reduced, 'cubes/darice.cub': '1'})

    def test_equal_packaged_files_do_not_cover_other_compiler_changes(self):
        record = dict(native={}, managed={}, binding={'compilerFiles': 34})
        for key in ('managed', 'native'):
            with patch.object(review, 'verify', side_effect=[self.full, self.reduced]), \
                    self.assertRaisesRegex(ValueError, 'compilation'):
                review.compare(record, {**record, key: {'other': 1}})

    def test_normalized_hash_is_independently_pinned(self):
        for reduced in (False, True):
            package = dict(id=review.sdk.ID, version=review.sdk.VERSION, files={},
                           sha256=review.FULL if reduced else review.candidate.PRIVATE_SDK)
            record = dict(package=package, sourceRevision=review.sdk.WIX_REVISION,
                          sourceSha256=review.sdk.WIX_SOURCE)
            with patch.object(review.sdk, 'verify_layout'), self.assertRaisesRegex(ValueError, 'identity'):
                review.verify(record, reduced)

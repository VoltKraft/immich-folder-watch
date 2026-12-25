"""Verify the boundary between the historical fixture trial and ordinary source kits."""
import hashlib
import unittest
from unittest.mock import Mock, patch

import fixture_projection
import kit_fixtures as fixtures


class FixtureKitTests(unittest.TestCase):
    def test_only_the_two_reviewed_crates_are_in_scope(self):
        self.assertEqual(fixtures.STAGED, fixture_projection.REDUCED)
        expected = set(fixture_projection.MEMBERS.values())
        self.assertEqual(set(fixtures.ORIGINALS), expected)
        self.assertEqual(set(fixtures.REDUCED), expected)
        for name in ['desktop-vendor.tar', 'other.crate', 'nested/libloading-0.8.9.crate']:
            with self.assertRaisesRegex(ValueError, 'Unexpected fixture crate'):
                fixtures.archive(name, b'')
        for name in expected:
            with self.assertRaisesRegex(ValueError, 'Unexpected original archive'):
                fixtures.archive(name, b'damaged')

    def test_original_and_staged_caches_use_the_same_bytes(self):
        for name in fixtures.ORIGINALS:
            reduce = Mock(return_value=b'reduced')
            with (patch.dict(fixtures.REDUCED, {name: hashlib.sha256(b'reduced').hexdigest()}),
                  patch.dict(fixtures._review, reduce_archive=reduce)):
                self.assertEqual(fixtures.archive(name, b'upstream'), b'reduced')
                self.assertEqual(fixtures.archive(name, b'reduced'), b'reduced')
                reduce.assert_called_once_with(name, b'upstream')

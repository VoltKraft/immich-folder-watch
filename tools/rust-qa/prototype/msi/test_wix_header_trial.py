"""Synthetic checks for the two limited WiX source edits."""
import unittest

import wix_header_trial as trial


class HeaderTrial(unittest.TestCase):
    def setUp(self):
        self.raw = (b'// from Example.h\r\n/// Documentation\r\n// Repeated text\r\n'
                    b'int a = 1; // Sample\n//\n// retained')
        self.edited = b'// from Example.h\r\n/// Documentation\r\n\r\nint a = 1;\n//\n// retained'
        self.spec = ('Example.h', 2, 5, 2, trial.digest(self.raw), trial.digest(self.edited))

    def test_limited_edit_preserves_attribution_code_and_endings(self):
        changed, comments = trial.edit(self.raw, self.spec)
        self.assertEqual(self.edited, changed)
        self.assertEqual({3: b'Repeated text', 4: b'Sample'}, comments)

    def test_rejects_different_input_count_range_and_output(self):
        with self.assertRaisesRegex(ValueError, 'source'):
            trial.edit(self.raw + b' ', self.spec)
        for index, other in [(1, 1), (2, 3), (3, 3), (5, '0' * 64)]:
            with self.subTest(index=index), self.assertRaisesRegex(ValueError, 'edit'):
                trial.edit(self.raw, self.spec[:index] + (other,) + self.spec[index + 1:])

    def test_only_exact_trimmed_comments_with_all_locations(self):
        _, comments = trial.edit(self.raw, self.spec)
        header = b'// Repeated text\n  // Repeated text \r\n// sample\n// Sample extra\nSample'
        self.assertEqual({'3': [1, 2], '4': []}, trial.locations(comments, header))

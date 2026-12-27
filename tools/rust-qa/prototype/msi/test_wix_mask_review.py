"""Inert controls for the five SDK references. Never invoke a compiler."""
import unittest
from unittest.mock import patch

import wix_mask_review as review


class MaskReview(unittest.TestCase):
    def test_unchanged_definition_vs_same_tokens(self):
        line = b'#define EXAMPLE  (FIRST + 7)'
        self.assertEqual(review.classify(line, [line])['comparison'], 'identical line')
        self.assertEqual(review.classify(line, [b'', b'#define EXAMPLE (FIRST + 7) // note']),
                         dict(name='EXAMPLE', headerLine=2, comparison='name and value tokens'))
        self.assertEqual(review.classify(b'/// SAMPLE ( 7 )', [b'#define SAMPLE ( 7 )'])['name'], 'SAMPLE')
        self.assertEqual(review.classify(b'internal const ushort COUNT = 3;', [b'    COUNT = 3,'])['name'], 'COUNT')

    def test_explanation_different_value_or_duplicate(self):
        self.assertEqual(review.classify(b'/// via mask WORD ( 8 )', [])['comparison'], 'mask explanation')
        line = b'#define EXAMPLE 7'
        for refs in ([], [b'#define EXAMPLE 8'], [line, line], [b'// #define EXAMPLE 7']):
            with self.subTest(refs=refs), self.assertRaises(ValueError):
                review.classify(line, refs)

    def test_only_selected_xml_comments_change(self):
        source = [b'    /// preserved\r\n'] * 111
        source[35] = b'    /// attribution\r\n'
        source[49] = b'class Example\n'
        raw = b''.join(source)
        expected = list(source)
        for n in [*range(38, 49), *review.ROWS]:
            expected[n-1] = b'    ///\r\n'
        result = b''.join(expected)
        with patch.multiple(review, ORIGINAL=review.trial.digest(raw), EDITED=review.trial.digest(result)):
            self.assertEqual(review.omit(raw), result)
            with self.assertRaisesRegex(ValueError, 'source'):
                review.omit(result)
            with patch.object(review, 'EDITED', review.ORIGINAL), self.assertRaisesRegex(ValueError, 'edit'):
                review.omit(raw)
        source[40] = b'public int value; /// keep\n'
        code = b''.join(source)
        with patch.object(review, 'ORIGINAL', review.trial.digest(code)), self.assertRaisesRegex(ValueError, 'XML'):
            review.omit(code)

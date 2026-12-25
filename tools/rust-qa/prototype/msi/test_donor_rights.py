"""Regression cases for borrowed text and separate permissions in the two notice archives."""
import unittest

import donor_rights as review


class DonorRights(unittest.TestCase):
    def test_exact_byte_intervals(self):
        data = b'a\r\nb\nc'
        self.assertEqual(review.lines(data, 2, 3), b'b\nc')
        self.assertEqual(review.locate(data, b'b\nc')['byteOffset'], 3)
        for start, end in [(0, 3), (2, 1), (1, 4)]:
            with self.assertRaises(ValueError):
                review.lines(data, start, end)
        for part in (b'', b'c\n', b'\n'):
            with self.assertRaises(ValueError):
                review.locate(data, part)

    def test_only_links_and_no_answer_text(self):
        line = b'\t// See: https://stackoverflow.com/questions/123/test-page#answer-45\n'
        self.assertEqual(review.references(line)[0]['byteOffset'], 9)
        for text in (b'', line + b'// actual text\n', line.rstrip() + b' more\n', line * 2):
            with self.assertRaises(ValueError):
                review.references(text)

    def test_exact_png_indentation_and_complete_permission(self):
        grant = b'owner\n' + b'terms\n' * 15
        credit = b'\n' * 248 + grant
        text = b'\n\n a\n b\n c\n'
        original = (b'\n' * 4658 + b'a\nb\nc\n' + b'\n' * 3290 +
                    b'ALTERNATIVE A - MIT License\n' + grant)
        self.assertEqual(review.png(text, original, credit)['grant']['bytes'], len(grant))
        for excerpt, donor, notice in [(text.replace(b' a', b'  a'), original, credit),
                                        (text, original.replace(b'MIT', b'XXX'), credit),
                                        (text, original, credit.replace(b'owner', b'other'))]:
            with self.assertRaises(ValueError):
                review.png(excerpt, donor, notice)

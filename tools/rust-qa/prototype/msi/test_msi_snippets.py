"""Small synthetic controls for range attribution, independent parsing and decoder repacking."""
from io import BytesIO
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from brotli_inputs import compact_affixes
import check_snippets as check
import msi_snippets as review


class SnippetTests(unittest.TestCase):
    def make(self, start, size, host='SPDXRef-File-12'):
        text = b'abcdefgh'
        return review.snippet(host, text, 'sample', start, size, review.digest(text[start:start+size]),
                              'MIT', 'Test input')

    def test_inclusive_first_and_last_byte(self):
        left, right = self.make(0, 1), self.make(1, 7)
        review.verify_ranges([right, left])
        for item, expected in [(left, (1, 1)), (right, (2, 8))]:
            pair, = item['ranges']
            self.assertEqual((pair['startPointer']['offset'], pair['endPointer']['offset']), expected)

    def test_fail_instead_of_truncating_the_slice(self):
        for start, size in [(-1, 1), (2, 0), (7, 2)]:
            with self.subTest(start=start), self.assertRaises(ValueError):
                self.make(start, size)

    def test_shared_ranges_must_belong_to_different_files(self):
        item = self.make(0, 4)
        review.verify_ranges([item, self.make(0, 4, 'SPDXRef-Other')])
        with self.assertRaisesRegex(ValueError, 'Overlapping'):
            review.verify_ranges([item, self.make(3, 5)])
        item['ranges'][0]['endPointer']['reference'] = 'SPDXRef-Other'
        with self.assertRaisesRegex(ValueError, 'pointers'):
            review.verify_ranges([item])

    def test_use_physical_member_offset_even_for_duplicate_content_and_extra_fields(self):
        for codec in [ZIP_STORED, ZIP_DEFLATED]:
            stream = BytesIO()
            second = ZipInfo('second')
            second.extra = b'\xbb\xaa\x02\x00xy'
            with ZipFile(stream, 'w') as package:
                package.writestr('first', b'same')
                package.writestr(second, b'same', compress_type=codec)
            raw = stream.getvalue()
            if codec == ZIP_STORED:
                self.assertEqual(review.stored_offset(raw, second, b'same'), raw.rindex(b'same'))
            else:
                with self.assertRaises(ValueError):
                    review.stored_offset(raw, second, b'same')

    def test_rust_reuses_two_suffixes_and_empty_string(self):
        pool, offsets = compact_affixes(b'\x08 of the \x05 the \x02e \0', [0, 9, 15, 18])
        self.assertEqual(pool, b'\0 of the \0')
        self.assertEqual(offsets, [1, 4, 7, 0])
        for data, indices in [(b'\x03ab', [0]), (b'\x02ab\0', [0, 2]), (b'\x02ab\0', [0])]:
            with self.assertRaises(ValueError):
                compact_affixes(data, indices)

    def test_reject_license_only_drift(self):
        original = review.encode(self.make(0, 4))
        with tempfile.TemporaryDirectory() as work, patch.dict(check.DOCUMENTS, x64=review.digest(original)):
            path = Path(work)/'example.json'
            path.write_bytes(original)
            self.assertEqual(check.reviewed_input(path, 'x64')['licenseConcluded'], 'MIT')
            path.write_bytes(original.replace(b'MIT', b'Apache-2.0'))
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                check.reviewed_input(path, 'x64')

    def test_parsed_license_expression_does_not_have_a_truth_value(self):
        class Expression:
            def __bool__(self):
                raise TypeError

            def __str__(self):
                return 'MIT AND Unicode-3.0'

        item = SimpleNamespace(byte_range=(2, 3), file_spdx_id='a', name='sample',
                               comment='SHA-256 ' + review.digest(b'bc'), license_concluded=Expression())
        doc = SimpleNamespace(snippets=[item], files=[SimpleNamespace(name=review.EDITOR, spdx_id='a')])
        counts, sizes = check.readback(doc, {review.EDITOR: b'abcd'})
        self.assertEqual((counts[review.EDITOR], sizes[review.EDITOR]), (1, 2))
        with self.assertRaisesRegex(ValueError, 'Wrong cabinet slice'):
            check.readback(doc, {review.EDITOR: b'axcd'})

    def test_cross_target_substitution(self):
        reference = dict(msiSha256='current', installed={k: dict(sha256=k) for k in
                                                        (review.EDITOR, review.WORKER, review.NOTICES)})
        for key in ('msiSha256', 'imageSha256', 'workerSha256', 'noticesSha256'):
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, 'Mismatched'):
                review.matching({key: 'different'}, reference)

"""Verify the live batch observer against synthetic worker history."""
import unittest

from live_log import uploads_visible


FIRST = 'Upload succeeded for /Batch/existing.jpg (Album: , AssetId: first).'
SECOND = 'Upload succeeded for /Batch/new.jpg (Album: , AssetId: second).'
FALLBACK = ' System log unavailable. Saved in this profile.'


def report(*messages):
    return {'activity': ['2026-01-01 10:00:00.001 +00:00 [Information] Worker: ' + message
                         for message in ('Folder monitoring started.', *messages)]}


class LiveUploadTests(unittest.TestCase):
    def test_journal_and_fallback_require_different_complete_lines(self):
        for unavailable, suffix in ((False, ''), (True, FALLBACK)):
            with self.subTest(unavailable=unavailable):
                first = report(FIRST + suffix)
                self.assertTrue(uploads_visible(first, [FIRST], unavailable))
                self.assertFalse(uploads_visible(first, [FIRST, SECOND], unavailable))
                final = report(FIRST + suffix, SECOND + suffix)
                self.assertTrue(uploads_visible(final, [FIRST, SECOND], unavailable))
                with self.assertRaises(AssertionError):
                    uploads_visible(final, [FIRST, SECOND], not unavailable)

    def test_rejects_duplicate_out_of_order_or_malformed_success(self):
        for lines in ((FIRST, FIRST, SECOND), (SECOND, FIRST), (FIRST, SECOND + FALLBACK),
                      (FIRST, SECOND + ' unexpected'), (FIRST, SECOND.replace('second', 'other'))):
            with self.subTest(lines=lines), self.assertRaises(AssertionError):
                uploads_visible(report(*lines), [FIRST, SECOND], False)
        for suffix in (FALLBACK[:-1], FALLBACK + FALLBACK, FALLBACK + ' extra'):
            with self.subTest(suffix=suffix), self.assertRaises(AssertionError):
                uploads_visible(report(FIRST + suffix), [FIRST], True)


if __name__ == '__main__':
    unittest.main()

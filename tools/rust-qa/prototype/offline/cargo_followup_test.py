"""Reject changed source terms and mismatched evidence before counting follow-up decisions."""
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
try:
    import cargo_followup as review
finally:
    sys.path.pop(0)


class FollowupTests(unittest.TestCase):
    def setUp(self):
        self.tables = {g: (review.earlier.ROOT / f'docs/rust/cargo-{g}-review.md').read_text(encoding='utf-8')
                       for g in review.TABLES}

    def test_explicit_decisions_only(self):
        rows = review.decisions(self.tables)
        self.assertEqual(len(rows), 47)
        self.assertTrue(review.trees.GUI | review.trees.PATCHED <= rows.keys())
        self.assertEqual(rows['wl-clipboard-rs v0.9.5']['sourceLicense'], 'MIT AND GPL-3.0-or-later')
        self.assertNotIn('zbus-lockstep v0.5.2', rows)

    def test_reject_duplicate_and_changed_selections(self):
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            review.decisions({**self.tables, 'copy': self.tables['ports']})
        for altered in ('', self.tables['ports'].replace(' AND GPL-3.0-or-later', ''),
                        self.tables['ports'].replace('LICENSE.txt', 'LICENSE')):
            with self.assertRaisesRegex(ValueError, 'decision table'):
                review.decisions({**self.tables, 'ports': altered})

    def test_authenticate_each_report_before_parsing(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'report'
            path.write_bytes(b'not JSON')
            for name in review.PINS:
                with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Different ' + name):
                    review.load(path, name)

    def test_no_double_counting_of_protocol_keys(self):
        rows = {str(i): {'grants': i == 0} for i in range(94)}
        previous = dict(candidate=dict(remainingSources=list(rows)), records={})
        with self.assertRaisesRegex(ValueError, 'Overlapping'):
            review.inventory(dict(fileReview=rows), previous, {}, dict(records={'0': {}}), {'0': {}})

    def test_notice_bytes_and_primary_grant(self):
        files = {'LICENSE': b'terms', 'source.rs': b'credit and other text'}
        digest = review.sha(b'credit')
        record = dict(sha256=review.sha(files['source.rs']), ranges=[dict(start=0, bytes=6, sha256=digest)])
        row = dict(files={'source.rs': record}, notices={'crates/demo-1/LICENSE': review.sha(b'terms'),
                                                        f'source-notices/{digest}.txt': digest})
        for grant, body, error in [('missing', b'terms', 'Missing primary'), ('LICENSE', b'other', 'Different notice')]:
            with self.subTest(grant=grant), self.assertRaisesRegex(ValueError, error):
                review.notices('demo v1', {**files, 'LICENSE': body}, row, dict(grant=grant))
        self.assertEqual(review.notices('demo v1', files, row, dict(grant='LICENSE')), review.sha(b'terms'))
        record['ranges'][0]['start'] = 1
        with self.assertRaisesRegex(ValueError, 'Attribution text'):
            review.notices('demo v1', files, row, None)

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

    def test_review_41_uses_separate_keys_and_requires_all_three_getrandom_rows(self):
        new = review.followup_decisions()
        self.assertEqual(len(new), 16)
        self.assertTrue(new.keys().isdisjoint(review.decisions(self.tables)))
        self.assertEqual({k: r['sourceLicense'] for k, r in new.items() if k.startswith('getrandom ')},
                         {'getrandom v' + version: 'MIT' for version in ('0.2.17', '0.3.4', '0.4.3')})

    def test_cannot_reclassify_an_existing_source(self):
        files = {str(i): {'grants': i < 6} for i in range(94)}
        previous = dict(candidate=dict(remainingSources=list(files)), records={})
        protocols = {k: {} for k, r in files.items() if r['grants']}
        additions = {str(i): {} for i in range(6, 53)}
        for key in ('0', '6', 'outside'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, '41-key queue'):
                review.inventory(dict(fileReview=files), previous, {}, dict(records=protocols), additions,
                                 followup={key: {}})

    def test_review_25_requires_unresolved_keys_and_preserves_earlier_selections(self):
        new = review.resolution_decisions()
        self.assertTrue(new.keys().isdisjoint(review.followup_decisions()))
        self.assertEqual(new['libc v0.2.191']['sourceLicense'], 'MIT')
        self.assertNotIn('zbus-lockstep v0.5.2', new)
        self.assertNotIn('quick-xml v0.41.0', new)
        files = {str(i): {'grants': i < 6} for i in range(94)}
        previous = dict(candidate=dict(remainingSources=list(files)), records={})
        protocols = {k: {} for k, r in files.items() if r['grants']}
        additions = {str(i): {} for i in range(6, 53)}
        followup = {str(i): {} for i in range(53, 69)}
        for key in ('0', '6', '53', 'outside'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, '25-key queue'):
                review.inventory(dict(fileReview=files), previous, {}, dict(records=protocols), additions,
                                 followup=followup, resolution={key: {}})
        with self.assertRaisesRegex(ValueError, 'Missing 41-key'):
            review.inventory(dict(fileReview=files), previous, {}, dict(records=protocols), additions, resolution={})

    def test_review_17_selects_only_new_historical_sources(self):
        chosen = review.review_17_decisions()
        self.assertEqual(len(chosen), 7)
        self.assertEqual({k.split()[0] for k in chosen},
                         {'const-oid', 'fastrand', 'harfrust', 'vello_cpu', 'encoding_rs_io', 'granit-parser', 'petgraph'})
        self.assertTrue(chosen.keys().isdisjoint(review.resolution_decisions()))
        files = {str(i): {'grants': i < 6} for i in range(94)}
        previous = dict(candidate=dict(remainingSources=list(files)), records={})
        protocols = {k: {} for k, r in files.items() if r['grants']}
        additions = {str(i): {} for i in range(6, 53)}
        followup = {str(i): {} for i in range(53, 69)}
        resolution = {str(i): {} for i in range(69, 77)}
        for key in ('0', '6', '53', '69', 'outside'):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, '17-key queue'):
                review.inventory(dict(fileReview=files), previous, {}, dict(records=protocols), additions,
                                 followup=followup, resolution=resolution, latest={key: {}})
        with self.assertRaisesRegex(ValueError, 'Missing 25-key'):
            review.inventory(dict(fileReview=files), previous, {}, dict(records=protocols), additions, latest={})

    def test_ring_requires_both_primary_terms_and_the_original_index(self):
        choice = review.resolution_decisions()[review.RING]['sourceLicense']
        terms = 'Apache-2.0 AND ISC'
        review.primary_license(review.RING, terms, review.RING_GRANT, choice)
        for digest, text in [('0' * 64, choice), (review.RING_GRANT, 'Apache-2.0'), (review.RING_GRANT, 'ISC')]:
            with self.assertRaises(ValueError):
                review.primary_license(review.RING, terms, digest, text)

    def test_literal_webpki_grant_is_bound_to_the_exact_archive_license(self):
        chosen = review.followup_decisions()[review.WEBPKI]['sourceLicense']
        review.primary_license(review.WEBPKI, 'ISC', review.WEBPKI_GRANT, chosen)
        for key, digest, license_text in [(review.WEBPKI, '0' * 64, chosen),
                                         (review.WEBPKI, review.WEBPKI_GRANT, 'ISC'),
                                         ('other v1.2.3', review.WEBPKI_GRANT, chosen)]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                review.primary_license(key, 'ISC', digest, license_text)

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

"""Private MSI worksheet controls with synthetic references only."""
from pathlib import Path
import tempfile
import unittest

import operator_msi as review


class MsiListings(unittest.TestCase):
    def test_require_the_original_snapshot_and_unique_ids(self):
        with tempfile.TemporaryDirectory() as work:
            path = Path(work) / 'candidate.tsv'
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'frozen'):
                review.read(path, review.PINS['candidate'])
        with self.assertRaisesRegex(ValueError, 'Repeated'):
            review.unique([{'id': '1'}, {'id': '1'}], 'id')

    def test_do_not_infer_a_kit_for_another_run(self):
        kit = dict(run_id='1', artifact_id='2', expires_utc='2026-12-01T10:00:00Z')
        item = dict(run_id='1', reference_id='2', expires_utc='2026-12-01T10:02:00Z', later_seconds='120')
        self.assertEqual(review.clocks(item, kit), '120')
        for other in (None, dict(kit, run_id='3'), dict(kit, expires_utc='2026-12-01T10:02:00Z')):
            with self.assertRaises(ValueError):
                review.clocks(item, other)
        self.assertEqual(review.clocks(dict(reference_id='', comparison='no-separate-kit', later_seconds=''), None), '')

    def test_dvd_requires_matching_x64_payload(self):
        keys = dict(revision='commit', run_id='1', run_number='2')
        payload = dict(keys, artifact_id='3', digest='sha256:hash', name='windows-payload-x64')
        disc = dict(keys, payload_id='3', payload_sha256='hash', wix_nupkg_sha256=review.VENDOR, dvd_sha256='disc')
        self.assertEqual(review.media_digest(disc, payload), 'disc')
        for key in ('name', 'artifact_id', 'digest', *keys):
            with self.assertRaises(ValueError):
                review.media_digest(disc, payload | {key: 'other'})
        with self.assertRaises(ValueError):
            review.media_digest(dict(disc, wix_nupkg_sha256='other'), payload)

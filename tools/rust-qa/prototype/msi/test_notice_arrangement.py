"""Keep generated records, original grants and ZIP placement distinct."""
import unittest
from unittest.mock import patch

import notice_arrangement as review


class ArrangementTests(unittest.TestCase):
    def test_rebuild_ignores_input_order_and_carries_no_comment(self):
        entries = {'b': b'2', 'a': b'1'}
        raw = review.rebuild(entries)
        self.assertEqual(raw, review.rebuild(dict(reversed(entries.items()))))
        with review.archive(raw) as z:
            self.assertEqual(z.namelist(), ['a', 'b'])
            self.assertFalse(z.comment)
        with self.assertRaisesRegex(ValueError, 'ZIP structure'):
            review.metadata(raw + b'unlisted', 'x64', b'')

    def test_guide_references_and_shared_paths(self):
        files = {'NOTICE.txt': b'Index credit\nrepository/example.txt.\n', 'repository/example.txt': b'',
                 'credit': b'', 'shared': b''}
        manifest = dict(packages={'one': dict(notices=['shared'])}, nativeComponents={},
                        fonts={'font': dict(notice='shared')}, additionalSourceCredits=dict(path='credit'))
        result = review.origins(manifest, files)
        self.assertEqual(result['linked'], 1)
        self.assertEqual(result['sharedPaths'], 1)
        for changed in [{'unindexed': b''}, {'NOTICE.txt': b'Index credit'}, {'NOTICE.txt': b'repository/bad'}]:
            with self.assertRaises(ValueError):
                review.origins(manifest, files | changed)

    def test_granit_credit_required_in_both_metadata_records(self):
        files = {review.GRANIT: b'notice'}
        sha = review.digest(b'notice')
        ref = 'LicenseRef-GranitParserNotice-' + sha
        grant = dict(licenseId=ref, name='GranitParserNotice', extractedText='notice')
        entry = dict(extractedLicenses={ref: grant}, reviewedTopLevelLicense='MIT')
        manifest = dict(packages={'granit-parser v2.2.0': entry})
        package = dict(name=review.GRANIT, checksums=[dict(algorithm='SHA256', checksumValue=sha)], licenseConcluded=ref)
        doc = dict(packages=[package], hasExtractedLicensingInfos=[grant])
        self.assertEqual(review.granit(files, manifest, doc), ref)
        for change in [dict(hasExtractedLicensingInfos=[dict(grant, extractedText='abridged')]),
                       dict(packages=[dict(package, licenseConcluded='CC0-1.0')])]:
            with self.assertRaises(ValueError):
                review.granit(files, manifest, doc | change)
        entry['extractedLicenses'] = {}
        with self.assertRaises(ValueError):
            review.granit(files, manifest, doc)

    def test_no_blocks_without_a_decision_or_counted_twice(self):
        with patch.object(review, 'runtime', return_value=dict(sources={'x': '1', 'y': '1'})):
            for assignments in ({}, {'x': [1], 'y': [1]}, {'x': [2]}):
                with patch.object(review, 'BLOCKS', assignments), self.assertRaises(ValueError):
                    review.blocks(b'fixture')
            with patch.object(review, 'BLOCKS', {'x': [1]}):
                self.assertEqual(review.blocks(b'fixture')[0]['paths'], ['x', 'y'])

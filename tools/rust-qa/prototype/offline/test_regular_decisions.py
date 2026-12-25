"""Negative controls for the transition from historical to regular sources."""
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import regular_decisions as review


class RegularReview(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.tar = Path(work.name)/'originals.tar'
        with tarfile.open(self.tar, 'w'):
            pass
        self.history = json.dumps(dict(remainingSources=sorted(
            review.PREVIOUS | review.OPEN | review.REVIEW.keys()))).encode()
        self.packages = []
        for key in sorted(review.OPEN | review.REVIEW.keys()):
            name, version = key.split(' v')
            crate = name+'-'+version
            license_choice = 'BSD-3-Clause' if name == 'pxfm' else 'MIT'
            self.packages.append(dict(name=name, version=version, selected=license_choice, components=['gui'],
                                      compilerTree=dict(compilerTreeSha256='b'*64,
                                                        transformations=review.kit_source.CHANGES.get(crate)),
                                      sourceProjection=dict(archiveSha256=review.kit_source.DERIVED.get(crate)),
                                      supplementalNotices={},
                                      archiveSha256=review.kit_source.PINS.get(crate, 'a'*64)))
        pins = patch.multiple(review, HISTORY=review.sha(self.history), KIT=review.sha(self.tar.read_bytes()))
        pins.start()
        self.addCleanup(pins.stop)

    def verify(self):
        data = json.dumps(dict(packages=self.packages)).encode()
        with patch.object(review.audit, 'PROJECTED_INVENTORY', review.sha(data)), \
                patch.object(review.audit, 'check_retired_inputs') as check:
            result = review.reconcile(self.history, data, self.tar)
            check.assert_called_once_with(unittest.mock.ANY, projected=True, filtered_base64=True,
                                          filtered_fixtures=True)
            return result

    def test_current_replacements_are_separate_from_distribution_approval(self):
        report = self.verify()
        self.assertFalse(report['distributionApproved'])
        self.assertEqual(len(report['records']), 8)
        self.assertEqual(report['remainingSources'], [])
        for key, row in report['records'].items():
            self.assertNotEqual(row['kitSha256'], row['upstreamSha256'])
            self.assertIn('retainedTerms', row)

    def test_historical_inventory_allows_only_the_two_earlier_kits(self):
        data = json.dumps(dict(packages=self.packages)).encode()
        with patch.object(review.audit, 'BEFORE_FIXTURES', review.sha(data)):
            with self.assertRaisesRegex(ValueError, 'source TAR'):
                review.reconcile(self.history, data, self.tar)
            for name in ('ELEVEN_KIT', 'BASE64_KIT'):
                with patch.object(review, name, review.KIT), patch.object(review.audit, 'check_retired_inputs') as check:
                    review.reconcile(self.history, data, self.tar)
                    check.assert_called_once_with(unittest.mock.ANY, projected=True, filtered_base64=name == 'BASE64_KIT',
                                                  filtered_fixtures=False)

    def test_earlier_kit_keeps_two_open_and_rejects_mixed_inputs(self):
        for row in self.packages:
            if row['name'] in ('pxfm', 'vello_common'):
                del row['sourceProjection']
        data = json.dumps(dict(packages=self.packages)).encode()
        with patch.object(review.audit, 'NINE_INVENTORY', review.sha(data)):
            with self.assertRaisesRegex(ValueError, 'source TAR'):
                review.reconcile(self.history, data, self.tar)
            with patch.object(review, 'NINE_KIT', review.KIT), patch.object(review.audit, 'check_retired_inputs'):
                report = review.reconcile(self.history, data, self.tar)
            self.assertEqual(report['remainingSources'], ['pxfm v0.1.30', 'vello_common v0.2.0'])
            for key in report['remainingSources']:
                self.assertNotIn('retainedTerms', report['records'][key])

    def test_history_and_source_archive_pins_are_independent(self):
        with self.assertRaisesRegex(ValueError, 'historical worksheet'):
            review.reconcile(self.history + b' ', b'', self.tar)
        self.tar.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'source TAR'):
            self.verify()

    def test_inventory_must_describe_the_locked_original_and_selected_grant(self):
        for field, value in [('selected', 'Apache-2.0'), ('archiveSha256', '0'*64)]:
            with self.subTest(field=field), patch.dict(self.packages[0], {field: value}), \
                    self.assertRaisesRegex(ValueError, 'source selection'):
                self.verify()

    def test_reject_original_as_replacement(self):
        row = self.packages[0]
        row['sourceProjection']['archiveSha256'] = row['archiveSha256']
        with self.assertRaisesRegex(ValueError, 'Different source projection'):
            self.verify()

    def test_changed_credit_and_unreviewed_inventory(self):
        self.packages[0]['supplementalNotices'] = {'tools/rust-qa/kit-sources.json': '0'*64}
        with self.assertRaisesRegex(ValueError, 'Different notice'):
            self.verify()
        with self.assertRaisesRegex(ValueError, 'package inventory'):
            review.reconcile(self.history, b'{}', self.tar)

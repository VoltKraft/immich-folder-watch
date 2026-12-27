"""Mutation tests for the separate private SPDX documents."""
from copy import deepcopy
from io import BytesIO
import unittest
from zipfile import ZipFile

import msi_supplement as review


class SupplementTests(unittest.TestCase):
    def setUp(self):
        self.inventory = dict(msiSha256='product', installed={k: dict(sha256=k) for k in
                              (review.WORKER, review.EDITOR, review.NOTICES)})
        self.proofs = {k: dict(msiSha256='product', noticesSha256=review.NOTICES,
                              licenseConcluded=review.UNKNOWN) for k in review.REPORTS}
        self.proofs['arrangement'].update(imageSha256=review.EDITOR)
        self.proofs['editor'].update(imageSha256=review.EDITOR)
        self.proofs['worker'].update(workerSha256=review.WORKER)

    def test_require_the_exact_pair_and_existing_scope(self):
        review.same_product(self.proofs, self.inventory)
        for role, key in [('layout', 'msiSha256'), ('worker', 'workerSha256'), ('credits', 'noticesSha256'),
                          ('arrangement', 'imageSha256'), ('editor', 'imageSha256'), ('donors', 'licenseConcluded')]:
            changed = deepcopy(self.proofs)
            changed[role][key] = 'different'
            with self.subTest(role=role), self.assertRaises(ValueError):
                review.same_product(changed, self.inventory)

    def test_no_donor_credit_without_the_original_line(self):
        self.proofs['arrangement']['fontRecords'] = {str(n): dict(copyright=str(n%3)) for n in range(5)}
        with ZipFile(BytesIO(), 'w') as archive:
            archive.writestr(review.PNG, 'Sean Barrett')
            with self.assertRaisesRegex(ValueError, 'Missing credit'):
                review.credit_text(self.proofs, archive)

    def test_tool_identifier_includes_the_observer_version(self):
        self.assertRegex(review.CREATOR, r"^Tool: IFW-MSI-rights-supplement-[0-9]+[.][0-9]+$")

    def test_spdx_time_must_include_padding_and_utc_marker(self):
        for value in ('2026-1-1T1:2:3Z', '2026-01-01T00:00:00', '2026-02-29T00:00:00Z'):
            with self.subTest(value=value), self.assertRaises(ValueError):
                review.review(None, None, value)

    def test_partial_credits_do_not_change_any_concluded_license_or_attribute_dictionary_text(self):
        self.proofs['editor']['outlineSymbols'] = dict(charstring=dict(calls=172))
        self.proofs['worker']['indirect'] = ['sample']
        package = dict(licenseDeclared=review.PROJECT, licenseConcluded=review.UNKNOWN,
                       checksums=[dict(algorithm='SHA256', checksumValue='product')])
        files = {k: dict(licenseConcluded=review.UNKNOWN, copyrightText=review.UNKNOWN)
                 for k in self.inventory['installed']}
        review.apply_review(dict(packages=[package]), files, self.proofs, 'font', 'partial')
        self.assertEqual(package['copyrightText'], 'partial')
        self.assertEqual(files[review.EDITOR]['copyrightText'], 'font')
        self.assertEqual(files[review.WORKER]['copyrightText'], review.UNKNOWN)
        self.assertEqual({row['licenseConcluded'] for row in [package, *files.values()]}, {review.UNKNOWN})

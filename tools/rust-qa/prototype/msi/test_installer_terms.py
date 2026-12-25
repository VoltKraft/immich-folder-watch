"""Synthetic SPDX partitions for the two guarded installer families."""
import unittest
from unittest.mock import patch

import installer_terms as terms


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.items = {}
        self.installed = {}
        links = []
        for name in sorted(terms.INSTALLED | terms.SUPPORT | {terms.GUARD_STREAM}):
            license_id = terms.PROJECT
            if name in terms.OPEN:
                license_id = terms.UNKNOWN
            elif name == 'LICENSE':
                license_id = terms.VERBATIM
            elif name in terms.FACTS:
                license_id = 'NONE'
            self.items[name] = dict(SPDXID='File-' + name, fileName='./' + name, licenseConcluded=license_id,
                                    checksums=[dict(algorithm='SHA1', checksumValue='a'*40),
                                               dict(algorithm='SHA256', checksumValue='b'*64)])
            if name in terms.INSTALLED:
                self.installed[name] = dict(sha256='b'*64)
            if name not in terms.SUPPORT:
                links.append(dict(spdxElementId='MSI', relationshipType='CONTAINS', relatedSpdxElement='File-' + name))
        self.package = dict(SPDXID='MSI', packageVerificationCode=dict(
            packageVerificationCodeValue=terms.spdx_sha1(b'a'*40*13)))
        self.doc = dict(packages=[self.package], relationships=links, files=list(self.items.values()))

    def check(self):
        return terms.partition(self.doc, self.installed, 'b'*64)

    def test_combined_work_requires_declared_program_and_matching_project_root(self):
        row = dict(self.items[terms.WORKER], packageFileName=terms.WORKER, versionInfo='rev',
                   licenseDeclared=terms.PROJECT)
        inputs = dict(binary=terms.WORKER, rootPackage='root')
        root = dict(basis='project', terms=terms.PROJECT)
        def read():
            return terms.combined_work(dict(packages=[row]), terms.WORKER, 'rev', 'b'*64, inputs, {'root': root})
        self.assertTrue(read()['componentConditionsRetained'])
        for record, change in [(row, dict(versionInfo='old')), (row, dict(licenseDeclared='MIT')),
                               (root, dict(basis='worksheet')), (inputs, dict(binary=terms.EDITOR))]:
            with patch.dict(record, **change), self.assertRaisesRegex(ValueError, 'declaration'):
                read()

    def test_action_counts_and_four_companion_records_do_not(self):
        self.assertEqual(len(self.check()[0]), 17)
        links = self.doc['relationships']
        links.remove(next(link for link in links if link['relatedSpdxElement'] == 'File-' + terms.GUARD_STREAM))
        with self.assertRaisesRegex(ValueError, 'membership'):
            self.check()
        links.append(dict(spdxElementId='MSI', relationshipType='CONTAINS', relatedSpdxElement='File-Messages.mc'))
        with self.assertRaisesRegex(ValueError, 'membership'):
            self.check()

    def test_different_digest_or_unjustified_grant_is_rejected(self):
        for name, row in self.items.items():
            wrong = terms.UNKNOWN if row['licenseConcluded'] == terms.PROJECT else terms.PROJECT
            with self.subTest(name=name), patch.dict(row, licenseConcluded=wrong), self.assertRaisesRegex(
                    ValueError, 'conclusion'):
                self.check()
        with patch.dict(self.installed[terms.WORKER], sha256='d'*64), self.assertRaisesRegex(ValueError, 'bytes'):
            self.check()
        with patch.dict(self.package, packageVerificationCode={}), self.assertRaisesRegex(ValueError, 'verification'):
            self.check()
        self.doc['files'].append(self.items[terms.EDITOR])
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            self.check()

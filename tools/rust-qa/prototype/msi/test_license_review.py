"""Portable controls for the supplemental SPDX review. No installer is needed."""
from copy import deepcopy
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import license_review as review


class LicenseReview(unittest.TestCase):
    def setUp(self):
        names = [review.NOTICES, *review.COMPILERS, *map(review.receipt, review.COMPILERS)]
        self.files = {name: name.encode() for name in names}
        inventory = {name: dict(directory='app', sha256=review.digest(data)) for name, data in self.files.items()}
        self.inventory = dict(installed=inventory, revision=review.REVISION, msiSha256='a'*64,
                              projectLicenseEvidence=dict(license=review.PROJECT),
                              installerAction=dict(license=review.PROJECT))
        self.portable = dict(packages=[dict(SPDXID='SPDXRef-PortablePackage', versionInfo=review.REVISION,
                                            licenseDeclared=review.PROJECT)])
        rows = [dict(fileName='./app/' + name, SPDXID=f'SPDXRef-{i}', licenseConcluded=review.UNKNOWN,
                     checksums=[dict(algorithm='SHA256', checksumValue=item['sha256'])])
                for i, (name, item) in enumerate(inventory.items())]
        package = dict(licenseDeclared=review.UNKNOWN, licenseConcluded=review.UNKNOWN,
                       checksums=[dict(algorithm='SHA256', checksumValue='a'*64)])
        self.document = dict(files=rows, packages=[package], relationships=[], documentNamespace='https://example.org/a')

    def revise(self):
        document = deepcopy(self.document)
        review.revise(document, self.portable, self.inventory, self.files)
        return document

    def test_historical_counts_still_require_the_exact_granit_notice(self):
        ref = 'LicenseRef-GranitParserNotice-' + 'e' * 64
        matches = {}
        for grant, count in (('LicenseRef-FSF-Verbatim', 4), ('ISC', 43), ('blessing', 138), (ref, 1)):
            for _ in range(count):
                matches[len(matches)] = dict(observed=[grant])
        with patch.object(review, 'find_grants', return_value=({}, matches, ref)):
            self.assertEqual(review.notice_matches(None, None, None), ({}, matches))
            matches[len(matches)-1]['observed'] = ['different']
            with self.assertRaisesRegex(ValueError, 'notice text matches'):
                review.notice_matches(None, None, None)

    def test_scope_and_repeatable_distinct_namespace(self):
        document = self.revise()
        self.assertEqual(document, self.revise())
        self.assertNotEqual(document['documentNamespace'], self.document['documentNamespace'])
        package, = document['packages']
        self.assertEqual(package['licenseDeclared'], 'AGPL-3.0-only')
        self.assertEqual(package['licenseConcluded'], 'NOASSERTION')
        self.assertEqual(package['licenseInfoFromFiles'], ['NOASSERTION'])
        by_name = {Path(row['fileName']).name: row for row in document['files']}
        self.assertEqual(by_name[review.STARTER]['licenseConcluded'], 'AGPL-3.0-only')
        for name in (review.EDITOR, review.WORKER, review.NOTICES):
            self.assertEqual(by_name[name]['licenseConcluded'], 'NOASSERTION')
            self.assertTrue(by_name[name]['licenseComments'])
        for exe in review.COMPILERS:
            row = by_name[review.receipt(exe)]
            self.assertEqual((row['licenseConcluded'], row['licenseInfoInFiles']), ('NONE', ['NONE']))
            self.assertIn(dict(spdxElementId=row['SPDXID'], relationshipType='DOCUMENTATION_OF',
                               relatedSpdxElement=by_name[exe]['SPDXID']), document['relationships'])

    def test_file_text_observations_do_not_relicense_program_or_package(self):
        doc = self.revise()
        rows = {Path(row['fileName']).name: row for row in doc['files']}
        files = {name: dict(sha256=review.digest(self.files[name]), installerId=rows[name]['SPDXID'])
                 for name in (review.EDITOR, review.WORKER)}
        fonts = {n: dict(description=['SIL Open Font License, Version 1.1']) for n in range(5)}
        files[review.EDITOR]['components'] = fonts
        embedded = dict(msiSha256='a'*64, files=files)
        terms = dict(msiSha256='a'*64, noticesSha256=review.digest(self.files[review.NOTICES]), counts=dict(members=7))
        report = dict(msiSha256='a'*64)
        for obj, key in [(terms, 'msiSha256'), (terms, 'noticesSha256'), (files[review.EDITOR], 'installerId'),
                         (files[review.WORKER], 'sha256'), (fonts[1], 'description')]:
            with self.subTest(key=key), patch.dict(obj, {key: 'changed'}), self.assertRaises(ValueError):
                review.observations(self.revise(), report, embedded, terms)
        before = doc['documentNamespace']
        review.observations(doc, report, embedded, terms)
        self.assertNotEqual(before, doc['documentNamespace'])
        self.assertEqual(report['reviewedSpdxSha256'], review.digest(review.encode(doc)))
        self.assertEqual(rows[review.EDITOR]['licenseInfoInFiles'], ['OFL-1.1'])
        for name in (review.WORKER, review.NOTICES):
            self.assertNotIn('licenseInfoInFiles', rows[name])
        for item in (rows[review.EDITOR], rows[review.WORKER], rows[review.NOTICES], doc['packages'][0]):
            self.assertEqual(item['licenseConcluded'], 'NOASSERTION')

    def test_every_reviewed_file_needs_its_own_cabinet_and_spdx_digest(self):
        for name, data in self.files.items():
            self.files[name] = data + b' appended text'
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Different installed'):
                self.revise()
            self.files[name] = data
        self.document['files'][0]['checksums'] *= 2
        with self.assertRaisesRegex(ValueError, 'Different installed'):
            self.revise()

    def test_extra_receipt_or_repeated_row_does_not_inherit_the_decision(self):
        rows = self.document['files']
        rows.append(dict(rows[-1], fileName='./app/other-compiler.json'))
        with self.assertRaisesRegex(ValueError, 'unresolved'):
            self.revise()
        rows[-1] = rows[0]
        with self.assertRaisesRegex(ValueError, 'unresolved'):
            self.revise()

    def test_mismatched_declaration_guard_or_revision(self):
        for obj, field in ((self.portable['packages'][0], 'licenseDeclared'), (self.inventory, 'revision'),
                           (self.inventory['installerAction'], 'license'), (self.inventory, 'msiSha256')):
            with patch.dict(obj, {field: 'changed'}), self.assertRaisesRegex(ValueError, 'declaration'):
                self.revise()

    def test_repackaged_compiler_rejected_even_with_plausible_internal_names(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            stem = 'windows-compiler-x64'
            with ZipFile(folder / f'{stem}-{review.REVISION}.zip', 'w') as archive:
                archive.writestr(review.COMPILERS[review.WORKER], b'{}')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                review.rebuild.original_bytes(folder, stem)

    def test_payload_and_rebuilt_starter_must_match_native_receipt(self):
        exe = review.STARTER
        name = review.receipt(exe)
        image = b'controlled'
        obj = dict(revision=review.REVISION, target='x64', sha256=review.digest(image), sourceSha256='b'*64)
        raw = json.dumps(obj).encode()
        record = dict(compilerReceipt=name, compilerReceiptSha256=review.digest(raw), imports=[], **obj)
        files = {name: raw, exe: image}
        stream = io.BytesIO()
        with ZipFile(stream, 'w') as z:
            z.writestr('build.json', raw)
            z.writestr(exe, image)
        with ZipFile(stream) as z, patch.object(review, 'COMPILERS', {exe: 'build.json'}):
            args = z, files, dict(programs={exe: record}), 'x64'
            self.assertEqual(review.programs(*args, {exe: obj})[name]['sha256'], review.digest(raw))
            with self.assertRaisesRegex(ValueError, 'starter rebuild'):
                review.programs(*args, {exe: dict(obj, sha256='c'*64)})
            files[name] += b' '
            with self.assertRaisesRegex(ValueError, 'compiler receipt'):
                review.programs(*args, {exe: obj})


if __name__ == '__main__':
    unittest.main()

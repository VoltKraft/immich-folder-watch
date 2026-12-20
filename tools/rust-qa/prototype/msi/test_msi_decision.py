"""Mutation checks for intact installer decisions and successor alignment."""
from copy import deepcopy
import unittest
from unittest.mock import patch

import installer_terms as installer
import msi_decision as audit


class Decisions(unittest.TestCase):
    def test_duplicates_follow_occurrence_order(self):
        old = b'zfoo...foo'
        new = b'foooooofoox'
        self.assertEqual(audit.occurrence(old, new, 7, b'foo'), 7)
        self.assertEqual(audit.occurrence(old, new, 1, b'foo'), 0)
        for altered in (b'foo', b'foofoofoo', b''):
            with self.assertRaisesRegex(ValueError, 'multiplicity'):
                audit.occurrence(old, altered, 7, b'foo')
        with self.assertRaisesRegex(ValueError, 'original'):
            audit.occurrence(old, new, 2, b'foo')

    def test_same_id_requires_same_text(self):
        ref = dict(licenseId='LicenseRef-Example', extractedText='One permission.')
        doc = dict(hasExtractedLicensingInfos=[ref])
        self.assertEqual(audit.references(doc, [dict(ref, comment='other evidence')]), {ref['licenseId']})
        self.assertEqual(doc['hasExtractedLicensingInfos'], [ref])
        with self.assertRaisesRegex(ValueError, 'Conflicting'):
            audit.references(doc, [dict(ref, extractedText='Altered permission.')])

    def test_package_keeps_exception_and_excludes_support_files(self):
        package = dict(licenseDeclared=audit.PROJECT, licenseConcluded=audit.UNKNOWN)
        doc = dict(hasExtractedLicensingInfos=[], packages=[package])
        rows = {k: dict(licenseConcluded='NONE') for k in installer.INSTALLED}
        rows[installer.GUARD_STREAM] = dict(licenseConcluded=audit.PROJECT)
        rows['Messages.mc'] = dict(licenseConcluded='Zlib')
        terms = ['MIT AND (Apache-2.0 WITH LLVM-exception)', 'MIT', 'BSD-3-Clause']
        targets = {k: dict(licenseConcluded=v, licenseComments='scope', hasExtractedLicensingInfos=[])
                   for k, v in zip(audit.HOSTS.values(), terms)}
        self.assertEqual(audit.conclude(doc, rows, targets), (4, 0))
        self.assertEqual(package['licenseConcluded'],
                         '(Apache-2.0 WITH LLVM-exception) AND AGPL-3.0-only AND BSD-3-Clause AND MIT')
        for incomplete in ('LicenseRef-Missing', audit.UNKNOWN):
            package['licenseConcluded'] = audit.UNKNOWN
            targets['editor']['licenseConcluded'] = incomplete
            with self.assertRaisesRegex(ValueError, 'Incomplete'):
                audit.conclude(doc, rows, targets)

    def test_project_identity_may_change_but_selections_cannot(self):
        programs = {n: dict(sha256='a', compilerReceiptSha256='b') for n in
                    (audit.EDITOR, audit.WORKER, audit.STARTER)}
        before = dict(revision=audit.CURRENT, programs=programs, packages={'dependency': 'MIT'})
        files = {k: dict(checksums=[dict(algorithm='SHA256', checksumValue='c')])
                 for n in programs for k in (n, audit.receipt(n))}
        after = dict(deepcopy(before), revision=audit.SUCCESSOR)
        for row in after['programs'].values():
            row.update(sha256='c', compilerReceiptSha256='c')
        audit.align_manifest(before, after, files)
        after['packages']['dependency'] = 'Zlib'
        with self.assertRaisesRegex(ValueError, 'manifest'):
            audit.align_manifest(before, after, files)

    def test_guard_rejects_an_ordinal_or_unverified_compiler(self):
        guard = installer.process_guard
        revision = installer.NAMED_REVISION
        image = installer.named_imports.IMAGES[installer.GUARD]['x64']
        row = guard.named_receipt('x64', revision, image, {})
        def check(value):
            return installer.named_guard('x64', revision, audit.encode(value), guard.SOURCE.read_bytes())
        with self.assertRaisesRegex(ValueError, 'compiler'):
            check(row)
        with patch.object(guard, 'verify_codegen') as verify:
            self.assertEqual(check(row), row)
            verify.assert_called_once_with({}, installer.TARGETS['x64'], named=True)
            for change in (dict(imports=guard.IMPORTS), dict(sdkImportLibrarySha256={}),
                           dict(importBuilderSha256='other'), dict(generatedImportSha256={})):
                with self.assertRaisesRegex(ValueError, 'named process guard'):
                    check(dict(row, **change))

    def test_native_source_and_preassembled_object_stay_bound(self):
        old = dict(exactObject=False, candidateSha256='source', memberSha256='old', generator='script')
        new = dict(old, memberSha256='rebuilt')
        audit.align_native({'x': old}, {'x': new})
        for row in [dict(new, candidateSha256='other'), dict(new, generator='other'), dict(new, exactObject=True)]:
            with self.assertRaises(ValueError):
                audit.align_native({'x': old}, {'x': row})
        with self.assertRaises(ValueError):
            audit.align_native({'x': dict(old, exactObject=True)}, {'x': dict(new, exactObject=True)})

"""Regression cases for decisions with different software and documentation scopes."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import check_snippets as check
import msi_obligations as audit


class Decisions(unittest.TestCase):
    def test_program_requires_the_exact_application_and_source(self):
        image = dict(name='example', SPDXID='SPDXRef-Exe', primaryPackagePurpose='APPLICATION',
                     checksums=[dict(algorithm='SHA256', checksumValue='a'*64)],
                     licenseDeclared=audit.PROJECT, licenseConcluded=audit.UNKNOWN)
        root = dict(name='crate', SPDXID='SPDXRef-Root', primaryPackagePurpose='SOURCE',
                    licenseConcluded=audit.PROJECT)
        link = dict(spdxElementId=image['SPDXID'], relatedSpdxElement=root['SPDXID'],
                    relationshipType='GENERATED_FROM')
        portable = dict(packages=[image, root], relationships=[link])
        doc = dict(relationships=[])
        row = dict(image, SPDXID='SPDXRef-File')
        audit.link_program(doc, portable, row, 'example', 'crate')
        copy, = doc['relationships']
        self.assertEqual(copy['relationshipType'], 'COPY_OF')
        self.assertEqual(copy['relatedSpdxElement'], 'DocumentRef-Portable:SPDXRef-Exe')
        for record, changes in [(root, dict(licenseConcluded='MIT')), (link, dict(relatedSpdxElement='other')),
                                (row, dict(checksums=[dict(algorithm='SHA256', checksumValue='b'*64)])),
                                (image, dict(licenseConcluded=audit.PROJECT))]:
            with patch.dict(record, changes), self.assertRaises(ValueError):
                audit.link_program(doc, portable, row, 'example', 'crate')
        self.assertEqual(len(doc['relationships']), 1)

    def test_rfc_preserves_surrounding_text_and_original_newlines(self):
        part = dict(first=2, last=2, selection='BSD-3-Clause', sha256=audit.digest(b'rule\r\n'))
        raw = b'title\nrule\r\nend'
        self.assertEqual(list(audit.split_rfc(raw, [part], 'MIT')),
                         [(0, b'title\n', 'MIT'), (6, b'rule\r\n', 'BSD-3-Clause'), (12, b'end', 'MIT')])
        for data, parts in [(raw, [part, part]), (raw.replace(b'\r', b''), [part])]:
            with self.assertRaisesRegex(ValueError, 'RFC'):
                list(audit.split_rfc(data, parts, 'MIT'))

    def test_same_source_different_terms(self):
        self.assertEqual(audit.selection(dict(treatment='DPI-guide'), b''), 'Apache-2.0')
        self.assertEqual(audit.selection(dict(treatment='DPI-libm'), b''), 'MIT')
        self.assertEqual(audit.selection(dict(treatment='test-dedication'), b'code below'), 'MIT')
        row = dict(treatment='W3C-20150513', packages=['cursor-icon v1.2.0'])
        self.assertEqual(audit.selection(row, b'CursorIcon credit'), 'MIT')
        with self.assertRaisesRegex(ValueError, 'Template'):
            audit.selection(row, b'BEGINNING OF W3C LICENSE')

    def test_path_and_port_are_different(self):
        row = dict(treatment='source-path')
        self.assertEqual(audit.selection(row, b'// origin: math.c\n'), audit.FACT)
        self.assertEqual(audit.selection(row, b'// origin: math.c. Ported to generic Rust algorithm in 2025, TG.'), 'MIT')
        for data in (b'// origin: unknown', b'// origin: math.c\nother.c'):
            with self.assertRaises(ValueError):
                audit.selection(row, data)

    def test_mixed_and_shared_credits(self):
        row = dict(treatment='plural-disclaimer', packages=['rustls-webpki v0.103.17', 'untrusted v0.9.0'])
        self.assertEqual(audit.selection(row, b''), audit.WEB + ' AND ' + audit.UNTRUSTED)
        self.assertEqual(audit.selection(dict(treatment='pxfm-credits'), b''), audit.UNKNOWN)
        with self.assertRaisesRegex(ValueError, 'Unreviewed'):
            audit.selection(dict(treatment='other'), b'')
        with self.assertRaisesRegex(ValueError, 'shaping'):
            audit.harfbuzz(b'changed', b'')

    def test_generator_comment_has_three_owners_and_no_unicode_data(self):
        row = dict(treatment='Unicode-3.0', packages=['unicode-properties v0.1.5',
                   'unicode-segmentation v1.13.3', 'unicode-width v0.2.3'])
        files = {'crates/' + name.replace(' v', '-') + '/LICENSE-MIT': b'original' for name in row['packages']}
        with patch.object(audit, 'digest', return_value='7b63ecd5f1902af1b63729947373683c32745c16a10e8e6292e2e2dcd7e90ae0'):
            self.assertEqual(audit.generator_credits(row, files).count('/LICENSE-MIT'), 3)
        with self.assertRaisesRegex(ValueError, 'generator license'):
            audit.generator_credits(row, files)
        with self.assertRaisesRegex(ValueError, 'generator owners'):
            audit.generator_credits(dict(row, packages=row['packages'][:1]), files)

    def test_supplements_are_not_interchangeable(self):
        with tempfile.TemporaryDirectory() as work, patch.dict(check.OBLIGATIONS, x64=audit.digest(b'{}')):
            path = Path(work)/'fixture.json'
            path.write_bytes(b'{}')
            self.assertEqual(check.reviewed_input(path, 'x64', obligations=True), {})
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                check.reviewed_input(path, 'x64')
            path.write_bytes(b'{"licenseConcluded":"MIT"}')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                check.reviewed_input(path, 'x64', obligations=True)

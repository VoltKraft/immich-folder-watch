"""Portable controls for the non-Apache notice documents. No package or network dependency."""
import unittest
from unittest.mock import patch

import standalone_rights as rights
from test_apache_rights import crate


class StandaloneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = rights.ROOT / 'rust/audit/notices'
        cls.standard = (cls.root / 'accesskit-MIT').read_bytes()
        cls.body = rights.compact(cls.standard)
        assert rights.digest(cls.body.encode()) == rights.MIT

    def test_mit_application_and_boundaries(self):
        credit = (self.root / 'renderdoc-sys-1.1.0-RenderDoc-header').read_bytes()
        self.assertIn('Baldur Karlsson', rights.mit(credit, self.body, 'MIT')['attribution'])
        self.assertEqual(rights.mit(self.standard, self.body, 'MIT')['attribution'], '')
        named = b'MIT License\nCopyright A\nCopyright B\n' + self.standard
        self.assertEqual(rights.mit(named, self.body, 'MIT')['attribution'], 'Copyright A Copyright B')
        for data in (b'Extra conditions\n' + self.standard, self.standard + b' other terms',
                     self.body.replace('shall', 'may').encode()):
            with self.assertRaises(ValueError):
                rights.mit(data, self.body, 'MIT')

    def test_mit_disclaimer_is_mandatory(self):
        text = self.body.replace('permission notice', 'permission notice (including the next paragraph)')
        group = 'MIT with explicit following paragraph'
        rights.mit(text.encode(), self.body, group)
        for data in (self.standard, text.split('THE SOFTWARE IS PROVIDED')[0].encode()):
            with self.assertRaises(ValueError):
                rights.mit(data, self.body, group)

    def test_changed_credit_and_overlap(self):
        key = 'crates/package/LICENSE'
        owners = {'package': dict(notices=[key])}
        data = b'Copyright A\n' + self.standard
        target = dict(cargoDocuments={'MIT': [key]}, repositoryDocuments={})
        index = {key: dict(group='MIT', packages=['package'], sha256=rights.digest(data))}
        with patch.dict(rights.INDEX, x64=rights.digest(rights.encode(index))):
            self.assertEqual(rights.select(target, {key: data}, owners, 'x64'), index)
            with self.assertRaisesRegex(ValueError, 'credit'):
                rights.select(target, {key: self.standard}, owners, 'x64')
            with self.assertRaisesRegex(ValueError, 'owner'):
                rights.select(target, {key: data}, {}, 'x64')
            target['repositoryDocuments']['MIT'] = [key]
            with self.assertRaisesRegex(ValueError, 'Overlapping'):
                rights.select(target, {key: data}, owners, 'x64')

    def test_source_has_own_license_and_all_named_credits(self):
        manifest = ('example-1/Cargo.toml', b'[package]\nlicense = "MIT/Apache-2.0"\n')
        authors = ('example-1/AUTHORS', b'Example')
        data = crate(manifest, authors)
        row = dict(sha256=rights.digest(data), declared='MIT OR Apache-2.0',
                   members={authors[0]: rights.digest(authors[1])})
        rights.check_source(data, row)
        for changes in (dict(declared='MIT'), dict(members={}), dict(members={authors[0]: rights.digest(b'')})):
            with self.assertRaises(ValueError):
                rights.check_source(data, row | changes)
        for raw in (crate(manifest), crate(manifest, authors, authors), crate(authors),
                    crate(manifest, authors, ('example-1/sub/Notice.md', b'Extra'))):
            with self.assertRaises(ValueError):
                rights.check_source(raw, row | dict(sha256=rights.digest(raw)))

    def test_repository_credit_is_compared_to_cargo(self):
        path = rights.AUDIT + 'unicode-bidi-AUTHORS'
        data = b'Donor'
        source = dict(members={})
        package = dict(licenseDeclared='MIT', notices=[path])
        args = (source, package, 'unicode-bidi v0.3.18', {path: data})
        self.assertEqual(rights.associate(*args, dict(notices={path: rights.digest(data)})), [path])
        self.assertEqual(source['members'], {'unicode-bidi-0.3.18/AUTHORS': rights.digest(data)})
        with self.assertRaises(ValueError):
            rights.associate(*args, dict(notices={path: rights.digest(b'Other')}))

    def test_binary_redistribution_clause(self):
        text = (self.root / 'mingw-w64-COPYING').read_bytes()
        rights.treatment('COPYING', text, 'ZPL-2.1', {}, {})
        with self.assertRaises(ValueError):
            rights.treatment('COPYING', text.replace(b'must reproduce', b'may reproduce'), 'ZPL-2.1', {}, {})

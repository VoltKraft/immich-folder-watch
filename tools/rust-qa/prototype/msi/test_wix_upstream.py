"""Inert archive and metadata tests for the recipient-side WiX checks."""
from io import BytesIO
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

import wix_package_terms as terms
import wix_upstream as upstream


def selected(entries, paths):
    stream = BytesIO()
    with tarfile.open(fileobj=stream, mode='w') as tree:
        for name, data in entries:
            record = tarfile.TarInfo(f'wix-{upstream.sdk.WIX_REVISION}/' + name)
            if data is None:
                record.type = tarfile.SYMTYPE
                record.linkname = 'other.cs'
            else:
                record.size = len(data)
            tree.addfile(record, BytesIO(data or b''))
    stream.seek(0)
    with tarfile.open(fileobj=stream) as tree:
        return upstream.originals(tree, paths)


class Originals(unittest.TestCase):
    def test_select_only_required_inputs(self):
        data = selected([('a.cs', b'good'), ('a.exe', b'excluded')], {'a.cs'})
        self.assertEqual(data, {'a.cs': b'good'})

    def test_missing_duplicate_or_link(self):
        for rows in ([], [('a.cs', b'1'), ('a.cs', b'2')], [('a.cs', None)]):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                selected(rows, {'a.cs'})

    def test_original_inventory(self):
        data = json.load(upstream.sdk.original(upstream.REFERENCE, upstream.PIN))
        self.assertEqual(set(data), {'bindings', 'originalHost'})
        self.assertEqual(len(data['originalHost']), 34)
        self.assertEqual(upstream.sdk.binding.canonical(data['originalHost']), upstream.sdk.binding.BINDER)
        self.assertEqual(len(data['bindings']['newerLocalVersions']), 7)

    def test_no_output_on_input_changes(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'fake').write_bytes(b'unverified')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                upstream.recover(root / 'missing', root / 'fake', root / 'out')
            self.assertFalse((root / 'out').exists())

    def test_archive_must_match_and_never_replace(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'staging.zip'
            with self.assertRaisesRegex(ValueError, 'Different archive'):
                upstream.stage({'a.cs': b'replacement'}, 'report.json', {}, path, '0' * 64)
            before = path.read_bytes()
            with self.assertRaises(FileExistsError):
                upstream.stage({}, 'report.json', {}, path, upstream.sha(before))
            self.assertEqual(path.read_bytes(), before)


def flags(text):
    with ZipFile(BytesIO(), 'w') as z:
        z.writestr('example.nuspec', '<package xmlns="urn:test"><metadata><id>Example</id><version>1</version>'
                   + text + '</metadata></package>')
        return terms.manifest(z, 'Example', '1')['requireLicenseAcceptance']


class PackageTerms(unittest.TestCase):
    def test_distinguish_false_and_omitted(self):
        self.assertIsNone(flags(''))
        for value in ('TRUE', 'False'):
            self.assertEqual(flags(f'<requireLicenseAcceptance>{value}</requireLicenseAcceptance>'), value.lower())

    def test_refuse_ambiguous(self):
        field = '<requireLicenseAcceptance>true</requireLicenseAcceptance>'
        for text in (field * 2, field.replace('true', 'yes'), field.replace('true', '')):
            with self.subTest(text=text), self.assertRaisesRegex(ValueError, 'Ambiguous'):
                flags(text)

    def test_whole_reference_outside_selected_set(self):
        row = dict(license=None, licenseUrl='https://github.com/Microsoft/dotnet/blob/master/LICENSE')
        with ZipFile(BytesIO(), 'w') as z:
            z.writestr('unused.dll', b'reference')
            with self.assertRaisesRegex(ValueError, 'Whole reference'):
                terms.inspect_reference(z, terms.FRAMEWORK, row, {'host': {'renamed.dll': upstream.sha(b'reference')}})

    def test_development_dependency_needs_license(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            (root / 'LICENSE').write_bytes(b'unverified')
            with self.assertRaisesRegex(ValueError, 'SHA-256'):
                terms.review(root, root, root / 'LICENSE')

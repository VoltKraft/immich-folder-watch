"""Synthetic controls for the historical Windows Update fixture review."""
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import wix_update as check


class HistoricalUpdate(unittest.TestCase):
    def setUp(self):
        self.record = dict(sourceSha256=check.WIX_SOURCE, pairs=[
            dict(number=n, arch=arch, final=None if n == 1 else f'{n}-{arch}')
            for n in range(1, 14) for arch in ('x64', 'arm64')])

    def test_only_final_companions_count(self):
        copies = check.occurrences(self.record)
        self.assertEqual(len(copies), 24)
        self.assertEqual({row['run'] for row in copies}, set(range(2, 14)))

    def test_ambiguous_or_unrelated_copies_fail(self):
        for field, value in (('final', None), ('final', '2-arm64'), ('arch', 'arm64'), ('number', 1)):
            with patch.dict(self.record['pairs'][2], {field: value}), self.assertRaises(ValueError):
                check.occurrences(self.record)
        with self.assertRaises(ValueError):
            check.occurrences(dict(self.record, sourceSha256='other'))

    def test_wrong_manifest_stops_before_reading_the_tar(self):
        with patch.object(check, 'fixture') as read, self.assertRaises(ValueError):
            check.review(Path(__file__), None, None)
        read.assert_not_called()

    def test_unauthenticated_input_cannot_reach_the_cabinet_reader(self):
        for data in (b'This is a fake MSU package\n', b'MSCF' + bytes(309540)):
            with patch.object(check, 'cabinet') as read, self.assertRaisesRegex(ValueError, 'Microsoft update'):
                check.metadata(data)
            read.assert_not_called()

    def test_download_comparison_fails_on_changed_bytes(self):
        with (patch.object(check, 'original', return_value=BytesIO(json.dumps(self.record).encode())),
              patch.object(check, 'fixture', return_value=b'example'),
              self.assertRaisesRegex(ValueError, 'external update')):
            check.review(None, None, None, Path(__file__))

    def test_distinguish_placeholder_from_microsoft_cabinet(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'sample.tar.gz'
            with check.tarfile.open(path, 'w:gz') as archive:
                for name in (check.FAKE, check.REAL):
                    data = b'This is a fake MSU package\n' if name == check.REAL else b'other'
                    member = check.tarfile.TarInfo('wix-' + check.WIX_REVISION + '/' + name)
                    member.size = len(data)
                    archive.addfile(member, BytesIO(data))
            with (patch.object(check, 'WIX_SOURCE', check.sha(path.read_bytes())),
                  self.assertRaisesRegex(ValueError, 'fixtures')):
                check.fixture(path)

    def test_licensing_search_includes_british_spelling_and_utf16le(self):
        for text in ('EULA', 'licence agreement', 'License Terms', 'Terms of Use', 'REDISTRIBUTION'):
            self.assertIsNotNone(check.TERMS.search(text.encode('utf-16le').replace(b'\x00', b'')))
        self.assertIsNone(check.TERMS.search(b'LicenseInfoSuites'))

    def test_update_at_any_product_boundary_stops_comparison(self):
        for point in ('sdk', 'installed', 'guard', 'message'):
            data = BytesIO()
            facts = dict(architecture='x64', revision=check.wix_sources.REVISION, sha256=check.sha(b'msi'),
                         repeatedSha256=check.sha(b'msi'), files=dict.fromkeys(range(11), 'file'),
                         eventMessages=dict(sha256='message'), processGuard=dict(sha256='guard'))
            sdk = {'compiler': 'tool'}
            if point == 'sdk':
                sdk['compiler'] = check.UPDATE
            elif point == 'installed':
                facts['files'][0] = check.UPDATE
            else:
                facts['processGuard' if point == 'guard' else 'eventMessages']['sha256'] = check.UPDATE
            with ZipFile(data, 'w') as archive:
                archive.writestr('build.json', json.dumps(facts))
                archive.writestr('sdk.json', '{}')
                archive.writestr('prototype.msi', b'msi')
            with (patch.object(check.wix_sources, 'original', return_value=data.getvalue()),
                  patch.object(check.wix_sources.private_receipts, 'verify', return_value=sdk),
                  patch.dict(check.wix_sources.ARCHES, {'x64': 'x64'}, clear=True),
                  self.assertRaisesRegex(ValueError, 'Unexpected product')):
                check.products(None)

"""Use synthetic NuGet cache records only. No package restore or binary tools."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import wix_operator as check


class LocalRestores(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.feed = Path(work.name).resolve() / 'artifacts'
        self.feed.mkdir()
        self.cache = self.feed.parent / 'packages'
        self.sdk = self.package('WixToolset.Sdk')

    def package(self, label):
        name = f'{label}.6.0.2.nupkg'
        data = label.encode()
        (self.feed / name).write_bytes(data)
        folder = self.cache / label.lower() / '6.0.2'
        folder.mkdir(parents=True)
        (folder / '.nupkg.metadata').write_text(json.dumps({'source': str(self.feed)}))
        copy = folder / name.lower()
        copy.write_bytes(data)
        return copy

    def test_only_local_wix_restores(self):
        paths = [self.sdk, self.package('WixInternal.Tasks'), self.package('wix')]
        (self.cache / 'somever').mkdir()
        self.assertEqual(check.compare(self.feed, self.cache), {p.name: check.sha(p.read_bytes()) for p in paths})

    def test_no_sdk_restore(self):
        self.sdk.parent.parent.rename(self.cache / 'unrelated')
        with self.assertRaisesRegex(ValueError, 'No WiX SDK'):
            check.compare(self.feed, self.cache)

    def test_stale_internal_package(self):
        self.package('WixInternal.Tasks').write_bytes(b'different')
        with self.assertRaisesRegex(ValueError, 'Different restored bytes'):
            check.compare(self.feed, self.cache)

    def test_missing_local_output(self):
        self.package('wix')
        (self.feed / 'wix.6.0.2.nupkg').unlink()
        with self.assertRaisesRegex(ValueError, 'Missing or ambiguous'):
            check.compare(self.feed, self.cache)

    def test_external_restore_source_despite_matching_bytes(self):
        (self.sdk.parent / '.nupkg.metadata').write_text('{"source":"https://example.invalid/"}')
        with self.assertRaisesRegex(ValueError, 'outside local feed'):
            check.compare(self.feed, self.cache)

    def test_no_restore_metadata(self):
        (self.sdk.parent / '.nupkg.metadata').unlink()
        with self.assertRaisesRegex(ValueError, 'Incomplete restore'):
            check.compare(self.feed, self.cache)

    def test_repackaging_known_vendor_archive(self):
        with patch.object(check.evidence.build, 'WIX', check.sha(self.sdk.read_bytes())):
            with self.assertRaisesRegex(ValueError, 'precompiled SDK'):
                check.compare(self.feed, self.cache)

    def test_source_digest_before_tar_parsing(self):
        with self.assertRaisesRegex(ValueError, 'archive SHA-256'):
            check.declarations(self.sdk)

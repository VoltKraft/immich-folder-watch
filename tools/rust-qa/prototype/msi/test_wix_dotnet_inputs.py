"""Synthetic files only. The SDK comparison must not launch any executable."""
from hashlib import sha256, sha512
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import wix_dotnet_inputs as reader


class DotnetInputs(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.host = self.root / 'dotnet.exe'
        self.host.write_bytes(b'host ten')
        pins = {}
        media = {}
        for version in ('6', '10'):
            scope = 'sdk/' + version
            folder = self.root / scope
            folder.mkdir(parents=True)
            raw = version.encode()
            (folder / 'example.dll').write_bytes(raw)
            files = {scope: reader.summary({'example.dll': sha256(raw).hexdigest()})}
            pins['SDK' + version] = files
            path = self.root / ('sdk' + version + '.zip')
            with ZipFile(path, 'w') as z:
                z.writestr(scope + '/example.dll', raw)
                z.writestr('dotnet.exe', b'host six' if version == '6' else self.host.read_bytes())
                z.writestr(scope + '0/ignored.dll', b'unrelated')
            media[path.name] = (files, sha512(path.read_bytes()).hexdigest())
        self.enterContext(patch.multiple(reader, **pins, MEDIA=media, HOST=sha256(self.host.read_bytes()).hexdigest()))
        self.dll = self.root / 'sdk/6/example.dll'

    def test_zip_and_installed_views_match_without_claims(self):
        result = reader.compare(self.root, True)
        self.assertEqual(reader.compare(self.root, False), result)
        self.assertEqual(result['fileCount'], 3)
        self.assertFalse(result['entitlementVerified'])
        self.assertFalse(result['installedBuildVerified'])

    def test_changed_archive_rejected_before_reading_members(self):
        (self.root / 'sdk10.zip').write_bytes(b'not a zip')
        with self.assertRaisesRegex(ValueError, 'Different sdk10'):
            reader.compare(self.root, True)

    def test_shared_host_must_match_newer_zip(self):
        self.host.write_bytes(b'host six')
        with self.assertRaisesRegex(ValueError, 'shared'):
            reader.compare(self.root, False)

    def test_extra_changed_missing_or_renamed_files(self):
        extra = self.dll.with_name('other.dll')
        extra.write_bytes(b'6')
        for action in ('extra', 'changed', 'missing', 'renamed'):
            if action == 'changed':
                extra.unlink()
                self.dll.write_bytes(b'changed')
            if action == 'missing':
                self.dll.unlink()
            if action == 'renamed':
                extra.write_bytes(b'6')
            with self.subTest(action=action), self.assertRaisesRegex(ValueError, 'under sdk/6'):
                reader.compare(self.root, False)

    @unittest.skipIf(os.name == 'nt', 'Link creation may need elevated privileges')
    def test_linked_file_and_tree_are_rejected(self):
        moved = self.root / 'outside'
        self.dll.rename(moved)
        self.dll.symlink_to(moved)
        with self.assertRaisesRegex(ValueError, 'Indirect'):
            reader.compare(self.root, False)
        self.dll.unlink()
        moved.rename(self.dll)
        folder = self.dll.parent
        folder.rename(moved)
        folder.symlink_to(moved, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, 'Indirect'):
            reader.compare(self.root, False)

    def test_python_temporary_directory_fallback_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'another temporary'):
            reader.check_temp(self.root)

    def test_burn_case_lookup_and_cleanup(self):
        base = Path(tempfile.gettempdir())
        if (self.root / 'DOTNET.EXE').exists():
            reader.check_temp(base)
        else:
            with self.assertRaisesRegex(ValueError, 'case-insensitive'):
                reader.check_temp(base)

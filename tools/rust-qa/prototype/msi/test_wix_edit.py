"""Inert regression tests for private source staging and intentional edits."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import wix_edit_build as builder
import wix_edit_sources as stage


class EditTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.files = {'Program.cs': b'first', 'native.cpp': b'second', 'LICENSE.TXT': b'notice',
                      'recipe.json': b'{}'}
        for name, data in self.files.items():
            (self.root / name).write_bytes(data)
        (self.root / 'SHA256SUMS').write_bytes(stage.manifest(self.files))

    def test_edit_list_is_exact(self):
        self.assertEqual(builder.check_sources(self.root, []), {})
        for key in ('Program.cs', 'native.cpp'):
            (self.root / key).write_bytes(b'edited')
        for edits in ([], ['Program.cs'], ['native.cpp'], ['Program.cs', 'native.cpp', 'other.h']):
            with self.subTest(edits=edits), self.assertRaisesRegex(ValueError, 'exact edited'):
                builder.check_sources(self.root, edits)
        self.assertEqual(builder.check_sources(self.root, ['Program.cs', 'native.cpp']),
                         dict.fromkeys(['Program.cs', 'native.cpp'], stage.sha(b'edited')))

    def test_no_notice_or_recipe_override(self):
        for key in ('LICENSE.TXT', 'recipe.json'):
            path = self.root / key
            path.write_bytes(b'edited')
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'exact edited'):
                builder.check_sources(self.root, [key])
            path.write_bytes(self.files[key])

    def test_inventory_changes(self):
        extra = self.root / 'wixnative.exe'
        extra.write_bytes(b'inert')
        with self.assertRaisesRegex(ValueError, 'extra source'):
            builder.check_sources(self.root, [])
        extra.unlink()
        (self.root / 'native.cpp').unlink()
        with self.assertRaisesRegex(ValueError, 'Missing'):
            builder.check_sources(self.root, ['native.cpp'])

    def test_output_separate(self):
        with self.assertRaisesRegex(ValueError, 'outside'):
            builder.build(self.root, self.root, self.root, self.root / 'out', [])
        with self.assertRaises(FileExistsError):
            builder.build(self.root, self.root, self.root, self.root.parent, [])

    def test_unauthenticated_managed_archive(self):
        with self.assertRaisesRegex(ValueError, 'SHA-256'):
            stage.prepare(self.root / 'Program.cs', self.root, self.root / 'result')
        self.assertFalse((self.root / 'result').exists())

    def test_native_tree_includes_unmodified_headers_and_projects(self):
        native = self.root / 'native'
        native.mkdir()
        files = {str(i) + '.h': b'header' for i in range(142)}
        files['project.vcxproj'] = b'project'
        for key, raw in files.items():
            (native / key).write_bytes(raw)
        for name in ('receipt.json', 'wixnative.exe'):
            (native / name).write_bytes(b'not needed')
        with patch.object(stage, 'NATIVE', stage.sha(stage.manifest(files))):
            self.assertEqual(stage.native_sources(native), files)
            (native / '0.h').write_bytes(b'different')
            with self.assertRaisesRegex(ValueError, 'manifest'):
                stage.native_sources(native)
            (native / 'other.exe').write_bytes(b'not expected')
            with self.assertRaisesRegex(ValueError, 'native file'):
                stage.native_sources(native)

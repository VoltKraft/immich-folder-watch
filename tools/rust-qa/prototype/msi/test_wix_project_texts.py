"""Offline regression checks for the pinned IFW recipes."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import wix_project_texts as recipes


class RecipeTests(unittest.TestCase):
    def test_exact_manifest_before_network(self):
        manifest = Path(recipes.__file__).with_name('wix-edited-recipes.sha256')
        data = manifest.read_bytes()
        files = recipes.paths(data)
        self.assertIn('LICENSE', files)
        self.assertIn('tools/rust-qa/prototype/msi/WiX-6.0.2-LICENSE.txt', files)
        with tempfile.TemporaryDirectory() as tmp, patch.object(recipes, 'acquire') as acquire:
            path = Path(tmp) / 'changed'
            path.write_bytes(data + b'\n')
            with self.assertRaisesRegex(ValueError, 'recipe list'):
                recipes.prepare(path, Path(tmp) / 'project')
            with self.assertRaisesRegex(ValueError, 'fresh'):
                recipes.prepare(manifest, path)
            acquire.assert_not_called()

    def test_exact_tree_and_regular_modes(self):
        row = b'100644 blob abcd\tLICENSE\0'
        with self.assertRaisesRegex(ValueError, 'project tree'):
            recipes.selection(row, {'LICENSE': 'synthetic'})
        for data in [row, row * 2, row.replace(b'100644', b'120000'), row.replace(b'LICENSE', b'other')]:
            with patch.object(recipes, 'TREE', recipes.sha256(data).hexdigest()):
                if data == row:
                    self.assertEqual(recipes.selection(data, {'LICENSE': 'synthetic'}), {'LICENSE': b'abcd'})
                else:
                    with self.assertRaises(ValueError):
                        recipes.selection(data, {'LICENSE': 'synthetic'})

    def test_unexpected_content_before_or_after_selection(self):
        initial = f'commit {recipes.REVISION}\ntree abc\n'.encode()
        final = initial + b'blob xyz\n'
        recipes.verify_inventory(initial, set())
        recipes.verify_inventory(final, {b'xyz'})
        for content, expected in ((final, set()), (initial, {b'xyz'}), (final + b'commit another\n', {b'xyz'}),
                                  (final + b'tag another\n', {b'xyz'}), (final + b'blob extra\n', {b'xyz'})):
            with self.assertRaisesRegex(ValueError, 'history or blobs'):
                recipes.verify_inventory(content, expected)

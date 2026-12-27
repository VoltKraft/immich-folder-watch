"""Inert Git and ZIP fixtures. No repository or network access needed."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import wix_git_texts as source


class OriginalTexts(unittest.TestCase):
    def test_excludes_fixtures_and_unselected_native_and_compiled_files(self):
        for name in ('src/burn/stub/stub.ico', 'src/dtf/WixToolset.Dtf.WindowsInstaller/Errors.resources',
                     'src/api/burn/test/precomp.cpp', 'src/wix/WixToolset.Core.Test/Tests.cs',
                     'src/wix/WixToolset.Sdk/tools/build.dll', 'src/wix/wixnative/wixnative.exe'):
            for profile in source.PATHS:
                with self.subTest(name=name, profile=profile):
                    self.assertFalse(source.wanted(name, profile))

    def test_separate_profiles(self):
        for name in ('OSMFEULA.txt', 'LICENSE.TXT', 'src/wix/wix/app.config'):
            self.assertTrue(all(source.wanted(name, p) for p in source.PATHS))
        for name in ('src/dtf/WixToolset.Dtf.WindowsInstaller/Errors.txt', 'src/burn/stub/stub.rc',
                     'src/wix/WixToolset.Sdk/tools/wix.targets'):
            self.assertFalse(source.wanted(name, 'cli'))
            self.assertTrue(source.wanted(name, 'texts'))

    def test_managed_omits_native_code_and_message_files(self):
        for name in ('src/wix/wixnative/main.cpp', 'src/burn/stub/stub.rc',
                     'src/dtf/WixToolset.Dtf.WindowsInstaller/Errors.txt'):
            self.assertFalse(source.wanted(name, 'managed'))
            self.assertTrue(source.wanted(name, 'texts'))
        self.assertTrue(source.wanted('src/wix/wixnative/main.cpp', 'cli'))
        for name in ('src/dtf/WixToolset.Dtf.WindowsInstaller/InstallerUtils.cs',
                     'src/wix/WixToolset.Sdk/tools/wix.targets'):
            self.assertTrue(source.wanted(name, 'managed'))

    def test_pin_both_tree_and_requested_paths_before_fetching_contents(self):
        name = 'src/wix/wix/entry.cs'
        tree = b'100644 blob abc\t' + name.encode() + b'\0'
        with patch.object(source, 'TREE', source.sha(tree)):
            with self.assertRaisesRegex(ValueError, 'path selection'):
                source.selection(tree, 'cli')
            with patch.dict(source.PATHS, cli=source.sha((name + '\n').encode())):
                self.assertEqual(source.selection(tree, 'cli'), {name: b'abc'})
                with self.assertRaisesRegex(ValueError, 'Git tree'):
                    source.selection(tree + tree, 'cli')

    def test_no_other_history_or_unrequested_content(self):
        header = b'commit ' + source.REVISION.encode() + b'\ntree root\n'
        source.check_objects(header, set())
        source.check_objects(header + b'blob abc\n', {b'abc'})
        for unexpected in (b'commit parent\n', b'blob exe\n', b'tag old\n'):
            with self.assertRaises(ValueError):
                source.check_objects(header + unexpected, set())
        with self.assertRaises(ValueError):
            source.check_objects(header, {b'abc'})

    def test_batch_handles_embedded_newlines_and_rejects_wrong_order_or_truncation(self):
        data = b'a blob 4\na\r\nb\nb blob 1\nc\n'
        ids = [b'a', b'b']
        self.assertEqual(source.read_blobs(data, ids), {b'a': b'a\r\nb', b'b': b'c'})
        for altered in (data[:-2], data + b'\n', data.replace(b'a blob', b'b blob')):
            with self.assertRaises(ValueError):
                source.read_blobs(altered, ids)

    def test_unexpected_zip_never_appears_and_existing_output_is_preserved(self):
        with TemporaryDirectory() as tmp, patch.object(source, 'acquire', return_value={'a': b'x'}) as fetch:
            output = Path(tmp) / 'originals.zip'
            with self.assertRaisesRegex(ValueError, 'originals ZIP'):
                source.prepare('cli', output)
            self.assertEqual(list(Path(tmp).iterdir()), [])
            output.write_bytes(b'keep')
            with self.assertRaisesRegex(ValueError, 'new private'):
                source.prepare('cli', output)
            fetch.assert_called_once()
            self.assertEqual(output.read_bytes(), b'keep')


if __name__ == '__main__':
    unittest.main()

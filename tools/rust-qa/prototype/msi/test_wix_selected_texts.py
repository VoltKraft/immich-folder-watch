"""Inert tests of the two WiX source profiles and output boundaries."""
import io
import tarfile
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import wix_selected_texts as selected


class Selections(unittest.TestCase):
    def test_reject_binary_adaptation_and_notice_as_upstream(self):
        for name in ('src/burn.exe', 'adapted/src/entry.cs', 'notices/SimpleJson.txt', 'src/../a.cs'):
            with self.assertRaisesRegex(ValueError, 'upstream texts|WiX text input'):
                selected.validate({name: b'text'}, 'cli')

    def test_cli_cannot_include_messages_and_sdk_cannot_drop_them(self):
        errors = selected.source.ERRORS + '.txt'
        with self.assertRaisesRegex(ValueError, 'error table'):
            selected.validate({errors: b'example'}, 'cli')
        with self.assertRaisesRegex(ValueError, 'error table'):
            selected.validate({'src/main.cs': b'example'}, 'texts')

    def test_wrong_archive_rejected_before_reading_any_members(self):
        with TemporaryDirectory() as root, patch.object(selected, 'ZipFile') as reader:
            data = Path(root) / 'input'
            data.write_bytes(b'unverified')
            output = Path(root) / 'output'
            for run in (selected.prepare, selected.recover):
                with self.assertRaisesRegex(ValueError, 'SHA-256'):
                    run('cli', data, data, output)
                self.assertFalse(output.exists())
            reader.assert_not_called()

    def test_selection_uses_original_bytes_only(self):
        with TemporaryDirectory() as root:
            directory = Path(root)
            index = directory / 'index'
            expected = directory / 'expected'
            output = directory / 'output'
            selected.write(index, {'src/test.cs': b'index', 'adapted/src/test.cs': b'new'})
            selected.write(expected, {'src/test.cs': b'original'})
            profile = (1, selected.sha(expected.read_bytes()), selected.sha(index.read_bytes()))
            buf = io.BytesIO()
            with tarfile.open(mode='w:gz', fileobj=buf) as archive:
                for name in ('src/test.cs', 'src/other.exe'):
                    entry = tarfile.TarInfo('wix-' + selected.sdk.WIX_REVISION + '/' + name)
                    entry.size = 8
                    archive.addfile(entry, io.BytesIO(b'original'))
            source = directory / 'source'
            source.write_bytes(buf.getvalue())
            with (patch.dict(selected.PROFILES, cli=profile),
                  patch.object(selected.sdk, 'WIX_SOURCE', selected.sha(source.read_bytes()))):
                selected.prepare('cli', source, index, output)
                self.assertEqual(output.read_bytes(), expected.read_bytes())
                output.write_bytes(b'keep')
                with self.assertRaises(FileExistsError):
                    selected.prepare('cli', source, index, output)
                self.assertEqual(output.read_bytes(), b'keep')
                with patch.dict(selected.PROFILES, cli=(1, 'bad', profile[2])):
                    with self.assertRaisesRegex(ValueError, 'Different original texts'):
                        selected.prepare('cli', source, index, directory / 'bad')
                self.assertFalse((directory / 'bad').exists())


if __name__ == '__main__':
    unittest.main()

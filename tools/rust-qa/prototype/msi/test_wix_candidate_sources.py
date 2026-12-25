"""Inert text and archive controls for the candidate WiX sources."""
from io import BytesIO
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import wix_candidate_sources as candidate
from wix_candidate_sources import manifest, paths, pins, sdk, sha


def archive(files):
    stream = BytesIO()
    with tarfile.open(fileobj=stream, mode='w:gz') as tree:
        for name, data in files.items():
            item = tarfile.TarInfo('wix-' + sdk.WIX_REVISION + '/' + name)
            item.size = len(data)
            tree.addfile(item, BytesIO(data))
    return stream.getvalue()


class Sources(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.source = self.home / 'wix.tar.gz'
        self.standard = self.home / 'standard.nupkg'
        self.output = self.home / 'private'

    def inputs(self):
        props = b'<v>$$WixToolsetMajorVersion$$ $$WixToolsetMinorVersion$$ $$WixToolsetPatchVersion$$ ' \
                b'$$WixToolsetMajorMinorVersion$$ $$WixToolsetVersion$$</v>'
        errors = ''.join(f'{k}=Message {k}\n' for k in range(1000, 1396)).encode()
        files = {'LICENSE.TXT': candidate.LICENSE.read_bytes(), 'OSMFEULA.txt': b'terms',
                 paths.GENERATOR: b'generator', paths.CONFIG: b'configuration', paths.PROPS: props,
                 paths.ERRORS + '.txt': errors}
        files.update({f'src/wix/wix/{n}.cs': b'test' for n in range(1028 - len(files))})
        binary = {paths.ICON: b'icon', paths.ERRORS + '.resources': paths.error_table(errors)[1].replace(b'\n', b'\r\n')}
        inputs = files | binary
        del inputs[paths.ERRORS + '.txt']
        content = sdk.binding.canonical({k: sha(v) for k, v in inputs.items()})
        self.enterContext(patch.object(pins, 'CONTENTS', content))
        return files, binary

    def test_editable_tree_only_and_checked_manifest(self):
        files, binary = self.inputs()
        self.source.write_bytes(archive(files | binary | {'src/wix/wix/tool.exe': b'ignored'}))
        with ZipFile(self.standard, 'w') as package:
            package.writestr('LICENSE.TXT', b'grant\r\n')
        edits = {'adapted/' + paths.GENERATOR: b'changed',
                 'adapted/' + paths.CONFIG: b'credited', 'notices/SimpleJson.txt': b'notice'}
        expected = files | edits | {'adapted/' + paths.PROPS: b'<v>6 0 2 6.0 6.0.2</v>', 'README.md': candidate.README}
        with (patch.object(sdk, 'WIX_SOURCE', sha(self.source.read_bytes())),
              patch.multiple(candidate, STANDARD=sha(self.standard.read_bytes()), MANIFEST=sha(manifest(expected))),
              patch.object(candidate.upstream, 'MIT', sha(b'grant\n')),
              patch.object(candidate.selected, 'adaptations', return_value=edits.copy()) as adapt,
              patch.object(candidate.selected.cli, 'CONFIG', sha(b'credited')),
              patch.object(pins, 'NOTICE', sha(b'notice'))):
            report = candidate.prepare(self.source, self.standard, self.output)
            self.assertEqual(adapt.call_args.args[-1], b'grant\n')
            self.assertEqual(candidate.verify(self.output), expected)
            self.assertEqual(len(expected), 1033)
            self.assertEqual((report['originalTexts'], report['checkedInputs'], report['adaptations']), (1028, 1029, 3))
            self.assertTrue(report['configNoticeRestoredInSelectionOnly'])
            self.assertFalse(report['distributionApproved'] or report['sdkBuilt'])
            self.assertNotIn('msiSha256', report)
            self.assertIn(b'XML license comment', expected['README.md'])
            self.assertEqual(report['manifestSha256'], sha((self.output / 'SHA256SUMS').read_bytes()))

            self.assertTrue(report['iconChecked'])
            selection = self.home / 'texts-originals.zip'
            license_file = self.home / 'LICENSE.TXT'
            paths.write(selection, files)
            license_file.write_bytes(b'grant\n')
            target = self.home / 'from-git'
            with patch.multiple(pins, TEXTS=sha(selection.read_bytes()), RESOURCE=sha(binary[paths.ERRORS + '.resources'])):
                git = candidate.prepare(selection, license_file, target, original_texts=True)
                self.assertEqual(candidate.verify(target), expected)
                self.assertEqual(git['manifestSha256'], report['manifestSha256'])
                self.assertEqual(git['checkedInputs'], 1028)
                self.assertIsNone(git['contentsSha256'])
                self.assertFalse(git['iconChecked'])
                bad = self.home / 'invalid'
                license_file.write_bytes(b'other')
                with self.assertRaisesRegex(ValueError, 'Different LICENSE'):
                    candidate.prepare(selection, license_file, bad, original_texts=True)
                selection.write_bytes(b'incomplete')
                with self.assertRaisesRegex(ValueError, 'Different texts-originals'):
                    candidate.prepare(selection, license_file, bad, original_texts=True)
                self.assertFalse(bad.exists())

    def test_require_the_historical_dtf_messages_from_git(self):
        files, _ = self.inputs()
        paths.write(self.source, files)
        with self.assertRaisesRegex(ValueError, 'DTF messages'):
            candidate.selected_originals(self.source.read_bytes())

    def test_each_checked_binary_is_required_but_excluded_from_texts(self):
        files, binary = self.inputs()
        for key in binary:
            with self.subTest(key=key), self.assertRaises(ValueError):
                candidate.originals(archive(files | binary | {key: b'different'}))
        with self.assertRaisesRegex(ValueError, 'WiX license'):
            candidate.originals(archive(files | binary | {'LICENSE.TXT': b'other'}))

    def test_unverified_inputs_leave_no_output(self):
        self.source.write_bytes(b'wrong')
        self.standard.write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError, 'Different wix'):
            candidate.prepare(self.source, self.standard, self.output)
        with patch.object(candidate, 'originals', return_value={}), patch.object(sdk, 'WIX_SOURCE', sha(b'wrong')):
            with self.assertRaisesRegex(ValueError, 'Different standard'):
                candidate.prepare(self.source, self.standard, self.output)
        self.assertFalse(self.output.exists())

    def test_preserve_existing_directory(self):
        self.output.mkdir()
        with self.assertRaisesRegex(ValueError, 'new private directory'):
            candidate.prepare(self.source, self.standard, self.output)
        self.assertEqual(list(self.output.iterdir()), [])


class Readback(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.output = self.root / 'tree'
        self.folder = self.output / 'src'
        self.folder.mkdir(parents=True)
        self.file = self.folder / 'source.cs'
        self.file.write_bytes(b'original')
        self.sums = self.output / 'SHA256SUMS'
        self.sums.write_bytes(manifest({'src/source.cs': b'original'}))
        self.enterContext(patch.object(candidate, 'MANIFEST', sha(self.sums.read_bytes())))

    def test_missing_modified_or_rehashed(self):
        self.file.unlink()
        with self.assertRaisesRegex(ValueError, 'Missing'):
            candidate.verify(self.output)
        self.file.write_bytes(b'replacement')
        with self.assertRaisesRegex(ValueError, 'changed'):
            candidate.verify(self.output)
        self.sums.write_bytes(manifest({'src/source.cs': b'replacement'}))
        with self.assertRaisesRegex(ValueError, 'manifest'):
            candidate.verify(self.output)

    def test_extra_file_or_empty_directory(self):
        extra = self.folder / 'extra'
        extra.write_bytes(b'extra')
        with self.assertRaisesRegex(ValueError, 'Unexpected WiX file'):
            candidate.verify(self.output)
        extra.unlink()
        extra.mkdir()
        with self.assertRaisesRegex(ValueError, 'Unexpected WiX directory'):
            candidate.verify(self.output)

    def test_identical_external_file_or_directory(self):
        for path in (self.file, self.sums, self.folder, self.output):
            with self.subTest(path=path):
                outside = self.root / 'outside'
                path.rename(outside)
                path.symlink_to(outside, target_is_directory=outside.is_dir())
                with self.assertRaises(ValueError):
                    candidate.verify(self.output)
                path.unlink()
                outside.rename(path)

    def test_linked_copy(self):
        (self.root / 'linked').hardlink_to(self.file)
        with self.assertRaisesRegex(ValueError, 'regular file'):
            candidate.verify(self.output)


if __name__ == '__main__':
    unittest.main()

"""Portable checks of the historical library stage. No archives or compilers needed."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import wix3_sources as trial


class ManagedSources(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.project = 'src/DTF/Libraries/Resources/Resources.csproj'
        self.files = dict.fromkeys((*trial.EXTRA, trial.COMMON), b'text')
        self.files.update({
            self.project: b'<Project><Compile Include="Example.cs" /></Project>',
            'src/DTF/Libraries/Resources/example.cs': b'code',
            'src/DTF/Libraries/Resources/extra.cs': b'unreferenced',
            'src/DTF/Libraries/WindowsInstaller/Errors.resources': b'table',
            'src/DTF/Libraries/WindowsInstaller/Errors.txt': b'corpus',
        })

    def select(self):
        with patch.object(trial, 'PROJECTS', {self.project: 1}):
            return trial.selection(self.files)

    def test_case_normalization_keeps_only_compile_items_and_required_inputs(self):
        selected = self.select()
        self.assertEqual(set(selected), {*trial.EXTRA, trial.COMMON, self.project,
                                        'src/DTF/Libraries/Resources/example.cs'})
        self.assertIn('LICENSE.TXT', selected)
        self.assertFalse(any('Errors.' in name for name in selected))

    def test_conflicting_source_casing(self):
        self.files['src/DTF/Libraries/Resources/Example.cs'] = b'other'
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            self.select()

    def test_changed_project_and_binary_input(self):
        self.files[self.project] = b'<Project/>'
        with self.assertRaisesRegex(ValueError, 'count'):
            self.select()
        self.files[self.project] = b'<Project><Compile Include="example.dll" /></Project>'
        self.files['src/DTF/Libraries/Resources/example.dll'] = b'other'
        with self.assertRaisesRegex(ValueError, 'Unexpected file'):
            self.select()

    def test_unverified_archive_stops_before_output(self):
        (self.root / (trial.TAG + '.tar.gz')).write_bytes(b'not the input')
        with self.assertRaisesRegex(ValueError, 'archive'):
            trial.prepare(self.root, self.root / 'stage')
        self.assertFalse((self.root / 'stage').exists())

    def test_changed_manifest_or_recomputed_edited_source(self):
        name = 'LICENSE.TXT'
        (self.root / name).write_bytes(b'license')
        sums = trial.manifest({name: b'license'})
        target = self.root / 'SHA256SUMS'
        target.write_bytes(sums)
        trial.check_directory(self.root, trial.sha(sums))
        target.write_bytes(b'')
        with self.assertRaisesRegex(ValueError, 'checksums'):
            trial.check_directory(self.root, trial.sha(sums))
        (self.root / name).write_bytes(b'changed')
        target.write_bytes(trial.manifest({name: b'changed'}))
        with self.assertRaisesRegex(ValueError, 'checksums'):
            trial.check_directory(self.root, trial.sha(sums))

    def test_new_source_cannot_reuse_destination(self):
        with patch.object(trial, 'source_files', return_value={'LICENSE.TXT': b'text'}):
            with self.assertRaises(FileExistsError):
                trial.prepare(self.root, self.root)


if __name__ == '__main__':
    unittest.main()

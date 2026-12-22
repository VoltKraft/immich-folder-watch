"""Portable controls for the edited SDK notice package and the reversible binder probe."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import wix_candidate as candidate
import wix_candidate_trial as trial


class Modes(unittest.TestCase):
    def test_require_the_separate_edited_compilation(self):
        for edited in (False, True):
            for platform in ('linux', 'windows', 'preview'):
                for package in (False, True):
                    for edit in (False, True):
                        args = SimpleNamespace(edited=edited, notice_package=package, edit_generator=edit,
                                               windows_notices=None if edited else Path("notices"),
                                               managed_linux=platform == 'linux', build=platform == 'windows')
                        with self.subTest(**vars(args)):
                            if (edit and (not edited or platform != 'linux')
                                    or package and (not edited or platform == 'preview')):
                                with self.assertRaises(ValueError):
                                    candidate.check_modes(args)
                            else:
                                candidate.check_modes(args)


class NoticeRoundTrip(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory()))
        self.layout = self.home / 'layout'
        self.text = b'T' * 1141
        self.original = {'NOTICES.txt': trial.sdk.sha(b'original')}
        trial.sdk.put(self.layout / 'NOTICES.txt', b'original')
        trial.sdk.put(self.home / 'sdk/10.0.401/NuGet.Packaging.dll', b'inert')
        pin = trial.sdk.sha(self.text)
        self.expected = self.original | {trial.MIT: pin}
        self.enterContext(patch.object(trial.selector, 'WINDOWS_MIT', pin))
        self.enterContext(patch.dict(trial.WITH_NOTICE, {False: trial.notices.canonical(self.expected)}))
        self.enterContext(patch.object(trial, 'PACKER', trial.sdk.sha(b'inert')))

    def test_reject_incomplete_notice_or_different_host(self):
        for text in (b'', self.text[:-1], b'X' * len(self.text)):
            with self.assertRaisesRegex(ValueError, 'Microsoft MIT'):
                trial.notice_map(self.original, text, False)
        for files in (self.expected, {}, self.original | {'other': 'unexpected'}):
            with self.assertRaisesRegex(ValueError, 'projected'):
                trial.notice_map(files, self.text, False)
        with self.assertRaisesRegex(ValueError, 'projected'):
            trial.notice_map(self.original, self.text, True)

    def test_check_files_before_packing(self):
        with patch.object(trial.sdk, 'package') as pack:
            with patch.object(trial, 'PACKER', 'incorrect'), self.assertRaisesRegex(ValueError, 'packer'):
                trial.notice_package(self.layout, self.original, self.text, self.home)
            (self.layout / 'NOTICES.txt').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'credited file'):
                trial.notice_package(self.layout, self.original, self.text, self.home)
            pack.assert_not_called()

    def pack(self, corrupt=None):
        def fake(target, dotnet):
            self.assertNotEqual(target, self.layout)
            path = target.parent / f'{trial.sdk.ID}.{trial.sdk.VERSION}.nupkg'
            with ZipFile(path, 'x') as out:
                for name in self.expected:
                    out.writestr(name, b'broken' if name == corrupt else (target / name).read_bytes())
            return dict(files=self.expected, nugetSha256=trial.PACKER, sha256='pin',
                        repeatedSha256='other' if corrupt == 'repeat' else 'pin')
        with patch.object(trial.sdk, 'package', side_effect=fake):
            return trial.notice_package(self.layout, self.original, self.text, self.home)

    def test_require_both_input_and_package_readback(self):
        for member in (trial.MIT, 'NOTICES.txt', 'repeat'):
            with self.subTest(member), self.assertRaises(ValueError):
                self.pack(member)

    def test_preserve_private_source_and_no_export(self):
        result = self.pack()
        self.assertEqual(result['entries'], 2)
        self.assertFalse(result['native'] or result['syntheticBindings'] or result['exported'])
        self.assertEqual(list(self.layout.iterdir()), [self.layout / 'NOTICES.txt'])
        self.assertEqual((self.layout / 'NOTICES.txt').read_bytes(), b'original')


class GeneratorChange(unittest.TestCase):
    def test_exact_input_and_unique_assignment(self):
        original = b'// credit\r\nrow[9] = null;\r\n'
        with patch.object(trial.sdk.text, 'MODIFIED', trial.sdk.sha(original)):
            self.assertEqual(trial.modified_generator(original),
                             b'// credit\r\nrow[9] = "IFW private binder trial";\r\n')
            with self.assertRaisesRegex(ValueError, 'private generator'):
                trial.modified_generator(original + b' ')
        for raw in (original * 2, b'no assignment'):
            with patch.object(trial.sdk.text, 'MODIFIED', trial.sdk.sha(raw)), self.assertRaises(ValueError):
                trial.modified_generator(raw)

    def setUp(self):
        managed = dict(assemblies={key: dict(sha256='first', files=12) for key in (*trial.ASSEMBLIES, 'other')},
                       bindings={'a': 1}, references={'b': 2})
        self.reference = dict(managed=managed, layout=dict.fromkeys((*trial.COPIES, 'other'), 'first'))
        self.managed = deepcopy(managed)
        for name in trial.ASSEMBLIES:
            self.managed['assemblies'][name]['sha256'] = 'edited-' + name
        self.layout = self.reference['layout'] | {k: 'edited-' + v for k, v in trial.COPIES.items()}

    def test_only_two_assemblies_and_four_matching_copies(self):
        result = trial.compare_edit(self.reference, self.managed, self.layout, set(trial.COPIES))
        self.assertEqual((len(result['assemblies']), len(result['copies'])), (2, 4))
        for name in self.layout:
            with self.subTest(name), patch.dict(self.layout, {name: 'different'}), self.assertRaises(ValueError):
                trial.compare_edit(self.reference, self.managed, self.layout, set(trial.COPIES))
        for marked in (set(), set(self.layout)):
            with self.assertRaisesRegex(ValueError, 'marker'):
                trial.compare_edit(self.reference, self.managed, self.layout, marked)

    def test_preserve_assembly_metadata_and_references(self):
        for key in ('bindings', 'references'):
            with patch.dict(self.managed, {key: {}}), self.assertRaisesRegex(ValueError, 'managed'):
                trial.compare_edit(self.reference, self.managed, self.layout, set(trial.COPIES))
        for name in self.managed['assemblies']:
            with patch.dict(self.managed['assemblies'][name], files=13), self.assertRaisesRegex(ValueError, 'managed'):
                trial.compare_edit(self.reference, self.managed, self.layout, set(trial.COPIES))
        with self.assertRaisesRegex(ValueError, 'Unchanged'):
            trial.compare_edit(self.reference, self.reference['managed'], self.layout, set(trial.COPIES))

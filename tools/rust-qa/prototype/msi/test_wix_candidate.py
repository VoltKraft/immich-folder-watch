"""Historical WiX replay controls without running compilers or fetching inputs."""
from hashlib import sha256
from pathlib import Path
import tempfile
import shutil
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import wix_candidate as candidate


class CandidateReplay(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_require_the_independently_reviewed_project(self):
        project = candidate.HERE.parents[3]
        # A new Rust workflow must never authorize the historical WiX build.
        with self.assertRaisesRegex(ValueError, 'workflow'):
            candidate.verify_recipe(project)
        # Preserve the reviewed workflow as inert text for shallow and offline checkouts.
        workflow = self.home / '.github/workflows/rust-candidate-windows.yaml'
        workflow.parent.mkdir(parents=True)
        shutil.copyfile(candidate.HERE / 'fixtures/wix-windows-workflow.txt', workflow)
        manifest = candidate.BASE / 'wix-edited-recipes.sha256'
        files = set(candidate.recipes.paths((project / manifest).read_bytes()))
        files.update(str(candidate.BASE / name) for name in (
            'wix-edited-recipes.sha256', 'wix_sdk_selected.py', 'wix_sdk_offline.py', 'wix_sdk_notices.py',
            'wix_reference_terms.py', 'wix_sdk_linux.patch', 'wix_candidate.py', 'wix_candidate_sources.py',
            'wix_candidate_trial.py', 'wix_candidate_terms.py', 'wix_project_texts.py'))
        for name in files:
            target = self.home / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(project / name, target)
        candidate.verify_recipe(self.home)
        with self.assertRaisesRegex(ValueError, 'trusted project'):
            candidate.restore(self.home, 'HEAD', self.home / 'work', False)
        workflow.write_bytes(workflow.read_bytes() + b'\n')
        with self.assertRaisesRegex(ValueError, 'workflow'):
            candidate.verify_recipe(self.home)
        with patch.object(candidate, 'SELECTOR', '0' * 64), self.assertRaisesRegex(ValueError, 'helpers'):
            candidate.verify_recipe(candidate.HERE.parents[3])

    def test_linked_pack_is_rejected_before_indexing(self):
        early = self.home / 'early'
        early.mkdir()
        (self.home / 'other').write_bytes(b'inert')
        (early / 'project.pack').symlink_to(self.home / 'other')
        with self.assertRaisesRegex(ValueError, 'regular project pack'):
            candidate.restore(early, 'a' * 40, self.home / 'work', False)

    def test_no_full_tar_or_extra_inputs(self):
        support = self.home / 'support'
        support.mkdir()
        sdk = SimpleNamespace(framework=SimpleNamespace(PACKAGES={'sample': ''}), SDK_TEXTS={'sdk': 1})
        source = SimpleNamespace(sdk=sdk)
        for name in ('sample.nupkg', 'sdk.range', 'stub.ico', 'wix.tar.gz'):
            (support / name).write_bytes(b'inert')
        with self.assertRaisesRegex(ValueError, 'six packages'):
            candidate.prepare_inputs(self.home / 'output', support, {}, source, None)
        self.assertFalse((self.home / 'output').exists())

    def test_three_adaptations_and_separate_config_prolog(self):
        source = SimpleNamespace(GENERATOR='a', PROPS='b', CONFIG='c',
                                 sdk=SimpleNamespace(text=SimpleNamespace(GENERATOR='generator')),
                                 sha=lambda raw: sha256(raw).hexdigest(),
                                 with_notice=lambda original, body: original + body)
        (self.home / 'generator').write_bytes(b'changed generator')
        (self.home / 'layout/tools').mkdir(parents=True)
        (self.home / 'layout/tools/wix.props').write_bytes(b'properties')
        (self.home / 'preview.config').write_bytes(b'redirects\n')
        files = {'c': b'credit', 'adapted/a': b'changed generator', 'adapted/b': b'properties',
                 'adapted/c': b'creditredirects\r\n'}
        result = candidate.compare_changes(self.home, files, source)
        self.assertNotEqual(result['compiledConfig'], result['creditedConfig'])
        self.assertTrue(result['creditInSelectionOnly'])
        for key in files:
            with self.subTest(key), patch.dict(files, {key: b'different'}), self.assertRaisesRegex(ValueError, 'adapted'):
                candidate.compare_changes(self.home, files, source)

    def test_local_windows_only(self):
        with patch.object(candidate.sys, 'platform', 'linux'), self.assertRaisesRegex(ValueError, 'local|Local'):
            candidate.run(SimpleNamespace(build=self.home))


class PrivateSdkHandoff(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.output = home / 'private.nupkg'
        self.native = home / 'native'
        self.native.mkdir()
        self.archive = self.native / 'private.nupkg'
        self.archive.write_bytes(b'inert package')
        self.pin = candidate.digest(self.archive)
        self.args = SimpleNamespace(edited=False, notice_package=False, edit_generator=False,
                                    managed_linux=None, build=home, windows_notices=home, save_private=self.output)
        self.receipt = dict(sourceSha256='subset', binding=dict(compilerFiles=34),
                            package=dict(files=dict.fromkeys(range(179)), sha256=self.pin))
        self.report = dict(sdkBuilt=True, historicalPreviewMatched=True, sdkSha256=self.pin,
                           inputs={'wix.tar.gz': 'subset'}, nativeReceipt=self.receipt)

    def save(self):
        candidate.save_private(self.native, self.output, self.report, self.pin)

    def test_check_notice_mode_before_any_compilation(self):
        with patch.dict(vars(self.args), windows_notices=None), self.assertRaisesRegex(ValueError, 'retained'):
            candidate.check_modes(self.args)
        with patch.dict(vars(self.args), edited=True, save_private=None), self.assertRaisesRegex(ValueError, 'selected'):
            candidate.check_modes(self.args)
        with patch.dict(vars(self.args), build=None, save_private=None, windows_notices=None):
            candidate.check_modes(self.args)

    def test_only_unedited_native_build_can_save(self):
        candidate.check_modes(self.args)
        for changes in (dict(build=None), dict(build=None, managed_linux=self.native), dict(edited=True)):
            with self.subTest(changes), patch.dict(vars(self.args), changes):
                with self.assertRaisesRegex(ValueError, 'unedited native'):
                    candidate.check_modes(self.args)
        self.assertFalse(self.output.exists())

    def test_keep_only_checked_archive_and_never_overwrite(self):
        self.save()
        self.assertEqual(self.output.read_bytes(), self.archive.read_bytes())
        self.output.write_bytes(b'other')
        with self.assertRaisesRegex(ValueError, 'new private SDK'):
            candidate.check_modes(self.args)
        with self.assertRaises(FileExistsError):
            self.save()
        self.assertEqual(self.output.read_bytes(), b'other')

    def test_no_archive_for_an_incomplete_or_different_comparison(self):
        for row, changes in ((self.report, dict(historicalPreviewMatched=False)),
                             (self.report, dict(editedDiagnostic={})),
                             (self.receipt, dict(sourceSha256='full')),
                             (self.receipt['package'], dict(files=dict.fromkeys(range(193)))),
                             (self.receipt['binding'], dict(compilerFiles=33)),
                             (self.receipt['package'], dict(sha256='other'))):
            with self.subTest(changes), patch.dict(row, changes), self.assertRaisesRegex(ValueError, 'receipt'):
                self.save()
            self.assertFalse(self.output.exists())
        self.archive.write_bytes(b'other')
        with self.assertRaisesRegex(ValueError, 'Different private SDK archive'):
            self.save()
        self.assertFalse(self.output.exists())


class EditedDiagnostic(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_require_the_actual_observer_and_workflow(self):
        root = candidate.HERE.parents[3]
        with patch.object(candidate.offline, '__file__', __file__), self.assertRaisesRegex(ValueError, 'loaded'):
            candidate.verify_recipe(root)
        with patch.object(candidate.recipes, '__file__', __file__), self.assertRaisesRegex(ValueError, 'loaded'):
            candidate.verify_recipe(root)
        with patch.object(candidate, 'WORKFLOW', '0' * 64), self.assertRaisesRegex(ValueError, 'workflow'):
            candidate.verify_recipe(root)

    def test_edited_archive_is_authenticated_before_use(self):
        import wix_sdk_selected as selector
        path = self.home / 'texts-edited.zip'
        path.write_bytes(b'wrong')
        with self.assertRaisesRegex(ValueError, 'Different texts-edited'):
            candidate.edited_inputs(self.home / 'inputs', None, path, None, selector, None, None)
        self.assertFalse((self.home / 'inputs').exists())

    def stage(self, count=40, corrupt=False, notices=4):
        import json
        import wix_candidate_sources as editable
        from unittest.mock import Mock
        from zipfile import ZipFile

        files = {f'src/{i}': b'original' for i in range(7)}
        changes = {k: {'editedSha256': editable.sha(v)} for k, v in files.items()}
        changes['src/0']['generated'] = list(range(count))
        if corrupt:
            files['src/1'] = b'changed'
        files['selection.json'] = json.dumps(dict(changes=changes, bindings={})).encode()
        files['notices/SimpleJson.txt'] = b'credits'
        files['SHA256SUMS'] = editable.manifest(files)
        path = self.home / 'texts-edited.zip'
        with ZipFile(path, 'w') as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        selector = Mock()
        selector.checked.return_value = path.read_bytes()
        terms = Mock(SOURCE_TERMS={'LICENSE.TXT': 'A'}, EDITED_TERMS={'windows-sys-MIT.txt': 'B'})
        terms.source_terms.return_value = notices
        destination = self.home / 'inputs'
        with (patch.object(candidate, 'EDITED_MANIFEST', editable.sha(files['SHA256SUMS'])),
              patch.object(candidate, 'copy_support', side_effect=lambda *args: destination.mkdir())):
            _, _, report = candidate.edited_inputs(destination, None, path, editable, selector, terms, editable)
        selector.selection.assert_called_once_with(editable, destination, edited=True)
        terms.source_terms.assert_called_once_with('edited', self.home)
        self.assertEqual((destination / 'SimpleJson.txt').read_bytes(), b'credits')
        self.assertEqual(report['sourceNotices'], terms.SOURCE_TERMS | terms.EDITED_TERMS)

    def test_require_all_changes_and_notices(self):
        for kwargs in ({'count': 39}, {'corrupt': True}):
            with self.subTest(kwargs), self.assertRaisesRegex(ValueError, 'changes'):
                self.stage(**kwargs)
        with self.assertRaisesRegex(ValueError, 'source notices'):
            self.stage(notices=3)

    def test_edited_selection_only(self):
        self.stage()

    def test_all_and_only_three_credited_configurations(self):
        import wix_sdk_notices as notices
        layout = self.home / 'layout'
        (self.home / 'wix.exe.config').write_bytes(b'original')
        layout.mkdir()
        (layout / 'other').write_bytes(b'unchanged')
        for path in notices.CONFIGS:
            (layout / path).parent.mkdir(parents=True)
            (layout / path).write_bytes(b'credited')
        expected = {k: candidate.digest(layout / k) for k in notices.CONFIGS}
        historical = dict.fromkeys(notices.CONFIGS, 'old') | {'other': candidate.digest(layout / 'other')}
        with (patch.object(notices, 'restore') as restore, patch.object(notices.cli, 'CONFIG', next(iter(expected.values()))),
              patch.object(candidate, 'CREDITED_LAYOUT', notices.canonical(historical | expected))):
            self.assertEqual(candidate.credited_layout(self.home, historical, notices), expected)
            restore.assert_called_once_with(layout, b'original')
            for path in (*notices.CONFIGS, 'other', 'extra'):
                with self.subTest(path), self.assertRaisesRegex(ValueError, 'credited layout'):
                    (layout / path).write_bytes(b'changed')
                    try:
                        candidate.credited_layout(self.home, historical, notices)
                    finally:
                        (layout / path).write_bytes(b'unchanged' if path == 'other' else b'credited')

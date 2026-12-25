"""Test the private WiX subset with inert data only."""
import json
from pathlib import Path
import tarfile
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import wix_sdk_offline as offline
import wix_sdk_selected as trial


class SelectedSdk(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        self.files = {f'{n}.txt': str(n).encode() for n in range(1027)}
        self.source = SimpleNamespace(ERRORS='strings', ICON='test.ico', check_texts=lambda files: None,
                                      error_table=lambda data: (396, b'x\ny'))
        z = self.root / 'texts-originals.zip'
        with ZipFile(z, 'w') as f:
            for name, raw in self.files.items():
                f.writestr(name, raw)
            f.writestr('strings.txt', b'messages')
        self.files.update({'strings.resources': b'x\r\ny', 'test.ico': b'icon'})
        (self.root / 'SimpleJson.txt').write_bytes(b'terms')
        (self.root / 'stub.ico').write_bytes(b'icon')
        hashes = {k: trial.digest(v) for k, v in self.files.items()}
        content = json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()
        self.enterContext(patch.multiple(trial, CONTENTS=trial.digest(content), TEXTS=trial.digest(z.read_bytes()),
                                         ICON=trial.digest(b'icon'), NOTICE=trial.digest(b'terms'),
                                         RESOURCE=trial.digest(b'x\r\ny')))

    def test_helper_pins(self):
        for name, pin in trial.HELPERS.items():
            trial.checked(Path(__file__).with_name(name + '.py'), pin)

    def test_historical_resource_and_content(self):
        self.assertEqual(trial.selection(self.source, self.root), self.files)
        for count, data in ((395, b'x\ny'), (396, b'other')):
            self.source.error_table = lambda text: (count, data)
            with self.assertRaisesRegex(ValueError, 'DTF'):
                trial.selection(self.source, self.root)

    def test_changed_or_substituted_inputs(self):
        for name in ('SimpleJson.txt', 'stub.ico', 'texts-originals.zip'):
            path = self.root / name
            raw = path.read_bytes()
            path.write_bytes(raw + b'changed')
            with self.assertRaisesRegex(ValueError, 'Different'):
                trial.selection(self.source, self.root)
            path.write_bytes(raw)
        for extra in ({'1.txt': b'wrong'}, {'new': b'extra'}):
            with self.assertRaisesRegex(ValueError, 'historical'):
                trial.check_contents(self.files | extra)

    def test_only_expected_members_written_and_no_overwrite(self):
        path = self.root / 'trial.tar.gz'
        files = {'z': b'1', 'a/' + 'a'*140: b'2'}
        self.assertEqual(trial.write_subset(path, 'prefix/', files), trial.digest(path.read_bytes()))
        with tarfile.open(path, 'r:gz') as tree:
            self.assertEqual({m.name: tree.extractfile(m).read() for m in tree},
                             {'prefix/' + k: v for k, v in files.items()})
        with self.assertRaises(FileExistsError):
            trial.write_subset(path, 'prefix/', files)

    def test_linux_references_are_scoped_to_the_comparison(self):
        original = offline.FRAMEWORK, offline.CROSS_REFERENCES

        def build(sdk, root, inputs, windows, linux, framework):
            self.assertEqual(framework, self.root / 'sdk/10.0.401/ref')
            self.assertEqual(set(offline.FRAMEWORK), set(original[0]))
            self.assertEqual(offline.FRAMEWORK, trial.LINUX_REFS)
            self.assertEqual(offline.CROSS_REFERENCES, trial.LINUX_REFERENCE_MAP)
            self.assertNotEqual(offline.CROSS_REFERENCES, original[1])
            raise RuntimeError('interrupted')

        with patch.object(offline, 'cross_build', build), self.assertRaisesRegex(RuntimeError, 'interrupted'):
            trial.managed_linux(offline, None, None, None, None, self.root)
        self.assertEqual((offline.FRAMEWORK, offline.CROSS_REFERENCES), original)

    def test_linux_references_cannot_mix_versions_or_fall_back(self):
        folder = self.root / 'sdk/10.0.401/ref'
        folder.mkdir(parents=True)
        for name in trial.LINUX_REFS:
            (folder / name).write_bytes(name.encode())
        pins = {p.name: offline.digest(p) for p in folder.iterdir()}
        with patch.object(trial, 'LINUX_REFS', pins):
            for name in pins:
                path = folder / name
                with self.subTest(name=name):
                    path.write_bytes(b'other')
                    with self.assertRaisesRegex(ValueError, 'Different framework reference'):
                        trial.managed_linux(offline, None, None, None, None, self.root)
                    path.unlink()
                    with self.assertRaisesRegex(ValueError, 'Expected regular file'):
                        trial.managed_linux(offline, None, None, None, None, self.root)
                    path.write_bytes(name.encode())

    def test_source_identity_scope(self):
        native = SimpleNamespace(SOURCE=trial.UPSTREAM)
        sdk = SimpleNamespace(native=native, burn=SimpleNamespace(native=native), WIX_SOURCE=trial.UPSTREAM,
                              front=SimpleNamespace(WIX_SOURCE=trial.UPSTREAM))
        with self.assertRaises(RuntimeError), trial.subset_identity(sdk, 'selected'):
            self.assertEqual([sdk.native.SOURCE, sdk.front.WIX_SOURCE, sdk.WIX_SOURCE], ['selected']*3)
            raise RuntimeError
        self.assertEqual([sdk.native.SOURCE, sdk.front.WIX_SOURCE, sdk.WIX_SOURCE], [trial.UPSTREAM]*3)
        sdk.native.SOURCE = 'different'
        with self.assertRaisesRegex(ValueError, 'source identity'), trial.subset_identity(sdk, 'selected'):
            self.fail()

    def test_preview_preserves_transport_and_rejects_other_changes(self):
        files = {'notices/SimpleJson.txt': trial.NOTICE}
        inputs = {'wix.tar.gz': 'selected', '10.range': 'sdk'}
        reference = dict(files=files, inputs={'wix.tar.gz': trial.UPSTREAM, '10.range': 'sdk'},
                         revision='project', sdkBuilt=False, productMsiBuilt=False, distributionApproved=False)
        with patch.object(trial, 'PREFLIGHT', trial.digest(trial.encode(reference))):
            trial.compare_preview(dict(files=files), inputs, 'project')
            self.assertEqual(inputs['wix.tar.gz'], 'selected')
            with self.assertRaisesRegex(ValueError, 'historical'):
                trial.compare_preview(dict(files=files), inputs | {'10.range': 'other'}, 'project')
            files['notices/SimpleJson.txt'] = 'changed'
            with self.assertRaisesRegex(ValueError, 'SimpleJson'):
                trial.compare_preview(dict(files=files), inputs, 'project')

    def test_edited_selection_verifies_sidecars_and_excludes_review_materials(self):
        import wix_reference_terms as terms
        self.assertEqual(trial.text_archive(True), terms.SOURCES['edited'])
        folder = self.root / 'edited'
        folder.mkdir()
        notices = self.root / 'source-notices'
        notices.mkdir()
        for name in ('stub.ico', 'SimpleJson.txt'):
            (folder / name).write_bytes((self.root / name).read_bytes())
        files = {'src/' + str(i) + '.cs': str(i).encode() for i in range(1025)}
        files.update({'LICENSE.TXT': b'terms one', 'OSMFEULA.txt': b'terms two'})
        for name in ('LICENSE.TXT', 'OSMFEULA.txt', 'SimpleJson.txt'):
            (notices / name).write_bytes(files.get(name, b'terms'))
        (notices / 'windows-sys-MIT.txt').write_bytes(b'bindings MIT')
        self.enterContext(patch.object(trial, 'WINDOWS_MIT', trial.digest(b'bindings MIT')))
        archive = folder / 'texts-edited.zip'
        with ZipFile(archive, 'w') as z:
            for name, raw in files.items():
                z.writestr(name, raw)
            z.writestr('src/strings.txt', b'messages')
            z.writestr('notices/SimpleJson.txt', b'terms')
            z.writestr('notices/windows-sys-MIT.txt', b'bindings MIT')
            z.writestr('selection.json', b'control')
            z.writestr('adapted/src/test.cs', b'for review only')
        self.source.ERRORS = 'src/strings'
        files.update({'src/strings.resources': b'x\r\ny', 'test.ico': b'icon'})
        hashes = {k: trial.digest(v) for k, v in files.items()}
        content = json.dumps(hashes, sort_keys=True, separators=(',', ':')).encode()
        with patch.multiple(trial, EDITED=trial.digest(archive.read_bytes()), EDITED_CONTENTS=trial.digest(content)):
            self.assertEqual(trial.selection(self.source, folder, True), files)
            with self.assertRaisesRegex(ValueError, 'texts-originals'):
                trial.selection(self.source, folder)
            with self.assertRaisesRegex(ValueError, 'historical'):
                trial.check_contents(files)
            (notices / 'windows-sys-MIT.txt').write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError, 'windows-sys-MIT'):
                trial.selection(self.source, folder, True)
            (notices / 'windows-sys-MIT.txt').write_bytes(b'bindings MIT')
            (notices / 'LICENSE.TXT').write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'LICENSE.TXT'):
                trial.selection(self.source, folder, True)
            archive.write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError, 'texts-edited'):
                trial.selection(self.source, folder, True)

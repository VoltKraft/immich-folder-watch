"""Host-only checks of independent Notebook and Windows workspace compiler boundaries."""
import hashlib
import json
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
WORKSPACE = runpy.run_path(str(HERE/'workspace.py'))
INSTALL = runpy.run_path(str(HERE/'desktop-connection/install.py'))
PAIR = runpy.run_path(str(HERE/'desktop-connection/candidate_pair.py'))
TARGET = WORKSPACE['LLVM_TARGET']
OLD = WORKSPACE['TARGET']


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        commit = json.loads((WORKSPACE['ROOT']/'rust/toolchain-inputs.json').read_bytes())['commit']
        self.build = dict(target=TARGET, suite='workspace', gnullvm=WORKSPACE['llvm_inputs'](),
                          rustc=f'host: {WORKSPACE["LINUX_HOST"]}\ncommit-hash: {commit}\n',
                          snapshotReader={'original': f'/work/{TARGET}/release/examples/snapshot_rows.exe'})
        self.rows = {'test.exe': {'original': f'/work/{TARGET}/debug/deps/test.exe'}}

    def test_native_and_cross_archives_are_distinct(self):
        check = WORKSPACE['workspace_target']
        self.assertEqual(check(self.build, self.rows), TARGET)
        self.assertEqual(check({'target': OLD}, {}), OLD)
        for override in (dict(target=OLD), dict(target='aarch64-pc-windows-gnullvm'),
                         dict(suite='gui'), dict(gnullvm={}), dict(rustc='host: '+OLD),
                         dict(snapshotReader={'original': '/release/examples/snapshot_rows.exe'})):
            with self.subTest(override=override), self.assertRaises(ValueError):
                check(dict(self.build, **override), self.rows)
        with self.assertRaises(ValueError):
            check(self.build, {'test.exe': {'original': 'C:/debug/deps/test.exe'}})

    def test_compiler_pins_are_independent(self):
        for key in self.build['gnullvm']:
            changed = dict(self.build['gnullvm'], **{key: '0'*64})
            with self.subTest(key=key), self.assertRaises(ValueError):
                WORKSPACE['workspace_target'](dict(self.build, gnullvm=changed), self.rows)


class NotebookTests(unittest.TestCase):
    def setUp(self):
        self.binary = Path(self.enterContext(tempfile.TemporaryDirectory()))/'job-notebook.exe'
        self.binary.write_bytes(b'host-only fixture')
        self.digest = hashlib.sha256(self.binary.read_bytes()).hexdigest()
        self.pin = dict(revision=PAIR['RUST_2862'], packageSha256=PAIR['RUST_2862_PACKAGE'])
        self.legacy = dict(revision=PAIR['REVISION'], packageSha256=PAIR['PACKAGE'])
        self.native = dict(target=OLD, revision=self.legacy['revision'], dependencies={'root': 'job-notebook'},
                           executableSha256=self.digest)
        self.llvm = runpy.run_path(str(INSTALL['QA']/'gnullvm.py'))
        link = WORKSPACE['llvm_inputs']()
        link.pop('host')
        link.update(imports={'example': ['test']}, replaySha256=self.digest, archiveEntriesChecked=1, retained=1)
        self.cross = dict(self.native, revision=self.pin['revision'], target=TARGET, format='ifw-notebook-gnullvm-v1',
                          files={self.binary.name: self.digest}, packageSha256=self.pin['packageSha256'],
                          dependencies={'root': 'job-notebook', 'target': TARGET}, gnullvm=link,
                          registryReceiptSha256=self.llvm['GUI'],
                          compilerUnits=dict(target=TARGET, binary=self.binary.name, rootPackage='job-notebook v0.0.0'))

    def test_historical_notebook_outlasted_application_msvc(self):
        check = INSTALL['check_consumer']
        for key in ('PREVIOUS_MSVC', 'FIRST_MINGW', 'REVISION', 'PARENT_EDIT', 'PUBLICATION_EDIT'):
            revision = PAIR[key]
            pin = dict(revision=revision, packageSha256=PAIR['PACKAGES'][revision][0])
            with self.subTest(key=key):
                check(dict(self.native, revision=revision), pin, self.binary)
        for override in (dict(dependencies=dict(root='job-notebook', target=TARGET)),
                         dict(compilerUnits=dict(target=TARGET)), dict(gnullvm={}), dict(format='')):
            with self.subTest(override=override), self.assertRaises(ValueError):
                check(dict(self.native, **override), self.legacy, self.binary)
        with self.assertRaises(ValueError):
            check(self.native, dict(self.legacy, packageSha256=self.pin['packageSha256']), self.binary)

    def test_older_transfer_requires_the_full_revision_in_its_manifest(self):
        for revision in ('182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d', '00ef48f4fca976135323ff8f360a69aab3244cb1'):
            with self.subTest(revision=revision):
                self.assertTrue(INSTALL['historical_notebook'](dict(revision=revision)))
                self.assertFalse(INSTALL['historical_notebook'](dict(revision=revision[:8] + '0'*32)))

    def test_relabelled_msvc_receipt_cannot_stage_a_modern_notebook(self):
        for pin in (self.pin, dict(revision=PAIR['RUST_MSI'], packageSha256=PAIR['RUST_MSI_PACKAGE']),
                    dict(revision='a'*40, packageSha256='b'*64)):
            record = dict(self.native, revision=pin['revision'], dependencies=dict(root='job-notebook', target=OLD))
            with self.subTest(pin=pin), self.assertRaisesRegex(ValueError, 'compiler target'):
                INSTALL['check_consumer'](record, pin, self.binary)

    def test_matched_llvm_pair(self):
        check = INSTALL['check_consumer']
        with patch.object(self.llvm['probe'], 'inspect_image', return_value={'imports': self.cross['gnullvm']['imports']}):
            check(self.cross, self.pin, self.binary)
        for record in (dict(self.native, target=TARGET), dict(self.cross, target=OLD),
                       dict(self.cross, revision='d'*40), dict(self.cross, packageSha256='c'*64),
                       dict(self.cross, gnullvm=dict(self.cross['gnullvm'], replaySha256='f'*64)),
                       dict(self.cross, compilerUnits=dict(self.cross['compilerUnits'], target=OLD))):
            with self.subTest(target=record['target']), self.assertRaises(ValueError):
                check(record, self.pin, self.binary)
        self.binary.write_bytes(b'changed')
        for record, pin in ((self.native, self.legacy), (self.cross, self.pin)):
            with self.assertRaises(ValueError):
                check(record, pin, self.binary)


if __name__ == '__main__':
    unittest.main()

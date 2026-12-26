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
        self.pin = dict(revision='a'*40, packageSha256='b'*64)
        self.native = dict(target=OLD, revision=self.pin['revision'], dependencies={'root': 'job-notebook'},
                           executableSha256=self.digest)
        self.llvm = runpy.run_path(str(INSTALL['QA']/'gnullvm.py'))
        link = WORKSPACE['llvm_inputs']()
        link.pop('host')
        link.update(imports={'example': ['test']}, replaySha256=self.digest, archiveEntriesChecked=1, retained=1)
        self.cross = dict(self.native, target=TARGET, format='ifw-notebook-gnullvm-v1',
                          files={self.binary.name: self.digest}, packageSha256=self.pin['packageSha256'],
                          dependencies={'root': 'job-notebook', 'target': TARGET}, gnullvm=link,
                          registryReceiptSha256=self.llvm['GUI'],
                          compilerUnits=dict(target=TARGET, binary=self.binary.name, rootPackage='job-notebook v0.0.0'))

    def test_matched_pair_and_native_control(self):
        check = INSTALL['check_consumer']
        check(self.native, self.pin, self.binary)
        with patch.object(self.llvm['probe'], 'inspect_image', return_value={'imports': self.cross['gnullvm']['imports']}):
            check(self.cross, self.pin, self.binary)
        for record in (dict(self.native, target=TARGET), dict(self.cross, target=OLD),
                       dict(self.cross, revision='d'*40), dict(self.cross, packageSha256='c'*64),
                       dict(self.cross, gnullvm=dict(self.cross['gnullvm'], replaySha256='f'*64)),
                       dict(self.cross, compilerUnits=dict(self.cross['compilerUnits'], target=OLD))):
            with self.subTest(target=record['target']), self.assertRaises(ValueError):
                check(record, self.pin, self.binary)
        self.binary.write_bytes(b'changed')
        for record in (self.native, self.cross):
            with self.assertRaises(ValueError):
                check(record, self.pin, self.binary)


if __name__ == '__main__':
    unittest.main()

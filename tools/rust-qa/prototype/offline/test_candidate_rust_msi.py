"""Use small authenticated ZIPs and substitute only the expensive MSI content inspection."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import candidate_rust_msi as reader


class RustDownloads(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.revision = 'a' * 40
        self.driver = self.enterContext(reader.observer())
        self.records = {}
        self.write(reader.PROJECT, {'LICENSE': b'license'})
        self.source = self.records[reader.PROJECT]
        self.enterContext(patch.object(reader, 'build_number', return_value=2862))
        self.git = self.enterContext(patch.object(reader, 'git', return_value=b'writer source'))
        self.enterContext(patch.object(self.driver.binaries, 'git', return_value=b'license'))
        self.prepare = self.enterContext(patch.object(self.driver.linux_payload, 'prepare',
                                                     return_value=({}, {})))
        self.enterContext(patch.object(self.driver, 'recipe', side_effect=self.recipe))
        self.enterContext(patch.object(self.driver, 'inspect', side_effect=self.inspect))
        self.linked, self.payload = {}, {}
        for arch, label in reader.LABELS.items():
            product = reader.identity(self.driver.candidate, self.revision, arch, 2862)
            self.payload[arch] = {n: n.encode() for n in reader.binaries.payload_files(arch) | {'LICENSE', 'SOURCE.txt'}}
            self.write('windows-payload-' + arch, self.payload[arch])
            linked = self.home / arch
            linked.mkdir()
            msi = linked / 'prototype.msi'
            msi.write_bytes(arch.encode())
            companion = linked / 'companion.zip'
            facts = self.inspect(None, msi, None, self.recipe(product, {}, {}, 'b' * 64), companion)
            files = {'prototype.msi': msi.read_bytes(), 'companion.zip': companion.read_bytes(),
                     **self.driver.documents(linked, facts, self.source)}
            self.linked[arch] = files
            self.write('windows-linked-' + arch, files)
            self.write('private-rust-msi-' + label, files)

    def write(self, name, files):
        path = self.home / (name + '.zip')
        with ZipFile(path, 'w') as archive:
            archive.comment = name.encode()  # The two outer containers need not be identical.
            for key, value in files.items():
                archive.writestr(key, value)
        self.records[name] = dict(id=len(self.records) + 1, run=9, archive=path.name,
                                  sha256=reader.digest(path.read_bytes()))

    def recipe(self, product, payload, helpers, writer):
        return dict(product, writerSha256=writer, archiveSha256=reader.digest(product['architecture'].encode()),
                    writerSources={'tools/rust-msi/Cargo.toml': reader.digest(b'writer source')})

    def inspect(self, stage, msi, inputs, facts, companion):
        self.assertEqual(msi.read_bytes(), facts['architecture'].encode())
        companion.write_bytes(b'generated companion')
        return dict(facts, readback={'tables': 20}, sha256=reader.digest(msi.read_bytes()),
                    companionSha256=reader.digest(companion.read_bytes()))

    def check(self):
        return reader.check(self.home, self.records, self.revision)

    def test_both_targets_reach_the_offline_reader_with_the_early_project(self):
        result = self.check()
        self.assertEqual(set(result), set(reader.LABELS))
        for arch, call in zip(reader.LABELS, self.prepare.call_args_list, strict=True):
            self.assertEqual(call.args[1:3], (arch, self.revision))
            self.assertEqual(call.args[4], self.source)
            self.assertEqual(result[arch]['version'], '0.2.2862')
            self.assertEqual(result[arch]['portableSha256'], reader.digest(arch.encode()))
            self.assertEqual(result[arch]['container'], {'tables': 20})
        self.git.assert_called_with('cat-file', 'blob', self.revision + ':tools/rust-msi/Cargo.toml')

    def test_different_runs_and_changed_writer_sources_fail(self):
        with patch.dict(self.records['windows-linked-arm64'], run=8), self.assertRaisesRegex(ValueError, 'workflow run'):
            self.check()
        self.git.return_value = b'changed'
        with self.assertRaisesRegex(ValueError, 'committed Rust MSI source'):
            self.check()

    def test_intermediate_and_final_download_must_agree_on_every_member(self):
        for name in self.linked['x64']:
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'linked and final'):
                self.write('windows-linked-x64', {**self.linked['x64'], name: b'changed'})
                self.check()

    def test_matching_substitutions_still_require_the_original_documents_and_companion(self):
        for name in ('companion.zip', 'SOURCE.txt', 'LICENSE', 'SHA256SUMS'):
            for kind in ('windows-linked-x64', 'private-rust-msi-x64'):
                self.write(kind, {**self.linked['x64'], name: b'changed'})
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Different'):
                self.check()

    def test_payload_members_are_exact_and_only_x64_carries_the_kit_receipt(self):
        for arch, name in [('arm64', 'windows-package.json'), ('x64', '../outside')]:
            with self.subTest(arch=arch), self.assertRaisesRegex(ValueError, 'members'):
                self.write('windows-payload-' + arch, {**self.payload[arch], name: b'extra'})
                self.check()
            self.write('windows-payload-' + arch, self.payload[arch])
        del self.payload['x64']['windows-package.json']
        self.write('windows-payload-x64', self.payload['x64'])
        with self.assertRaisesRegex(ValueError, 'members'):
            self.check()

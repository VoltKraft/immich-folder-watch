"""Small inert fixtures for current x64 comparisons. Do not import a real bundle in unit tests."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import recipient_outputs as reader


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


class Outputs(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.rev, self.tree = 'a'*40, 'b'*40
        self.report = self.home / 'projects.json'
        self.linked = self.home / 'linked'
        self.portable = self.home / reader.PORTABLE
        self.portable.write_bytes(b'inner zip')
        self.linked.mkdir()
        (self.linked / reader.MSI).write_bytes(b'installer')
        msi, portable = digest(b'installer'), digest(b'inner zip')
        self.build = dict(sha256=msi, repeatedSha256=msi, architecture='x64', revision=self.rev,
                          experimental=False, archiveSha256=portable)
        self.row = dict(revision=self.rev, sourceId=10, portableSha256=portable, msiSha256=msi,
                        payloadSha256=digest(b'outer zip'))
        self.linux = self.home / 'linux'
        self.data = {reader.TAR: b'archive', reader.BUNDLE: b'bundle', reader.BUILD: b'build', reader.NOTEBOOK: b'job',
                     reader.COMPILER: json.dumps(dict(revision=self.rev, executableSha256=digest(b'job'),
                                                      target='x86_64-unknown-linux-gnu')).encode()}
        self.paths = {}
        for key, raw in self.data.items():
            dest = self.linux / (key if '/' in key else 'portable/' + key)
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
            self.paths[key] = dest
        self.sources = {'windows-project-sources': dict(id=10),
                        'rust-linux-inputs-x86_64': dict(sha256={k: digest(v) for k, v in self.data.items()})}
        self.write()
        self.verify = Mock(return_value={'commit': 'checked'})
        self.enterContext(patch.object(reader.runpy, 'run_path', return_value={'verify_payload': self.verify}))
        self.git = self.enterContext(patch.object(reader.subprocess, 'check_output', return_value=self.tree))

    def write(self):
        raw = json.dumps(self.build).encode()
        (self.linked / 'build.json').write_bytes(raw)
        self.row['buildSha256'] = digest(raw)
        data = dict(revision=self.rev, tree=self.tree, sources=self.sources, installers=dict(x64=self.row))
        self.report.write_text(json.dumps(data))
        self.pin = digest(self.report.read_bytes())

    def check(self, **groups):
        return reader.compare(self.rev, self.report, self.pin, **groups)

    def test_all_five_and_no_independence_or_license_inference(self):
        result = self.check(linux=self.linux, portable=self.portable, linked=self.linked)
        self.assertTrue(result['allFiveFilesMatched'])
        self.assertEqual(set(result['products']), {reader.MSI, reader.PORTABLE, reader.NOTEBOOK,
                                                   Path(reader.TAR).name, Path(reader.BUNDLE).name})
        self.assertEqual(len(result['receipts']), 3)
        for key in ('independentRecipientVerified', 'accessVerified', 'distributionApproved'):
            self.assertIs(result[key], False)
        self.verify.assert_called_once_with(self.rev, b'archive', b'build', b'bundle', reject_critical=True)

    def test_older_reports_cannot_substitute_outer_zip_or_omit_notebook_compiler(self):
        del self.row['portableSha256']
        del self.sources['rust-linux-inputs-x86_64']['sha256'][reader.COMPILER]
        self.write()
        with self.assertRaisesRegex(ValueError, 'updated reader'):
            self.check(portable=self.portable)
        with self.assertRaisesRegex(ValueError, 'notebook-report'):
            self.check(linux=self.linux)
        self.verify.assert_not_called()

    def test_partial_checks_stay_partial(self):
        with self.assertRaisesRegex(ValueError, 'at least one'):
            self.check()
        for key in ('linux', 'portable', 'linked'):
            result = self.check(**{key: getattr(self, key)})
            self.assertFalse(result['allFiveFilesMatched'])
            self.assertEqual(len(result['products']), 3 if key == 'linux' else 1)

    def test_linux_unmatched_bytes_or_tree_stop_before_import(self):
        for key, path in self.paths.items():
            path.write_bytes(b'changed')
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, 'Different'):
                self.check(linux=self.linux)
            path.write_bytes(self.data[key])
        self.git.return_value = 'c'*40
        with self.assertRaisesRegex(ValueError, 'tree'):
            self.check(linux=self.linux)
        self.verify.assert_not_called()

    def test_explicit_binding_requires_both_windows_outputs_and_the_original_record(self):
        binding = [self.home / 'native.json', 'd' * 64, 'e' * 64]
        for group in ('portable', 'linked'):
            with self.assertRaisesRegex(ValueError, 'both'):
                self.check(binding=binding, **{group: getattr(self, group)})
        self.assertNotIn('binding', self.check(linked=self.linked, portable=self.portable))
        self.git.return_value = 'f' * 40
        with self.assertRaisesRegex(ValueError, 'tree'):
            self.check(linked=self.linked, portable=self.portable, binding=binding)
        self.git.return_value = self.tree
        with self.assertRaisesRegex(ValueError, 'recipient.json'):
            self.check(linked=self.linked, portable=self.portable, binding=binding)
        self.verify.assert_not_called()

    def test_failed_inventory_is_fatal(self):
        self.verify.side_effect = ValueError('failed import')
        with self.assertRaisesRegex(ValueError, 'failed import'):
            self.check(linux=self.linux)

    def test_windows_inner_zip_and_repeated_build(self):
        self.portable.write_bytes(b'outer zip')
        with self.assertRaisesRegex(ValueError, 'Different'):
            self.check(portable=self.portable)
        for key, value in (('archiveSha256', 'd'*64), ('repeatedSha256', 'e'*64), ('experimental', True),
                           ('architecture', 'arm64'), ('revision', 'f'*40)):
            with self.subTest(key=key), patch.dict(self.build, {key: value}), self.assertRaisesRegex(ValueError, 'MSI'):
                self.write()
                self.check(linked=self.linked)
        self.write()
        (self.linked / reader.MSI).write_bytes(b'other')
        with self.assertRaisesRegex(ValueError, 'prototype.msi'):
            self.check(linked=self.linked)

    def test_different_project_or_report_and_duplicate_keys(self):
        with patch.dict(self.row, sourceId=11), self.assertRaisesRegex(ValueError, 'Windows project'):
            self.write()
            self.check(portable=self.portable)
        self.write()
        with self.assertRaisesRegex(ValueError, 'revision'):
            reader.compare('f'*40, self.report, self.pin, linux=self.linux)
        self.report.write_bytes(b'{"sources": {},' + self.report.read_bytes()[1:])
        with self.assertRaisesRegex(ValueError, 'projects.json'):
            self.check(linux=self.linux)
        self.pin = digest(self.report.read_bytes())
        with self.assertRaisesRegex(ValueError, 'Repeated'):
            self.check(linux=self.linux)
        self.verify.assert_not_called()

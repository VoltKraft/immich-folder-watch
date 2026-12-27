"""Portable controls for the filtered SQLite and persistence comparison."""
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import sqlite_variant as variant


class VariantTests(unittest.TestCase):
    def setUp(self):
        self.header = f'#define SQLITE_SOURCE_ID      "{variant.ALT}"\n'.encode()
        self.original = f'const SQLITE_SOURCE_ID: &str = "{variant.BASE}";'.encode()

    def test_trial_changes_only_the_rust_constant(self):
        adjusted = variant.trial_constant(self.original, self.header)
        self.assertEqual(self.original.replace(b'ca76', b'alt1'), adjusted)
        self.assertIn(b'ca76', self.original)

    def test_rejects_an_ambiguous_or_unexpected_identity(self):
        for source, header in [(self.original * 2, self.header), (b'', self.header),
                               (self.original, self.header * 2),
                               (self.original, self.header.replace(b'alt1', b'ca76')),
                               (self.original, self.header.replace(b'555e', b'0000'))]:
            with self.subTest(header=header), self.assertRaisesRegex(ValueError, 'source ID'):
                variant.trial_constant(source, header)

    def test_unreviewed_archive_fails_before_extraction(self):
        with patch.object(variant.zipfile, 'ZipFile') as opened:
            with self.assertRaisesRegex(ValueError, 'filtered ZIP'):
                variant.filtered_files(b'wrong input', b'wrong crate')
            opened.assert_not_called()

    def test_only_the_local_sqlite_patch_may_change_the_lock(self):
        entry = dict(name='libsqlite3-sys', version='0.40.0', dependencies=['cc'])
        before = dict(package=[dict(entry, checksum=variant.sqlite.CRATE, source='registry'),
                               dict(name='cc', version='1')])
        after = dict(package=[entry, dict(name='cc', version='1')])
        variant.check_lock(copy.deepcopy(before), after)
        for index in (0, 1):
            changed = copy.deepcopy(after)
            changed['package'][index]['version'] = '2'
            with self.assertRaisesRegex(ValueError, 'Cargo lock'):
                variant.check_lock(copy.deepcopy(before), changed)

    def test_project_input_digest_covers_names_and_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / variant.SCOPE[0]
            path.parent.mkdir()
            path.write_bytes(b'original')
            first = variant.project_files(root)
            self.assertEqual(first, variant.project_files(root))
            path.write_bytes(b'modified')
            self.assertNotEqual(first, variant.project_files(root))
            path.unlink()
            self.assertNotEqual(first, variant.project_files(root))

    def test_separate_expected_binding_and_runtime_contracts(self):
        with patch.object(variant.subprocess, 'run') as run:
            run.return_value.returncode = 0
            run.return_value.stdout = ('test variant_contract ... ok\n'
                                       'test result: ok. 1 passed; 0 failed; 0 ignored;\n')
            for phase, binding in [('stale', variant.BASE), ('rejected', variant.ALT)]:
                report = variant.cargo_test(phase)
                self.assertEqual(variant.ALT, report['runtime'])
                self.assertEqual(binding, report['binding'])
                self.assertEqual('UnqualifiedBuild', report['snapshot'])
                self.assertIn('--locked', run.call_args.args[0])
                self.assertIn('--offline', run.call_args.args[0])
            for phase in ('product', 'trial'):
                with self.assertRaisesRegex(ValueError, 'Incomplete persistence tests'):
                    variant.cargo_test(phase)

    def test_disposable_build_has_no_writable_host_mount_or_network(self):
        command = variant.command(Path('/workspace/example'))
        self.assertIn('--unshare-all', command)
        self.assertNotIn('--share-net', command)
        self.assertIn('--clearenv', command)
        self.assertIn('--ro-bind-data', command)
        self.assertIn('--tmpfs', command)
        self.assertNotIn('--bind', command)


if __name__ == '__main__':
    unittest.main()

"""Small regressions for the private windows-rs source comparison."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import recipient_imports as proof


class ImportTests(unittest.TestCase):
    def test_require_the_project_revision_target_notice_pair_and_library(self):
        target = 'x86_64_gnullvm'
        path = 'crates/targets/' + target
        name = proof.library(target)
        reference = {'license-mit': b'mit', 'license-apache-2.0': b'apache', path + '/' + name: b'library'}
        vcs = dict(git=dict(sha1=proof.inputs.REVISION), path_in_vcs=path)
        files = {'license-mit': b'mit', 'license-apache-2.0': b'apache', name: b'library',
                 '.cargo_vcs_info.json': json.dumps(vcs).encode()}
        self.assertEqual(proof.compare(target, files, reference), proof.sha(b'library'))
        for key in files:
            with self.subTest(key=key), self.assertRaises(ValueError):
                proof.compare(target, files | {key: b'{}'}, reference)

    def test_modified_source_stops_before_compilation(self):
        with tempfile.TemporaryDirectory() as work, patch.object(proof.run, 'rust_tools') as tools:
            path = Path(work) / 'source.tar'
            path.write_bytes(b'changed source')
            with self.assertRaisesRegex(ValueError, 'exact source selection'):
                proof.regenerate(path, Path('unused'), Path(work))
            tools.assert_not_called()

    def test_only_the_archive_index_may_change(self):
        entries = [dict(name='a', sha256='first'), dict(name='a', sha256='second')] * 10832
        with patch.object(proof, 'archive_members', return_value=[dict(name='/'), dict(name='//'), *entries]):
            self.assertEqual(proof.ordered_members(None), entries)
        for mutated in (list(reversed(entries)), entries[:-1], [dict(name='a', sha256='bad'), *entries[1:]]):
            with patch.object(proof, 'ordered_members', side_effect=[entries, mutated]), \
                    patch.object(proof.subprocess, 'run') as command:
                with self.assertRaisesRegex(ValueError, 'Changed import members'):
                    proof.gnu_format(Path('folder'), 'llvm-ar')
                self.assertEqual(command.call_args.args[0], ['llvm-ar', '--format=gnu', '-M'])

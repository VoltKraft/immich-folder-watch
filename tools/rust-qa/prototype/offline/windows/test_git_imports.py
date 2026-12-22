"""Synthetic public Microsoft source selection, without Git or network access."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import git_imports as git


class GitImports(unittest.TestCase):
    def test_only_selected_metadata_generators_baselines_and_notices(self):
        names = ['license-mit', 'license-apache-2.0', 'crates/libs/bindgen/default/Windows.winmd',
                 'crates/libs/metadata/src/lib.rs', 'crates/targets/baseline/kernel32.dll.c', *sorted(git.GNU)]
        extra = ['crates/targets/aarch64_gnullvm/lib/libwindows.0.52.0.a',
                 'crates/targets/x86_64_msvc/lib/windows.0.52.0.lib',
                 'crates/targets/baseline/extra/a.c', 'crates/tools/gnu/target/debug/tool.exe']
        tree = b''.join(b'100644 blob x\t' + name.encode() + b'\0' for name in names + extra)
        paths = git.sha(''.join(n + '\n' for n in sorted(names)).encode())
        with patch.multiple(git, TREE=git.sha(tree), PATHS=paths):
            self.assertEqual(git.selection(tree), dict.fromkeys(names, b'x'))
            with self.assertRaisesRegex(ValueError, 'tree'):
                git.selection(tree[:-1])
            with patch.object(git, 'PATHS', 'other'), self.assertRaisesRegex(ValueError, 'paths'):
                git.selection(tree)
        for bad in (tree.replace(b'100644', b'120000'), tree + tree):
            with patch.object(git, 'TREE', git.sha(bad)), self.assertRaisesRegex(ValueError, 'entry'):
                git.selection(bad)

    def test_no_other_commit_or_unrequested_content(self):
        header = b'commit ' + git.inputs.REVISION.encode() + b'\ntree x\n'
        git.check_inventory(header, set())
        git.check_inventory(header + b'blob selected\n', {b'selected'})
        for extra in (b'commit parent\n', b'blob library\n', b'tag tag\n'):
            with self.assertRaisesRegex(ValueError, 'history'):
                git.check_inventory(header + extra, set())
        with self.assertRaisesRegex(ValueError, 'history'):
            git.check_inventory(header, {b'missing'})

    def test_unexpected_content_stops_before_second_fetch(self):
        with patch.object(git.subprocess, 'check_output', return_value=b'blob unexpected\n') as run:
            with self.assertRaisesRegex(ValueError, 'history'):
                git.acquire(Path('unused'))
            fetches = [call.args[0] for call in run.call_args_list if 'fetch' in call.args[0]]
            self.assertEqual(len(fetches), 1)
            self.assertIn('--filter=blob:none', fetches[0])
            self.assertIn('--depth=1', fetches[0])

    def test_batch_does_not_accept_corrupt_or_trailing_bytes(self):
        names = {'source': b'a'}
        data = b'a blob 3\na\0b\n'
        self.assertEqual(git.read_sources(names, data), {'source': b'a\0b'})
        for raw in (data + data, data[:-1], data.replace(b'blob', b'tree'), data.replace(b'a blob', b'b blob'),
                    data.replace(b'3', b'33554433'), data.replace(b'3', b'-1')):
            with self.assertRaises(ValueError):
                git.read_sources(names, raw)

    def test_no_new_output_on_wrong_source_or_bundle_and_no_overwrite(self):
        files = {'license-mit': b'example'}
        with TemporaryDirectory() as tmp, patch.object(git, 'acquire', return_value=files) as fetch:
            output = Path(tmp) / 'sources.tar'
            with self.assertRaisesRegex(ValueError, 'Microsoft sources'):
                git.prepare(output)
            pin = git.sha(git.inputs.manifest({'license-mit': git.sha(b'example')}))
            with patch.object(git, 'CONTENTS', pin), patch.object(git.inputs, 'write_source_manifest'):
                with self.assertRaisesRegex(ValueError, 'reconstruction TAR'):
                    git.prepare(output)
            self.assertEqual(list(Path(tmp).iterdir()), [])
            output.write_bytes(b'keep')
            with self.assertRaisesRegex(ValueError, 'new private'):
                git.prepare(output)
            self.assertEqual(fetch.call_count, 2)
            self.assertEqual(output.read_bytes(), b'keep')

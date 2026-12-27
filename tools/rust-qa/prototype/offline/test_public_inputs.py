"""Inert controls for the e2845a6c public input reconstruction."""
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import candidate_project as project
import public_inputs as trial


class PublicInputs(unittest.TestCase):
    def test_catalog_from_pinned_locks_without_git_or_network(self):
        with patch.object(trial.input_set, 'git_blob', side_effect=lambda _, p: (trial.input_set.ROOT/p).read_bytes()):
            records = trial.plan()
        def one_commit(revision, name):
            self.assertEqual(revision, 'c' * 40)
            return (trial.input_set.ROOT / name).read_bytes()

        with patch.object(trial.input_set, 'git_blob', side_effect=one_commit):
            self.assertEqual(project.catalog('c' * 40), records)
            pins = {name: trial.digest(one_commit('c' * 40, name)) for name in project.PINS}
            self.assertEqual(trial.digest(trial.encoded(pins)), project.DECLARATIONS)
        self.assertEqual(len(records), 486)
        self.assertEqual(len({Path(name).name for name in records}), 486)
        self.assertEqual(sum(url.startswith('https://') for url, _ in records.values()), 485)
        self.assertEqual(records['artifacts/rust/gui-source-inputs/pr-8828.diff'][0], trial.PATCH)
        self.assertIn('https://static.crates.io/crates/ndk-sys/ndk-sys-0.6.0+11769913.crate',
                      [url for url, _ in records.values()])

    def test_foreign_catalog_does_not_reach_fetch(self):
        original = trial.input_set.ROOT
        def different(_, name):
            data = (original/name).read_bytes()
            return data.replace(b'https://www.unicode.org', b'https://example.invalid')

        with patch.object(trial.input_set, 'git_blob', side_effect=different):
            with self.assertRaisesRegex(ValueError, 'source plan'):
                trial.plan()

    def test_cache_only_accepts_verified_bytes(self):
        with tempfile.TemporaryDirectory() as work, patch.object(subprocess, 'check_output') as curl:
            cache = Path(work)
            name = 'inputs/package.crate'
            url = 'https://example.invalid/package.crate'
            expected = trial.digest(b'expected')
            path = cache / 'package.crate'
            curl.return_value = b'different'
            with self.assertRaisesRegex(ValueError, 'Different input'):
                trial.acquire(cache, name, url, expected)
            self.assertFalse(path.exists())
            curl.return_value = b'expected'
            trial.acquire(cache, name, url, expected)
            self.assertEqual(path.read_bytes(), b'expected')
            curl.reset_mock()
            trial.acquire(cache, name, url, expected)
            path.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError, 'Different input'):
                trial.acquire(cache, name, url, expected)
            curl.assert_not_called()
            self.assertEqual(path.read_bytes(), b'changed')

    def test_egui_patch_is_a_project_blob(self):
        with tempfile.TemporaryDirectory() as work, patch.object(trial.input_set, 'git_blob', return_value=b'diff') as git:
            trial.acquire(Path(work), 'pr-8828.diff', trial.PATCH, trial.digest(b'diff'))
            git.assert_called_once_with(trial.REVISION, trial.PATCH)

    def test_omit_only_the_historical_host_list(self):
        recipe = (trial.HERE / 'rebuild_filtered.sh').read_bytes()
        public = trial.public_recipe(recipe)
        self.assertEqual(trial.digest(public), 'ddd3c35b8d9722a92e9e0380204f4b4c09b46b58092374a166d62bb46610e0a9')
        self.assertNotIn(b'native-x86_64.txt', public)
        self.assertIn(b'dpkg-query -W > native-observed.txt', public)
        self.assertEqual(public.split(b'git init', 1)[1].split(b'echo "Historical')[0],
                         recipe.split(b'git init', 1)[1].split(b'if cmp')[0])
        self.assertEqual(public[public.index(b'test "$(git rev-parse HEAD)"'):],
                         recipe[recipe.index(b'test "$(git rev-parse HEAD)"'):])
        with self.assertRaisesRegex(ValueError, 'Different input'):
            trial.public_recipe(recipe + b'\n')

    def test_no_mixed_cache_or_overwrite(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            with self.assertRaisesRegex(ValueError, 'separate'):
                trial.stage(root, {}, root / 'result')
            with self.assertRaises(FileExistsError):
                trial.stage(root / 'cache', {}, root)

    def test_reconstruction_checks_cache_again_before_projection(self):
        with tempfile.TemporaryDirectory() as work, patch.object(trial, 'reduced') as modify:
            root = Path(work)
            (root / 'crate').write_bytes(b'changed')
            records = {'input/crate': ['unused', trial.digest(b'expected')]}
            with self.assertRaisesRegex(ValueError, 'Different input'):
                trial.reconstruct(root, records, root, root / 'archive')
            modify.assert_not_called()
            self.assertFalse((root / 'archive').exists())

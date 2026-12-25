"""Private workspace compiler checks with synthetic Cargo messages and import tables."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import workspace_gnullvm as trial


class WindowsWorkspaceTests(unittest.TestCase):
    def stream(self, hosted, **overrides):
        root = ('D:/a/immich-folder-watch/immich-folder-watch' if hosted else 'scratch/rebuild/project')
        row = dict(reason='compiler-artifact', package_id=f'path+file:///{root}/rust/crates/example#0.0.0',
                   target=dict(name='account_history', kind=['test']), features=[],
                   profile=dict(test=True, opt_level='0', debug_assertions=True, overflow_checks=True),
                   executable='x/a.exe' if hosted else '/scratch/work/target/x/b.exe')
        row.update(overrides)
        return '\n'.join(map(json.dumps, [row, dict(reason='build-finished', success=True)]))

    def test_only_checkout_and_output_paths_change(self):
        count, programs = trial.compare(self.stream(True), self.stream(False))
        self.assertEqual(count, 1)
        self.assertEqual(list(programs.values()), [('a.exe', '/scratch/work/target/x/b.exe')])

    def test_same_target_name_cannot_hide_swapped_kind_feature_or_crate(self):
        for changed in [dict(target=dict(name='account_history', kind=['example'])),
                        dict(features=['extra']), dict(package_id='other')]:
            with self.assertRaisesRegex(ValueError, 'Cargo selection'):
                trial.compare(self.stream(True), self.stream(False, **changed))

    def test_reject_duplicate_and_unfinished_compiler_records(self):
        text = self.stream(True)
        with self.assertRaisesRegex(ValueError, 'Duplicate'):
            trial.units(text + '\n' + text, '')
        with self.assertRaisesRegex(ValueError, 'Incomplete'):
            trial.units(text.splitlines()[0], '')

    def test_program_must_stay_in_target_profile(self):
        with tempfile.TemporaryDirectory() as work:
            for path in ('/scratch/work/target/x/debug/test.exe',
                         '/scratch/work/target/' + trial.TARGET + '/debug/../test.exe'):
                with self.assertRaises(ValueError):
                    trial.check_executable(Path(work), path, 'debug')

    def test_reject_unexpected_runtime_library_or_userenv_function(self):
        for library in ({'VCRUNTIME140.dll': ['memcpy']}, {'USERENV.dll': ['other']}):
            with patch.object(trial.probe, 'pe_imports', return_value=library), self.assertRaisesRegex(
                    ValueError, 'Unexpected import'):
                trial.imports(None, True)

    def test_extra_math_member_requires_the_expected_library_and_size(self):
        known = {'libmsvcrt.a': trial.probe.UCRT['x86_64'], 'libmingwex.a': 'fixed'}
        obj = 'lib64_libmingwex_a-isnan.o'
        row = dict(inputs=known, entries=22, files=2, sha256='image', objects={obj: 39})
        self.assertTrue(trial.check_capture(row, 'image', known, set()))
        for change in (dict(inputs={'libmsvcrt.a': known['libmsvcrt.a']}),
                       dict(inputs={**known, 'libmingwex.a': 'other'}), dict(objects={obj: 40}),
                       dict(objects={'unknown.o': 39}), dict(sha256='other')):
            with self.assertRaises(ValueError):
                trial.check_capture(dict(row, **change), 'image', known, set())

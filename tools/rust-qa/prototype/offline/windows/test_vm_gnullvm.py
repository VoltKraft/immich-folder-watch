"""Synthetic VM comparison controls without Windows execution."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import vm_gnullvm as vm


class VmToolTests(unittest.TestCase):
    @patch.object(vm.suite.shutil, 'which', return_value='/host/bin/rustc')
    def test_workspace_wrapper_still_rejects_non_test_vm_programs(self, _):
        for name in vm.EXTRA:
            args = ['rustc', '--crate-name', name]
            with self.assertRaisesRegex(ValueError, 'workspace tests'):
                vm.suite.capture(args)
            with self.assertRaisesRegex(ValueError, 'LLVM-MinGW output'):
                vm.suite.capture(args, vm.EXTRA)

    @patch.object(vm.suite.shutil, 'which', return_value='/host/bin/rustc')
    def test_extra_names_are_only_matched_as_exact_crate_names(self, _):
        for args in (['--crate-name', 'other'], ['--cfg', vm.EXTRA[0]], ['--crate-name', vm.EXTRA[0] + '_x']):
            with self.assertRaisesRegex(ValueError, 'workspace tests'):
                vm.suite.capture(['rustc', *args], vm.EXTRA)

    @patch.object(vm.suite.shutil, 'which', return_value='/other/rustc')
    def test_vm_build_rejects_other_compiler(self, _):
        with self.assertRaisesRegex(ValueError, 'isolated Linux'):
            vm.suite.capture(['rustc', '--crate-name', vm.EXTRA[0]], vm.EXTRA)

    def test_verify_only_pinned_source_changes(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / 'code.rs').write_bytes(b'code')
            (root / 'audit.py').write_bytes(b'filtered')
            projected = {'audit.py': vm.sha(root / 'audit.py')}
            reference = {'audit.py': 'original', 'code.rs': vm.sha(root / 'code.rs')}
            self.assertEqual(vm.sources(root, reference, projected), 1)
            for name in projected, {}:
                with self.assertRaisesRegex(ValueError, 'source projection'):
                    vm.sources(root, dict(reference, **{'code.rs': 'modified'}), name)
            with self.assertRaisesRegex(ValueError, 'source projection'):
                vm.sources(root, reference, {})

    @patch.object(vm.portable_units, 'from_messages')
    def test_worker_may_change_target_only(self, messages):
        old = dict(binary='worker.exe', target=vm.MSVC, units=[
            dict(package='app', features=['a'], compiledFor=[vm.MSVC]),
            dict(package='build', features=[], compiledFor=['host'])], nativeBuildDirectives={'app': ['static=a']})
        units = [dict(old['units'][0], compiledFor=[vm.suite.TARGET]), old['units'][1]]
        new = dict(old, target=vm.suite.TARGET, units=units)
        messages.return_value = new
        self.assertEqual(vm.worker_units(b'', old), 2)
        for changed in (old, dict(new, nativeBuildDirectives={}), dict(new, units=units[:1]),
                        dict(new, units=[dict(units[0], features=[]), units[1]])):
            messages.return_value = changed
            with self.assertRaisesRegex(ValueError, 'worker units'):
                vm.worker_units(b'', old)

    def test_reject_different_reference_before_zip_read(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / next(iter(vm.ORIGINALS))).write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError, 'archive'):
                vm.verify(None, None, None, root)

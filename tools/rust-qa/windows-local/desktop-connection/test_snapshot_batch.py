"""Exercise the provisioning boundary and receipt lifecycle without booting Windows."""
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
import json
import tempfile
import unittest
from unittest.mock import patch

import install
import snapshot_batch as batch


class SnapshotBatchTests(unittest.TestCase):
    def test_guest_errors_override_shutdown(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / 'qmp.jsonl'
            stop = json.dumps(dict(event='SHUTDOWN', data=dict(guest=True)))
            path.write_text(stop)
            self.assertEqual(install.shutdown_events(path), [dict(guest=True)])
            for error in ('BLOCK_IO_ERROR', 'GUEST_PANICKED'):
                path.write_text(json.dumps(dict(event=error)) + '\n' + stop)
                with self.assertRaisesRegex(RuntimeError, error):
                    install.shutdown_events(path)

    def test_same_history_in_two_distinct_sessions_of_the_editor(self):
        first = dict(sessionId=2, quitExit=0, editorPid=11, watcherPid=12, entries=list('abcde'))
        reopened = dict(first, editorPid=21, watcherPid=22)
        result = dict(first=first, reopened=reopened, uploadCount=0, mappings=0,
                      accountClocks=0, lastSuccessfulSync=None)
        install.check_history(2, result)
        for change in (dict(sessionId=1), dict(quitExit=1), dict(editorPid=11),
                       dict(watcherPid=12), dict(entries=list('abcdX'))):
            with self.subTest(change=change), self.assertRaises(RuntimeError):
                install.check_history(2, dict(result, reopened=dict(reopened, **change)))
        for key in ('uploadCount', 'mappings', 'accountClocks', 'lastSuccessfulSync'):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                install.check_history(2, dict(result, **{key: 1}))

    def test_non_tmpfs_scratch_is_removed_before_provisioning(self):
        stats = batch.receipt('tray-restart', 3072)
        with patch.object(batch.subprocess, 'check_output', return_value='overlayfs\n'), \
                patch.object(install, 'encrypted_headroom') as headroom, \
                self.assertRaisesRegex(RuntimeError, 'requires tmpfs'), batch.scratch(stats):
            self.fail('Disk-backed scratch was accepted.')
        headroom.assert_not_called()
        self.assertFalse(Path(stats['scratch']).exists())

    def test_changed_package_is_rejected_before_clone(self):
        with tempfile.TemporaryDirectory() as name:
            args = SimpleNamespace(iso=None, python=None, package=None, receipt=None, ram=3072,
                                   output=Path(name), controls=Path(name))
            base = dict(revision='a', packageSha256='b', files={})
            for field in ('revision', 'packageSha256'):
                with self.subTest(field=field), patch.object(batch.subprocess, 'check_output', return_value='tmpfs\n'), \
                        patch.object(install, 'encrypted_headroom'), \
                        patch.object(install, 'prepare', return_value=dict(base, **{field: 'changed'})), \
                        self.assertRaisesRegex(ValueError, 'candidate changed'):
                    batch.observe_copy(args, 'connection-' + ('history' if field == 'revision' else 'details'),
                                       None, base, [])

    def test_setup_and_desktop_do_not_share_discs(self):
        iso = Path('/tmp/windows.iso')
        setup = ' '.join(install.optical_drives(iso, 'snapshot-base'))
        restored = ' '.join(install.optical_drives(None, 'offline-membership'))
        ordinary = ' '.join(install.optical_drives(iso, 'offline-membership'))
        self.assertIn('seed.iso', setup)
        self.assertIn(str(iso), setup)
        self.assertNotIn('job.iso', setup)
        self.assertNotIn('seed.iso', restored)
        self.assertNotIn(str(iso), restored)
        self.assertIn('job.iso', restored)
        self.assertEqual(ordinary, setup + ' ' + restored)

    def test_special_provisioning_never_reuses_a_guest(self):
        for trial in ('product-ime', 'product-display', 'prototype-msi', 'guided-handover',
                      'paired-desktops', 'smb-loopback', 'powercut'):
            with self.subTest(trial=trial), self.assertRaises(ValueError):
                batch.options(trial, Path('.'))

    def test_distinct_membership_controls(self):
        before = batch.options('offline-membership', Path('.'))['membership_control'][0]
        during = batch.options('membership-interruption', Path('.'))['membership_control'][0]
        self.assertEqual(before.parts[0], '76d04ef')
        self.assertEqual(during.parts[0], '5ec834d')
        self.assertEqual(batch.options('log-target', Path('.'))['log_target_control'][1],
                         Path('1e88621/checks/windows-package.json'))

    def test_clean_guest_is_required_even_after_a_pass(self):
        with tempfile.TemporaryDirectory() as name:
            stats = dict(scratch=name, encryptedDisk=dict(removed=True, keyDestroyed=True))
            with self.assertRaises(RuntimeError):
                batch.require_cleanup(stats)
        batch.require_cleanup(stats)
        for key in ('keyDestroyed', 'removed'):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                batch.require_cleanup(dict(stats, encryptedDisk=dict(stats['encryptedDisk'], **{key: False})))

    def test_observer_failure_has_no_pass_or_reused_child(self):
        with tempfile.TemporaryDirectory() as name:
            args = SimpleNamespace(iso=None, python=None, package=None, receipt=None, ram=3072,
                                   output=Path(name), controls=Path(name))

            @contextmanager
            def clone(root, stats):
                self.assertTrue((root / 'job.iso').exists())
                try:
                    yield object()
                finally:
                    stats.update(removed=True, keyDestroyed=True)

            def prepare(root, *args, **kwargs):
                (root / 'job.iso').write_bytes(b'test')
                return dict(observerDiscSha256=install.bootstrap.digest(root / 'job.iso'),
                            revision='a', packageSha256='b')

            with patch.object(batch.subprocess, 'check_output', return_value='tmpfs\n'), \
                    patch.object(install, 'encrypted_headroom'), patch.object(install, 'prepare', prepare), \
                    patch.object(install, 'observe', side_effect=RuntimeError('interrupted')):
                with self.assertRaisesRegex(RuntimeError, 'interrupted'):
                    batch.observe_copy(args, 'tray-restart', SimpleNamespace(clone=clone),
                                       dict(files={}, revision='a', packageSha256='b'), [])
            receipt = json.loads((args.output / 'tray-restart/installation.json').read_bytes())
            self.assertFalse(receipt['completed'])
            self.assertTrue(receipt['scratchRemoved'])
            self.assertTrue(receipt['encryptedDisk']['keyDestroyed'])

"""Simulate the three signed launches without starting either application."""
import errno
from pathlib import Path
import struct
import unittest
from unittest.mock import patch

from legacy_reentry import ACCESS, OPEN, defaults, observe, summarize, verify


def record(mask, basename=b'config.yaml'):
    return struct.pack('=iIII', 1, mask, 0, len(basename)+1) + basename + b'\x00'


def receipt(mode='model'):
    stamp = dict(inode=11, size=17, ctimeNs=30, mtimeNs=29)
    run = dict(observer='inotify', stampBefore=stamp, stampAfter=stamp,
               opened=True, read=True, written=False, sameConfig=True, separateRuntime=True,
               reconciled=True, sharedDenied=False, requests=1, quit=0)
    result = dict(mode=mode, importConfirmed=True, separateDatabases=True, uploads=0, originalStamp=stamp,
                  before=run, released=dict(run),
                  locked=dict(run, read=False, reconciled=False, sharedDenied=True, requests=0,
                              heldThroughout=True, unchangedDatabase=True))
    if mode == 'worker':
        result.update(exclusiveFd=True, separateSourceAndPeer=True, watchExit=0, selectedWhileLocked=True,
                      sameReceiptWhileStopped=True, repeatRefusedWhileWatching=True)
    return result


class ReentryTests(unittest.TestCase):
    def test_only_watch_exhaustion_uses_desktop_evidence(self):
        with patch('legacy_reentry.ctypes.CDLL') as dll, patch('legacy_reentry.os.close') as close:
            dll.return_value.inotify_init1.return_value = 77
            dll.return_value.inotify_add_watch.return_value = -1
            with patch('legacy_reentry.ctypes.get_errno', return_value=errno.ENOSPC):
                result = {}
                with observe(Path('/synthetic/config.yaml'), result):
                    self.assertEqual(result, dict(observer='desktop', inotifyErrno=errno.ENOSPC))
            close.assert_called_once_with(77)
            with patch('legacy_reentry.ctypes.get_errno', return_value=errno.EACCES):
                with self.assertRaises(PermissionError), observe(Path('/synthetic/config.yaml'), {}):
                    self.fail('Other errors must refuse the run')

    def test_signed_desktop_requires_load_failure_and_stable_stamps(self):
        self.assertTrue(defaults('The existing configuration could not be loaded.\nDefault values have been opened'))
        self.assertFalse(defaults('The existing configuration could not be loaded.'))
        result = receipt()
        for stage in ('before', 'locked', 'released'):
            item = result[stage]
            for name in ('opened', 'written', 'read'):
                del item[name]
            item.update(observer='desktop', inotifyErrno=errno.ENOSPC)
        item = result['locked']
        item['defaultsOpened'] = False
        with self.assertRaises(AssertionError):
            verify(result, 'model')
        item['defaultsOpened'] = True
        verify(result, 'model')
        for name in ('inode', 'mtimeNs', 'ctimeNs', 'size'):
            item['stampAfter'] = dict(result['originalStamp'], **{name: 333})
            with self.assertRaises(AssertionError, msg=name):
                verify(result, 'model')

    def test_denial_is_distinct_from_no_attempt_and_from_read(self):
        ignored = record(ACCESS, b'config.yaml.old')
        self.assertFalse(summarize(ignored, b'config.yaml')['opened'])
        blocked = summarize(ignored+record(OPEN), b'config.yaml')
        self.assertTrue(blocked['opened'])
        self.assertFalse(blocked['read'])
        self.assertTrue(summarize(record(OPEN)+record(ACCESS), b'config.yaml')['read'])

    def test_changes_and_lost_events(self):
        for mask in (2, 4, 8, 64, 128, 256, 512):
            self.assertTrue(summarize(record(mask), b'config.yaml')['written'])
        for mask in (1024, 2048, 8192, 16384, 32768):
            with self.assertRaises(RuntimeError):
                summarize(record(mask, b''), b'config.yaml')

    def test_denial_requires_a_positive_control_on_each_side(self):
        verify(receipt(), 'model')
        for stage in ('before', 'locked', 'released'):
            for field in ('opened', 'read', 'written', 'sameConfig', 'separateRuntime',
                          'reconciled', 'sharedDenied'):
                result = receipt()
                result[stage][field] = not result[stage][field]
                with self.assertRaises(AssertionError, msg=(stage, field)):
                    verify(result, 'model')
        for field in ('requests', 'unchangedDatabase', 'heldThroughout'):
            result = receipt()
            result['locked'][field] = not result['locked'][field]
            with self.assertRaises(AssertionError, msg=field):
                verify(result, 'model')

    def test_worker_must_supply_its_own_guard(self):
        verify(receipt('worker'), 'worker')
        with self.assertRaises(AssertionError):
            verify(receipt(), 'worker')
        for field in ('exclusiveFd', 'separateSourceAndPeer', 'separateDatabases', 'watchExit', 'uploads',
                      'sameReceiptWhileStopped', 'repeatRefusedWhileWatching', 'selectedWhileLocked'):
            result = receipt('worker')
            result[field] = not result[field]
            with self.assertRaises(AssertionError, msg=field):
                verify(result, 'worker')


if __name__ == '__main__':
    unittest.main()

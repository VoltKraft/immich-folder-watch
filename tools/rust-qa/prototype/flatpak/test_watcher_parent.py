"""Verify ownership from the installed watcher's procfs record."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from gnome_trial import verify_parent


class WatcherParentTests(unittest.TestCase):
    @unittest.skipUnless(sys.platform == 'linux', 'requires procfs')
    def test_live_worker_and_unrelated_process(self):
        main = Path('/proc') / str(os.getpid())
        with subprocess.Popen([sys.executable, '-IB', '-c', 'import sys; sys.stdin.read()'],
                              stdin=subprocess.PIPE) as child:
            worker = Path('/proc') / str(child.pid)
            verify_parent(main, worker)
            with self.assertRaises(RuntimeError):
                verify_parent(worker, worker)
        with self.assertRaises((FileNotFoundError, ProcessLookupError)):
            verify_parent(main, worker)

    def test_missing_ambiguous_or_partial_pid(self):
        with tempfile.TemporaryDirectory() as area:
            worker = Path(area)
            for record in (b'Pid:\t12\n', b'PPid:\t123\n', b'PPid:\t12\nPPid:\t12\n'):
                with self.subTest(record=record), self.assertRaises(RuntimeError):
                    (worker / 'status').write_bytes(record)
                    verify_parent(Path('/proc/12'), worker)

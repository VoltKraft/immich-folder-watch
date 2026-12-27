"""Exercise the local disk supervisor with inert processes and a private guest slot."""
from contextlib import ExitStack
import fcntl
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import install


HERE = Path(__file__).resolve().parent
FAKE = """#!/usr/bin/python3
import json, os, signal, sys
from pathlib import Path
spec = sys.argv[sys.argv.index('-add-fd') + 1]
fd = int(spec.split(',', 1)[0].split('=', 1)[1])
pending = Path('started.tmp')
firmware, = (arg for arg in sys.argv if arg.startswith('if=pflash,unit=1,'))
pending.write_text(json.dumps([os.getpid(), os.fstat(fd).st_ino, sys.argv[sys.argv.index('-m')+1], firmware]))
pending.replace('started')
while True:
    signal.pause()
"""


def wait(predicate, seconds=4):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if predicate():
            return
        time.sleep(.02)
    raise AssertionError('The test process did not reach the expected state.')


def stop_owned(proc):
    if proc.poll() is None:
        proc.kill()
    proc.wait(timeout=4)


def supervise(directory, phase, options):
    # The mock parent and its foreground child have a private PATH, HOME and slot.
    # This path deliberately exercises startup before any QMP monitor exists.
    pid, channel, release = install.launch(directory, directory/'unused.iso', 2**30,
                                           'format=raw,file=unused', 'desktop-consumer', ('-object', 'unused'),
                                           **options)
    assert os.read(channel, 1) == b'1'
    os.close(channel)
    if phase == 'after-exec':
        os.write(release, b'1')
        os.close(release)
    # The reader treats existence as readiness for both process receipts.
    pending = directory/'child.tmp'
    pending.write_text(str(pid))
    pending.replace(directory/'child')
    while True:
        signal.pause()


class EncryptedGuardTests(unittest.TestCase):
    def test_loss_before_release_and_after_exec(self):
        for phase, option in [('before-release', []), ('after-exec', []),
                              ('after-exec', ['3072']), ('after-exec', ['4096']),
                              ('after-exec', ['3072', '--direct-firmware'])]:
            with self.subTest(phase=phase, option=option), tempfile.TemporaryDirectory() as name, ExitStack() as stack:
                work = Path(name)
                program = work/'qemu-system-x86_64'
                program.write_text(FAKE)
                program.chmod(0o700)
                env = dict(os.environ, HOME=name, PATH=name)
                proc = subprocess.Popen([sys.executable, '-B', __file__, '--parent', work, phase, *option], env=env)
                stack.callback(stop_owned, proc)
                child = work/'child'
                wait(child.exists)
                pid = int(child.read_text())
                identity = os.pidfd_open(pid)
                stack.callback(os.close, identity)
                slot = work/'.local/share/ifw-qa/server2025-x64/guest-slot.lock'
                ran = work/'started'
                if phase == 'after-exec':
                    wait(ran.exists)
                    expected_ram = option[0] + 'M' if option else '2048M'
                    cache = 'cache=none,' if '--direct-firmware' in option else ''
                    firmware = f'if=pflash,unit=1,format=qcow2,{cache}file=uefi.qcow2'
                    self.assertEqual(json.loads(ran.read_text()), [pid, slot.stat().st_ino, expected_ram, firmware])
                    with slot.open('rb') as attempt, self.assertRaises(BlockingIOError):
                        fcntl.flock(attempt, fcntl.LOCK_EX | fcntl.LOCK_NB)
                proc.kill()
                proc.wait(timeout=4)
                self.assertTrue(select.select([identity], [], [], 4)[0])
                if phase == 'after-exec':
                    with slot.open('rb') as attempt:
                        fcntl.flock(attempt, fcntl.LOCK_EX | fcntl.LOCK_NB)
                else:
                    self.assertFalse(ran.exists())
                    self.assertFalse(slot.exists())

    def test_guard_refuses_to_release_a_guest_when_its_disk_has_no_reserve(self):
        with tempfile.TemporaryDirectory() as name, ExitStack() as stack:
            work = Path(name)
            held = os.open(work, os.O_RDONLY | os.O_DIRECTORY)
            stack.callback(os.close, held)
            # Use a reserve larger than this filesystem's total capacity.
            # This exercises the real fstatvfs sample without filling a host disk.
            fs = os.fstatvfs(held)
            reserve = (fs.f_blocks+1) * fs.f_frsize
            proc = subprocess.Popen(['/usr/bin/sleep', '30'], start_new_session=True)
            stack.callback(stop_owned,proc)
            with self.assertRaisesRegex(RuntimeError,'did not confirm'):
                with install.independent_guard(work,work,proc.pid,SimpleNamespace(reserve_fd=held,reserve_bytes=reserve)):
                    self.fail('The disk reserve was already exhausted.')
            self.assertEqual(proc.wait(timeout=4), -signal.SIGTERM)
            receipt = json.loads((work/'resource-watcher-stop.json').read_text())
            self.assertEqual(receipt['reason'], 'local disk reserve')
            self.assertEqual(receipt['reserveBytes'], reserve)
            self.assertLess(receipt['freeDiskBytes'], reserve)

    @unittest.skipUnless(os.environ.get('IFW_RESERVE_TEST_TMPFS'), 'Needs a private tmpfs of at most 16 MiB.')
    def test_disk_reserve_crosses_after_confirmation(self):
        with tempfile.TemporaryDirectory() as name, ExitStack() as stack:
            work = Path(name)
            volume = Path(os.environ['IFW_RESERVE_TEST_TMPFS'])
            held = os.open(volume, os.O_RDONLY | os.O_DIRECTORY)
            stack.callback(os.close, held)
            fs = os.fstatvfs(held)
            self.assertLessEqual(fs.f_blocks*fs.f_frsize, 16*1024**2)
            reserve = fs.f_bavail*fs.f_frsize - 1024**2
            self.assertGreater(reserve, 1024**2)
            proc = subprocess.Popen(['/usr/bin/sleep', '30'], start_new_session=True)
            stack.callback(stop_owned, proc)
            with tempfile.TemporaryFile(dir=volume) as fill, install.independent_guard(
                    work, work, proc.pid, SimpleNamespace(reserve_fd=held,reserve_bytes=reserve)) as guard:
                # The main observer just waits. Only the independent guard checks free space.
                os.posix_fallocate(fill.fileno(), 0, 2*1024**2)
                self.assertEqual(proc.wait(timeout=4), -signal.SIGTERM)
                self.assertEqual(guard.wait(timeout=4), 2)
            receipt = json.loads((work/'resource-watcher-stop.json').read_text())
            self.assertEqual(receipt['reason'], 'local disk reserve')
            self.assertLess(receipt['freeDiskBytes'], reserve)

    def test_staging_budget_without_a_tmpfs_system_disk(self):
        gib = install.GIB
        with patch.object(install.bootstrap, 'available', return_value=8*gib), \
                patch.object(install.shutil, 'disk_usage', return_value=SimpleNamespace(free=4*gib)):
            install.encrypted_headroom(Path('/tmp'), gib//4)
            with self.assertRaises(RuntimeError):
                install.encrypted_headroom(Path('/tmp'),gib)
            with self.assertRaises(RuntimeError):
                install.starting_budget(Path('/tmp'))

    def test_guest_ram_is_reserved_before_staging_and_from_compressed_disk_budget(self):
        gib = install.GIB
        volume = Path('/tmp')
        with patch.object(install.shutil, 'disk_usage', return_value=SimpleNamespace(free=20*gib)), \
                patch.object(install.bootstrap, 'available') as available:
            for mib in (2048, 3072, 4096):
                with self.subTest(mib=mib):
                    available.return_value = (10*gib + mib*1024**2) - 1
                    with self.assertRaises(RuntimeError):
                        install.starting_budget(volume, mib)
                    available.return_value += 1
                    self.assertGreaterEqual(install.starting_budget(volume, mib), 9*gib)
                    staging = gib//4
                    available.return_value = int(5.55*gib) + mib*1024**2 + staging - 1
                    with self.assertRaises(RuntimeError):
                        install.encrypted_headroom(volume, staging, mib)
                    available.return_value += 1
                    install.encrypted_headroom(volume, staging, mib)
            available.return_value = 15*gib
            budgets = [install.compressed_budget(volume, mib, None, 4*gib) for mib in (2048, 3072, 4096)]
            self.assertEqual([budgets[0]-budgets[1], budgets[1]-budgets[2]], [gib, gib])
            self.assertEqual(install.compressed_budget(volume, 4096, 4*gib, 4*gib), 4*gib)
            with self.assertRaises(RuntimeError):
                install.compressed_budget(volume, 4096, None, 6*gib)


if __name__ == '__main__':
    if sys.argv[1:2] == ['--parent']:
        options = {'guest_ram_mib': int(sys.argv[4])} if len(sys.argv) > 4 else {}
        if '--direct-firmware' in sys.argv:
            options['direct_firmware'] = True
        supervise(Path(sys.argv[2]), sys.argv[3], options)
    else:
        unittest.main()

"""Exercise the reserve monitor with disposable local processes and no VM."""
from contextlib import contextmanager, ExitStack, redirect_stderr
import errno
import io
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
from unittest.mock import patch

import reserve_watch


def guest(path):
    # A lingering second process requires the monitor's final SIGKILL.
    script = 'import signal,time; signal.signal(signal.SIGTERM,signal.SIG_IGN);print("ready",flush=True);time.sleep(60)'
    child = subprocess.Popen([sys.executable,'-c',script],stdout=subprocess.PIPE,text=True)
    assert child.stdout.readline().strip() == 'ready'
    path.write_text(str(child.pid))
    child.wait()


def wait_until(check):
    end = time.monotonic() + 6
    while not check():
        if time.monotonic() >= end:
            raise TimeoutError('Disposable process did not reach its expected state.')
        time.sleep(.025)


@contextmanager
def process_group(area):
    child = area/'member'
    leader = subprocess.Popen([sys.executable,'-B',__file__,'--guest',child],start_new_session=True)
    try:
        wait_until(child.is_file)
        with ExitStack() as stack:
            handles = [os.pidfd_open(pid) for pid in (leader.pid,int(child.read_text()))]
            for fd in handles:
                stack.callback(os.close,fd)
            yield leader.pid, handles
    finally:
        try:
            os.killpg(leader.pid,signal.SIGKILL)
        except ProcessLookupError:
            pass
        leader.wait(timeout=3)


class ReserveWatchTests(unittest.TestCase):
    def test_owner_lost_while_launcher_and_guest_remain(self):
        with tempfile.TemporaryDirectory() as name, ExitStack() as stack:
            area = Path(name)
            group, fds = stack.enter_context(process_group(area))
            read, write = os.pipe()
            stack.callback(os.close,read)
            owner = subprocess.Popen([sys.executable,'-c','import time; time.sleep(60)'],pass_fds=(write,))
            os.close(write)
            report = area/'guard.json'
            guard = subprocess.Popen([sys.executable,'-IB',reserve_watch.__file__,str(group),str(fds[0]),
                                      str(read),area,report],pass_fds=(read,fds[0]))
            try:
                # The surviving member has a distinct pidfd before the real
                # lease owner disappears without closing the pipe itself.
                def member_pinned():
                    member = (area/'member').read_text()
                    for entry in Path(f'/proc/{guard.pid}/fdinfo').iterdir():
                        try:
                            info = entry.read_text()
                        except FileNotFoundError:
                            # The monitor closes transient descriptors between listing and reading.
                            continue
                        if f'Pid:\t{member}\n' in info:
                            return True
                    return False
                wait_until(member_pinned)
                owner.kill()
                owner.wait(timeout=3)
                self.assertEqual(guard.wait(timeout=7),2)
                self.assertEqual(set(select.select(fds,[],[],0)[0]),set(fds))
                self.assertEqual(json.loads(report.read_bytes())['reason'],'supervisor pipe closed')
            finally:
                owner.kill()
                owner.wait()
                guard.kill()
                guard.wait()

    def test_group_stopped_when_receipt_cannot_be_written(self):
        with tempfile.TemporaryDirectory() as name, ExitStack() as stack:
            area = Path(name)
            group, fds = stack.enter_context(process_group(area))
            read, write = os.pipe()
            stack.callback(os.close,read)
            stack.callback(os.close,write)
            fake = type('Usage',(),dict(free=100))
            with patch('shutil.disk_usage',return_value=fake), redirect_stderr(io.StringIO()):
                def no_space(*_args,**_kwargs):
                    self.assertEqual(set(select.select(fds,[],[],0)[0]),set(fds))
                    raise OSError(errno.ENOSPC,'simulated full receipt volume')
                with patch.object(Path,'write_text',new=no_space):
                    self.assertEqual(reserve_watch.guard(group,fds[0],read,area,area/'guard.json'),2)


if __name__ == '__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--guest':
        guest(Path(sys.argv[2]))
    else:
        unittest.main()

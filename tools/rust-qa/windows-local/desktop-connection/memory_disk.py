"""Disposable compressed NBD memory for the local Desktop Experience test."""
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import secrets
import select
import shutil
import stat
import subprocess
import sys
import time


GIB = 1024**3
LOGICAL = 42*GIB
MAX_CAP = 45*GIB//4
SYS = Path('/sys/fs/cgroup')


def _service(directory, logical):
    """stdin is a pipe whose only write end belongs to the calling supervisor."""
    os.umask(0o077)
    if not stat.S_ISFIFO(os.fstat(0).st_mode):
        raise RuntimeError('Missing supervisor lifetime pipe.')
    child = subprocess.Popen(['/usr/sbin/nbdkit', '--foreground', '--exit-with-parent',
                              '--threads', '1', '--unix', str(directory / 'disk.sock'),
                              'memory', str(logical), 'allocator=zstd'], stdin=subprocess.DEVNULL)
    try:
        identity = dict(pid=child.pid, cgroup=Path('/proc/self/cgroup').read_text().strip())
        temporary = directory / 'identity.tmp'
        temporary.write_text(json.dumps(identity))
        temporary.rename(directory / 'identity.json')
        while child.poll() is None:
            if select.select([0], [], [], .25)[0]:
                if os.read(0, 1):
                    raise RuntimeError('Unexpected data on the supervisor lifetime pipe.')
                return
        raise RuntimeError(f'The RAM backend exited unexpectedly ({child.returncode}).')
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(3)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()


def _kernel_values(path):
    events = dict(line.split() for line in (path/'memory.events').read_text().splitlines())
    return dict(currentBytes=int((path/'memory.current').read_text()),
                peakBytes=int((path/'memory.peak').read_text()),
                swapBytes=int((path/'memory.swap.current').read_text()),
                events={k: int(v) for k,v in events.items()})


def _failure_result(unit, env):
    # A cgroup-level OOM can remove memory.events before the next host sample.
    command = ['journalctl', '--user', '--unit', unit, '-n', '12', '--no-pager',
               '--output=json', '--output-fields=UNIT_RESULT']
    try:
        rows = subprocess.check_output(command, env=env, text=True, timeout=4).splitlines()
        return next((row['UNIT_RESULT'] for row in map(json.loads, reversed(rows))
                     if 'UNIT_RESULT' in row), None)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


class _Disk:
    def __init__(self, path, group, process, report):
        self.socket_path = path
        self.group = group
        self.process = process
        self.report = report

    def sample(self):
        if self.process.poll() is not None:
            raise RuntimeError(f'The RAM backend service ended ({self.process.returncode}).')
        record = _kernel_values(self.group)
        self.report['lastSample'] = record
        if record['events']['oom'] or record['swapBytes']:
            raise RuntimeError('The RAM backend exhausted its dedicated memory limit or used swap.')
        return record


@contextmanager
def compressed_disk(root, cap_bytes, report, *, logical_bytes=LOGICAL):
    """Own one foreground RAM backend, including service startup, failure and teardown."""
    root = Path(root).resolve(strict=True)
    if (root.stat().st_uid != os.getuid() or root.stat().st_mode & 0o077
            or subprocess.check_output(['stat','-f','-c','%T',root], text=True).strip() != 'tmpfs'):
        raise ValueError('Use a private, owned scratch directory on tmpfs.')
    if not 16*1024**2 <= cap_bytes <= MAX_CAP or not 1 <= logical_bytes <= LOGICAL:
        raise ValueError('Invalid RAM backend size or memory budget.')
    directory = root / 'compressed-ram'
    directory.mkdir(mode=0o700)
    name = 'ifw-ram-' + secrets.token_hex(12) + '.service'
    env = dict(os.environ, XDG_RUNTIME_DIR=f'/run/user/{os.getuid()}')
    manager = ['systemctl','--user','--no-ask-password']
    properties = dict(MemoryAccounting='yes', MemoryMax=str(cap_bytes), MemorySwapMax='0',
                      OOMPolicy='kill', KillMode='control-group', TasksMax='32', LimitCORE='0',
                      CoredumpFilter='0x0', RuntimeMaxSec='2400', TimeoutStopSec='5', UMask='0077')
    process = None
    group = None
    disk = None
    try:
        report.update(unit=name, logicalBytes=logical_bytes, capBytes=cap_bytes, swapMaxBytes=0,
                      allocator='zstd', nbdkitSha256=hashlib.sha256(Path('/usr/sbin/nbdkit').read_bytes()).hexdigest(),
                      nbdkitVersion=subprocess.check_output(['nbdkit','--version'],text=True).strip())
        command = ['systemd-run','--user','--quiet','--no-ask-password','--collect','--pipe','--wait',
                   '--service-type=exec','--unit',name]
        command.extend('--property='+k+'='+v for k,v in properties.items())
        command.extend([sys.executable,'-IB',str(Path(__file__).resolve()),str(directory),str(logical_bytes)])
        process = subprocess.Popen(command, env=env, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL)
        end = time.monotonic()+15
        path = directory/'disk.sock'
        identity_path = directory/'identity.json'
        while not (path.exists() and identity_path.exists()):
            if process.poll() is not None or time.monotonic() > end:
                raise RuntimeError(f'The temporary RAM backend failed to start (exit {process.poll()}).')
            time.sleep(.05)
        identity = json.loads(identity_path.read_text())
        relative = identity['cgroup'].removeprefix('0::/')
        group = SYS / relative
        backend_group = Path(f"/proc/{identity['pid']}/cgroup").read_text().strip()
        if (group.name != name or backend_group != identity['cgroup']
                or int((group/'memory.max').read_text()) != cap_bytes
                or int((group/'memory.swap.max').read_text()) != 0
                or int((group/'memory.oom.group').read_text()) != 1
                or int((group/'pids.max').read_text()) != 32
                or not stat.S_ISSOCK(path.stat().st_mode)):
            raise RuntimeError('The operating system did not apply the requested RAM backend limits.')
        report.update(cgroup=str(group), backendPid=identity['pid'], groupOomKill=True, tasksMax=32)
        disk = _Disk(path, group, process, report)
        disk.sample()
        yield disk
    finally:
        body_failed = sys.exc_info()[0] is not None
        if process is not None:
            if group is not None and group.exists():
                try:
                    report['lastSample'] = _kernel_values(group)
                except FileNotFoundError:
                    pass
            process.stdin.close()
            try:
                process.wait(10)
            except subprocess.TimeoutExpired:
                subprocess.run([*manager,'stop',name], env=env, check=True, timeout=15)
                process.wait(5)
            report['serviceExit'] = process.returncode
            if process.returncode:
                report['serviceFailure'] = _failure_result(name, env)
            end = time.monotonic()+5
            while group is not None and group.exists() and time.monotonic() < end:
                time.sleep(.05)
            if group is not None and group.exists():
                raise RuntimeError('The temporary RAM backend cgroup is still present.')
        shutil.rmtree(directory)
        report['scratchRemoved'] = not directory.exists()
        if not body_failed and process is not None and process.returncode:
            raise RuntimeError(f"The RAM backend ended with exit {process.returncode} "
                               f"({report.get('serviceFailure')}).")


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('directory',type=Path)
    parser.add_argument('logical',type=int)
    args = parser.parse_args()
    _service(args.directory, args.logical)

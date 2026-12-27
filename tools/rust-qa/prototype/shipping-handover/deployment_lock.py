"""Try a whole-file OFD write lock as the capability-free owner of a private deployment."""
import ctypes
import errno
import fcntl
import json
import os
from pathlib import Path
import platform
import sys


class LinuxFlock(ctypes.Structure):
    _fields_ = [('kind', ctypes.c_short), ('whence', ctypes.c_short), ('start', ctypes.c_longlong),
                ('length', ctypes.c_longlong), ('pid', ctypes.c_int)]


def main(held):
    assert platform.machine() == 'x86_64' and ctypes.sizeof(LinuxFlock) == 32
    status = dict(line.split(':', 1) for line in Path('/proc/self/status').read_text().splitlines())
    assert os.getuid() == os.geteuid() == 1000 and os.getgid() == os.getegid() == 1000
    assert int(status['CapEff'], 16) == int(status['CapPrm'], 16) == 0 and int(status['NoNewPrivs']) == 1
    original = os.fstat(held)
    assert original.st_uid == 1000
    receipt = {'uid': os.geteuid(), 'gid': os.getegid(), 'effectiveCaps': 0, 'permittedCaps': 0,
               'device': original.st_dev, 'inode': original.st_ino, 'mode': oct(original.st_mode & 0o777)}
    # Opening /proc/self/fd/N creates a new open file description. Only a read-only
    # descriptor for the previously authenticated deployment crosses the process boundary.
    fd = os.open(f'/proc/self/fd/{held}', os.O_RDWR | os.O_CLOEXEC)
    try:
        assert os.path.samestat(original, os.fstat(fd))
        request = bytes(LinuxFlock(kind=fcntl.F_WRLCK, whence=os.SEEK_SET))
        conflict = LinuxFlock.from_buffer_copy(fcntl.fcntl(fd, fcntl.F_OFD_GETLK, request))
        try:
            fcntl.fcntl(fd, fcntl.F_OFD_SETLK, request)
            error = None
        except OSError as exc:
            if exc.errno not in (errno.EAGAIN, errno.EACCES):
                raise
            error = exc.errno
        receipt.update(errno=error, conflictingLockType=conflict.kind,
                       conflictingOwnerPid=conflict.pid if conflict.kind != fcntl.F_UNLCK else None)
        print(json.dumps(receipt), flush=True)
        assert sys.stdin.readline() == 'release\n'
    finally:
        os.close(fd)


if __name__ == '__main__':
    main(int(sys.argv[1]))

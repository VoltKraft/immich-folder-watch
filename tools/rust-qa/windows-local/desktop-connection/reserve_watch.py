"""Stop a pinned guest process group on supervisor loss or approaching host reserves."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import select
import shutil
import signal
import sys
import time


def pin_group(group, identity, stack):
    # The supervisor starts this monitor after QMP identifies the guest. The
    # foreground launch helper and QEMU are the only processes in their session.
    handles = [identity]
    for node in Path('/proc').glob('[0-9]*'):
        pid = int(node.name)
        if pid == group:
            continue
        try:
            if os.getpgid(pid) != group:
                continue
            handle = os.pidfd_open(pid)
        except ProcessLookupError:
            continue
        stack.callback(os.close, handle)
        try:
            if os.getpgid(pid) == group:
                handles.append(handle)
        except ProcessLookupError:
            pass
    return handles


def stop_group(handles):
    pending = set(handles)
    for signum, timeout in [(signal.SIGTERM, 2), (signal.SIGKILL, 2)]:
        for fd in pending:
            try:
                signal.pidfd_send_signal(fd, signum)
            except ProcessLookupError:
                pass
        end = time.monotonic() + timeout
        while pending and (left := end-time.monotonic()) > 0:
            done, _, _ = select.select(list(pending), [], [], left)
            pending.difference_update(done)
        if not pending:
            return
    raise RuntimeError('A pinned guest process did not exit.')


def guard(group, identity, lifetime, root, evidence, disk_fd=None, reserve=None, ready=None):
    with ExitStack() as stack:
        handles = [identity] if disk_fd is not None else pin_group(group, identity, stack)
        reason = None
        values = {}
        while reason is None:
            events, _, _ = select.select([identity, lifetime], [], [], .2)
            if lifetime in events:
                reason = 'supervisor pipe closed'
            elif identity in events:
                reason = 'launch helper exited'
            else:
                try:
                    memory = next(int(line.split()[1])*1024 for line in Path('/proc/meminfo').read_text().splitlines()
                                  if line.startswith('MemAvailable:'))
                    free = shutil.disk_usage(root).free
                    available_disk = None
                    if disk_fd is not None:
                        fs = os.fstatvfs(disk_fd)
                        available_disk = fs.f_bavail * fs.f_frsize
                except (OSError, ValueError, StopIteration) as error:
                    reason = 'could not sample resource reserve'
                    values = dict(error=str(error))
                    continue
                if available_disk is not None and available_disk < reserve:
                    reason = 'local disk reserve'
                    values = dict(freeDiskBytes=available_disk, reserveBytes=reserve)
                elif memory < 4.8*1024**3 or free < 3.45*1024**3:
                    reason = 'host resource reserve'
                    values = dict(availableHostBytes=memory, freeTmpfsBytes=free)
                elif ready is not None:
                    os.write(ready, b'1')
                    os.close(ready)
                    ready = None
        ended, _, _ = select.select(handles, [], [], 0)
        if len(ended) == len(handles):
            return 0
        # Signal every pinned member before attempting to record on a filesystem
        # that could itself be out of space. pidfds remain safe across PID reuse.
        stop_group(handles)
        try:
            evidence.write_text(json.dumps(dict(reason=reason, observedAt=time.time(), **values),indent=2)+'\n')
        except OSError as exc:
            print(f'The guest group was stopped. Its receipt could not be written: {exc}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    group, identity, lifetime = map(int, sys.argv[1:4])
    sys.exit(guard(group, identity, lifetime, *map(Path,sys.argv[4:6]), *map(int,sys.argv[6:])))

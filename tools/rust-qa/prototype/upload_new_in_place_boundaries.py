"""Linux kernel observation boundaries for an ordinary uploadNew worker in the private test container."""
from contextlib import contextmanager
import ctypes
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import signal
import subprocess
import threading
import time

from upload_new_final_inventory import configure, digest, flow, mappings


def registration(pid, directory):
    identity = directory.stat()
    device = os.major(identity.st_dev) << 20 | os.minor(identity.st_dev)
    try:
        for fd in (Path('/proc') / str(pid) / 'fdinfo').iterdir():
            try:
                lines = fd.read_text().splitlines()
            except FileNotFoundError:
                continue
            for line in lines:
                if line.startswith('inotify wd:'):
                    fields = dict(item.split(':', 1) for item in line.split()[1:])
                    if (int(fields['ino'], 16), int(fields['sdev'], 16)) == (identity.st_ino, device):
                        return dict(pid=int(pid), inode=identity.st_ino, kernelDevice=device, mask=fields['mask'])
    except FileNotFoundError:
        pass
    return None


def wait_registered(process, directory):
    deadline = time.monotonic() + 10
    while not registration(process.pid, directory):
        assert process.poll() is None and time.monotonic() < deadline, directory
        time.sleep(.001)


@contextmanager
def stopped(pid):
    os.kill(pid, signal.SIGSTOP)
    child, status = os.waitpid(pid, os.WUNTRACED)
    assert child == pid and os.WIFSTOPPED(status) and os.WSTOPSIG(status) == signal.SIGSTOP
    try:
        yield
    finally:
        os.kill(pid, signal.SIGCONT)


def edit(writer, original):
    assert writer.write(b'BBBB') == 4
    os.utime(writer.fileno(), ns=(original.st_atime_ns, original.st_mtime_ns))


def check_restart(args, env, root, peer, before, name):
    with flow['monitoring'](args, env) as (proc, reports):
        flow['wait_report'](reports, lambda r: r['unchanged'] >= 1 and not r['pending'])
        assert flow['stop'](proc) == 0
    assert peer.receipts[before:] == [(201, b'BBBB')]
    assert mappings(root) == [(name, digest(b'BBBB'), 0, 0)]


def queued_stop(worker, root, peer):
    before = len(peer.receipts)
    args, env, roots = configure(worker, root, peer, 1)
    photo = roots[0] / 'before.jpg'
    photo.write_bytes(b'AAAA')
    original = photo.stat()
    with flow['monitoring'](args, env) as (proc, reports):
        settled = flow['wait_report'](reports, lambda r: r['unchanged'] == 1 and not r['pending'])
        assert settled['nativeWatchSources'] == 1
        with stopped(proc.pid):
            with photo.open('r+b', buffering=0) as writer:
                edit(writer, original)
            proc.stdin.write('stop\n')
            proc.stdin.flush()
        assert proc.wait(timeout=12) == 0
    assert not peer.receipts[before:] and not mappings(root)
    with flow['monitoring'](args, env) as (proc, reports):
        flow['wait_report'](reports, lambda r: r['uploaded'] == 1 and not r['failed'])
        assert flow['stop'](proc) == 0
    check_restart(args, env, root, peer, before, photo.name)
    return dict(stopQueuedWhileAllThreadsStopped=True, uploadsBeforeStop=0, uploadsAcrossTwoRestarts=1)


@contextmanager
def observe_first_open(photo):
    libc = ctypes.CDLL(None, use_errno=True)
    fd = libc.inotify_init1(os.O_NONBLOCK | os.O_CLOEXEC)
    if fd < 0:
        raise OSError(ctypes.get_errno(), 'cannot create independent IN_OPEN observer')
    try:
        if libc.inotify_add_watch(fd, os.fsencode(photo), 0x20) < 0:
            raise OSError(ctypes.get_errno(), 'cannot watch the late file for IN_OPEN')
        def opened():
            try:
                return bool(os.read(fd, 4096))
            except BlockingIOError:
                return False
        yield opened
    finally:
        os.close(fd)


def early_inventory(worker, root, peer):
    before = len(peer.receipts)
    args, env, roots = configure(worker, root, peer, 2)
    seed = roots[0] / 'seed.jpg'
    seed.write_bytes(b'AAAA')
    for index in range(6000):
        os.link(seed, roots[0] / f'f{index}.jpg')
    photo = roots[1] / 'late.jpg'
    photo.write_bytes(b'AAAA')
    original = photo.stat()
    # Open our writer before installing the independent open observer.
    with photo.open('r+b', buffering=0) as writer, observe_first_open(photo) as opened:
        with flow['monitoring'](args, env) as (proc, reports):
            wait_registered(proc, roots[1])
            with stopped(proc.pid):
                assert not opened(), 'worker already opened the second source file'
                edit(writer, original)
            flow['wait_report'](reports, lambda r: r['uploaded'] == 1 and not r['failed'])
            assert flow['stop'](proc) == 0
    check_restart(args, env, root, peer, before, photo.name)
    return dict(nativeSourceRegistered=True, openedBeforeEdit=False, precedingBaselineFiles=6001,
                lateEditUploadsAcrossRestart=1)


def changed_parent(worker, root, peer):
    before = len(peer.receipts)
    args, env, roots = configure(worker, root, peer, 1)
    described = subprocess.run([*args, 'describe'], env=env, capture_output=True, check=True)
    draft = json.loads(described.stdout)
    draft['apiKey'] = flow['flow']['KEY']
    draft['sources'][0]['includeSubdirectories'] = True
    subprocess.run([*args, 'save'], env=env, input=json.dumps(draft), text=True, capture_output=True, check=True)
    parent, staged = roots[0] / 'album', root / 'outside-new'
    parent.mkdir()
    staged.mkdir()
    photo = parent / 'photo.jpg'
    photo.write_bytes(b'AAAA')
    os.link(photo, staged / photo.name)
    original = photo.stat()
    with flow['monitoring'](args, env) as (proc, reports):
        first = flow['wait_report'](reports, lambda r: r['unchanged'] == 1 and not r['pending'])
        wait_registered(proc, parent)
        parent.rename(root / 'outside-old')
        staged.rename(parent)
        wait_registered(proc, parent)
        ready = flow['wait_report'](reports, lambda r: r['unchanged'] == 1 and not r['pending'] and
                                   r.get('nativeWatchRegistrations', 0) > first['nativeWatchRegistrations'])
        assert not ready['failed'] and not peer.receipts[before:] and os.path.samestat(original, photo.stat())
        with photo.open('r+b', buffering=0) as writer:
            edit(writer, original)
        flow['wait_report'](reports, lambda r: r['uploaded'] == 1 and not r['failed'])
        assert flow['stop'](proc) == 0
    check_restart(args, env, root, peer, before, 'album/photo.jpg')
    return dict(sameFileInReplacementParent=True, parentOnlyUploads=0, subsequentEditUploadsAcrossRestart=1)


def run(worker, root):
    root.mkdir()
    result = {}
    with ThreadingHTTPServer(('127.0.0.1', 0), flow['UploadPeer']) as peer:
        peer.receipts, peer.reject = [], threading.Event()
        server = threading.Thread(target=peer.serve_forever)
        server.start()
        try:
            for name, trial in [('stop1', queued_stop), ('stop2', queued_stop), ('stop3', queued_stop),
                                ('earlyInventory', early_inventory), ('changedParent', changed_parent)]:
                case = root / name
                case.mkdir()
                result[name] = trial(worker, case, peer)
        finally:
            peer.shutdown()
            server.join()
    return result

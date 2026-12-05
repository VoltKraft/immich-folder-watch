"""Insert a physical alias or an ordinary copy while a live mixed-mode deletion is being checked."""
import argparse
from contextlib import ExitStack
import ctypes
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import select
import signal
import subprocess
import sys
import tempfile
import threading

import mixed_mode_delete as mixed


def access_watch(path):
    libc = ctypes.CDLL(None, use_errno=True)
    fd = libc.inotify_init1(os.O_CLOEXEC | os.O_NONBLOCK)
    if fd < 0:
        raise OSError(ctypes.get_errno(), 'inotify_init1')
    if libc.inotify_add_watch(fd, os.fsencode(path), 1) < 0:  # IN_ACCESS
        os.close(fd)
        raise OSError(ctypes.get_errno(), 'inotify_add_watch')
    return fd


def trial(worker, area, peer, case):
    profile = area / 'profile'
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy')}
    env['NO_PROXY'] = '127.0.0.1'
    argv = [str(worker), '--profile', str(profile)]

    def call(command, draft=None):
        output = subprocess.run([*argv, command], input=json.dumps(draft) if draft else None,
                                capture_output=True, text=True, timeout=60, env=env, check=True)
        return json.loads(output.stdout)

    draft = mixed.settings(call('describe'), area, peer)
    # Inspect the empty uploadAll folder before the uploadNew baseline file.
    draft['sources'][1:] = reversed(draft['sources'][1:])
    for source in draft['sources']:
        source['includeSubdirectories'] = True
    call('save', draft)
    peer.albums[mixed.OTHER_ALBUM] = 'Unconfigured membership'
    mirror = area / mixed.MIRROR
    target = mirror / mixed.FILENAME
    inbox = area / mixed.ALL
    late = inbox / 'late.jpg'
    if case == 'directory-bind':
        # A named sync album watches its flat root. Once the target is gone,
        # the same empty directory is reachable under a second selected name.
        del peer.assets[mixed.NEIGHBOR]
        authority = mirror
        alias = inbox / 'empty-folder'
        alias.mkdir()
    else:
        original = b'A' * (32 << 20)
        peer.assets[mixed.TARGET]['bytes'] = original
        baseline = area / mixed.NEW / 'independent.jpg'
        baseline.write_bytes(b'B' * len(original))
        prepared = area / 'incoming.jpg'
        prepared.write_bytes(original)

    evidence = {'case': case, 'workerSha256': hashlib.file_digest(worker.open('rb'), 'sha256').hexdigest()}
    with ExitStack() as stack:
        proc, reports = stack.enter_context(mixed.album.watch['monitoring'](argv, env))
        wait = lambda pred: mixed.album.watch['wait_report'](reports, pred, timeout=90)
        wait(lambda r: target.is_file() and len(mixed.rows(profile)) == len(peer.assets) and not (r['failed'] or r['pending']))
        start = len(peer.pages)
        wait(lambda r: peer.pages[start:].count((mixed.album.ALBUM, 1)) >= 3 and not r['failed'])
        before = mixed.rows(profile)
        if case == 'directory-bind':
            mounted = []
            def detach():
                if mounted:
                    subprocess.run(['umount', alias], check=True)
                    mounted.clear()
            stack.callback(detach)
            def change():
                subprocess.run(['mount', '--bind', authority, alias], check=True)
                mounted.append(True)
                assert alias.samefile(authority)
                evidence['sharedDirectoryInode'] = alias.stat().st_ino
        else:
            completion, failure = threading.Event(), []
            def observe(fd):
                try:
                    assert select.select([fd], [], [], 30)[0], 'no access to the equal-size inbox original'
                    os.read(fd, 4096)
                    os.kill(proc.pid, signal.SIGSTOP)
                    try:
                        # The target mapping must still be synchronized during the expensive byte read.
                        assert mixed.rows(profile) == before and not peer.mutations
                        prepared.rename(late)
                    finally:
                        os.kill(proc.pid, signal.SIGCONT)
                except BaseException as e:
                    failure.append(e)
                finally:
                    os.close(fd)
                    completion.set()
            def change():
                fd = access_watch(baseline)
                thread = threading.Thread(target=observe, args=(fd,), daemon=True)
                thread.start()
            peer.defer_uploads = True
        peer.replace_at_membership = change
        target.unlink()
        start = len(peer.pages)
        wait(lambda r: peer.replace_at_membership is None and r['failed'] and
             peer.pages[start:].count((mixed.album.ALBUM, 1)) >= 4)
        if case == 'directory-bind':
            assert mounted and alias.samefile(authority)
        else:
            assert completion.wait(35) and not failure, failure
            assert late.read_bytes() == original
            wait(lambda r: r['failed'] and peer.deferred_uploads > 0)
            evidence['copyBytes'] = late.stat().st_size
        assert mixed.rows(profile) == before and not peer.assets[mixed.TARGET]['trashed'] and not peer.mutations
        evidence['mutationsWhileConflictPresent'] = []
        if case == 'directory-bind':
            detach()
        else:
            late.unlink()
            peer.defer_uploads = False
        wait(lambda r: peer.assets[mixed.TARGET]['trashed'] and not r['failed'])
        mixed.mapping_change(before, mixed.rows(profile), True)
        assert peer.mutations == [mixed.TRASH]
        evidence['mutationsAfterRemoval'] = peer.mutations[:]
        assert mixed.album.watch['stop'](proc) == 0
    return evidence


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('worker', type=Path)
    parser.add_argument('case', choices=('directory-bind', 'copy-during-hash'))
    parser.add_argument('--parent-mount-namespace', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.case == 'directory-bind':
        # The harness creates test mounts only in a private mount namespace.
        namespace = os.readlink('/proc/self/ns/mnt')
        if args.parent_mount_namespace is None:
            subprocess.run(['unshare', '--user', '--map-root-user', '--mount', '--propagation', 'private',
                            '--net', sys.executable, '-B', __file__, *sys.argv[1:],
                            '--parent-mount-namespace', namespace], check=True)
            raise SystemExit(0)
        assert namespace != args.parent_mount_namespace
        subprocess.run(['ip', 'link', 'set', 'lo', 'up'], check=True)
    with tempfile.TemporaryDirectory() as work, ThreadingHTTPServer(('127.0.0.1', 0), mixed.Peer) as peer:
        mixed.initialize(peer)
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            print(json.dumps(trial(args.worker.resolve(strict=True), Path(work), peer, args.case), indent=2))
        finally:
            peer.shutdown()
            thread.join()

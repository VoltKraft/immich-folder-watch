"""Exercise the host upgrade command against two actual deployments in the disposable installation."""
import fcntl
import os
from pathlib import Path
import shutil
import subprocess

import gi
gi.require_version('OSTree', '1.0')
from gi.repository import Gio, OSTree

from deployment_lock import LinuxFlock
from deployment_switch import REF, REMOTE, REPO, blocked_launch, identity
from flatpak_fixture import setup_command
from observe_apphost import output
from run import sha
from session import wait_for


COMMAND = ['unshare', '--user', '--map-user=1000', '--map-group=1000', 'setpriv', '--no-new-privs',
           '/upgrade', '/candidate.flatpak']
ORIGIN_COMMAND = [*COMMAND[:-1], '--from-origin']


def install_signed_original(commit):
    setup_command(['ostree', f'--repo={REPO}', 'init', '--mode=archive'])
    setup_command(['flatpak', 'build-import-bundle', '--no-update-summary', str(REPO), '/original.flatpak'])
    assert output(['ostree', f'--repo={REPO}', 'rev-parse', REF]) == commit
    meta = REPO / 'objects' / commit[:2] / (commit[2:] + '.commitmeta')
    shutil.copyfile('/original.commitmeta', meta)
    for suffix in ('', '.sig'):
        shutil.copyfile('/shipping-summary' + suffix, REPO / ('summary' + suffix))
    setup_command(['flatpak', '--user', 'remote-add', '--gpg-import=/public-key.asc', REMOTE, REPO.as_uri()])
    setup_command(['flatpak', '--user', 'install', '--noninteractive', '--no-deps', '--no-related', REMOTE, REF])


def refuse_unsigned(result):
    repo = Path(os.environ['FLATPAK_USER_DIR']) / 'repo'
    assert repo == Path('/tmp/home/.local/share/flatpak/repo')
    def policy():
        return {key: output(['ostree', f'--repo={repo}', 'config', 'get', f'remote "{REMOTE}".{key}'])
                for key in ('gpg-verify', 'gpg-verify-summary')}
    before, initial = deployment(), policy()
    trust = repo / (REMOTE + '.trustedkeys.gpg')
    original_key = sha(trust)
    assert initial == {'gpg-verify': 'true', 'gpg-verify-summary': 'true'}
    process = subprocess.run(COMMAND, capture_output=True, text=True, timeout=40)
    assert process.returncode != 0 and 'GPG verification enabled, but no signatures found' in process.stderr, process.stderr
    assert deployment() == before and sha(trust) == original_key and policy() == initial
    result['signatureRefusal'] = dict(exit=process.returncode, error=process.stderr.strip(), deployment=before,
                                      signingPolicy=initial, keyringSha256=original_key)


def deployment():
    def field(name):
        return output(['flatpak', '--user', 'info', '--show-' + name, REF])
    return {name: field(name) for name in ('commit', 'location', 'origin')}


def installer_fds(pid, marker, from_origin, new_commit):
    task = Path('/proc') / str(pid) / 'task' / str(pid)
    for child in (task / 'children').read_text().split():
        proc = Path('/proc') / child
        try:
            argv = (proc / 'cmdline').read_bytes().split(b'\0')
            required_args = ([b'update', b'--user', b'--noninteractive', b'--no-related', b'--no-deps',
                              ('--commit=' + new_commit).encode(), REF.encode()] if from_origin else [b'--or-update'])
            if argv[0] != b'/usr/bin/flatpak' or not all(arg in argv for arg in required_args):
                continue
            status = dict(line.split(':', 1) for line in (proc / 'status').read_text().splitlines())
            assert int(status['CapEff'], 16) == int(status['CapPrm'], 16) == 0
            assert int(status['NoNewPrivs']) == 1
            uid_map = (proc / 'uid_map').read_text().split()
            assert uid_map == ['1000', '0', '1']
            receipt = dict(pid=int(child), uidMap=uid_map, effectiveCaps=0, permittedCaps=0, noNewPrivs=True,
                           argv=[os.fsdecode(arg) for arg in argv if arg])
            fd_dir = proc / 'fd'
            try:
                predecessor_fd = next(fd for fd in fd_dir.iterdir() if os.path.samefile(fd, marker))
                receipt['predecessorFd'] = int(predecessor_fd.name)
                if not from_origin:
                    bundle_arg = next(arg for arg in argv if arg.startswith(b'/proc/self/fd/'))
                    with (fd_dir / os.fsdecode(bundle_arg.split(b'/')[-1])).open('rb') as bundle:
                        seals = fcntl.fcntl(bundle, fcntl.F_GET_SEALS)
                    required = fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL
                    assert seals & required == required
                    receipt['bundleSeals'] = seals
            except PermissionError:
                receipt['descriptors'] = 'access denied by procfs'
            return receipt
        except FileNotFoundError:
            continue
    return None


def refuse_while_running(result, expected, *, from_origin=False):
    before = deployment()
    assert before['commit'] == expected
    process = subprocess.run(ORIGIN_COMMAND if from_origin else COMMAND, capture_output=True, text=True, timeout=30)
    assert process.returncode != 0 and 'Close the shipping Flatpak' in process.stderr, (process.returncode, process.stderr)
    assert deployment() == before
    result['refusedWhileRunning'] = dict(exit=process.returncode, error=process.stderr.strip(), deployment=before)


def upgrade(marker, result, old_commit, new_commit, *, from_origin=False):
    directory = Path(os.environ['FLATPAK_USER_DIR'])
    assert directory == Path('/tmp/home/.local/share/flatpak')
    before = deployment()
    assert before['commit'] == old_commit and os.path.samefile(Path(before['location']) / 'files/.ref', marker)
    # Hold the OSTree maintenance lock to leave the real installer pending while two sessions launch.
    # F_OFD_GETLK observes the product's lock without ever acquiring a lock for the observer.
    repo = OSTree.Repo.new(Gio.File.new_for_path(str(directory / 'repo')))
    assert repo.open(None)
    probe = bytes(LinuxFlock(kind=fcntl.F_RDLCK, whence=os.SEEK_SET))
    def exclusive():
        lock = LinuxFlock.from_buffer_copy(fcntl.fcntl(marker, fcntl.F_OFD_GETLK, probe))
        return lock.kind == fcntl.F_WRLCK

    assert not exclusive() and repo.lock_push(OSTree.RepoLockType.EXCLUSIVE, None)
    command = ORIGIN_COMMAND if from_origin else COMMAND
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
        def guarded():
            if process.poll() is not None:
                raise RuntimeError(f'Updater stopped before holding predecessor: {process.communicate()}')
            return exclusive()

        try:
            wait_for(guarded, 25, 'No exclusive predecessor lock while the upgrade was pending')
            result['installer'] = wait_for(lambda: installer_fds(process.pid, marker, from_origin, new_commit), 10,
                                           'The system Flatpak installer did not start')
            assert (directory / REF / 'active').resolve(strict=True).name == old_commit
            alternate = Path('/tmp/other-login-runtime')
            alternate.mkdir(mode=0o700)
            run = ['flatpak', 'run', '--user', REF]
            other = ['env', 'XDG_RUNTIME_DIR=' + str(alternate), 'dbus-run-session', '--', *run]
            exits = [blocked_launch(cmd, 'guarded-start-' + session + '.log') for session, cmd in
                     [('original', run), ('separate', other)]]
            assert guarded()
            result['lateStarts'] = dict(exit=exits, predecessor=identity(marker), alternateRuntime=str(alternate))
        finally:
            assert repo.lock_pop(OSTree.RepoLockType.EXCLUSIVE, None)
            stdout, stderr = process.communicate(timeout=45)
    assert process.returncode == 0, (stdout, stderr)
    after = deployment()
    assert after['commit'] == new_commit and after['origin'] == before['origin']
    assert not exclusive()
    result['hostTransaction'] = dict(before=before, after=after, stdout=stdout.strip(), stderr=stderr.strip())
    active_marker = Path(after['location']) / 'files/.ref'
    with active_marker.open('rb') as current:
        assert repo.lock_push(OSTree.RepoLockType.EXCLUSIVE, None)
        try:
            retry = subprocess.run(command, capture_output=True, text=True, timeout=25)
        finally:
            assert repo.lock_pop(OSTree.RepoLockType.EXCLUSIVE, None)
        assert retry.returncode == 0, (retry.stdout, retry.stderr)
        assert retry.stdout.strip() == f'Already installed and verified {REF} at {new_commit} for the current user.'
        assert deployment() == after and os.path.samefile(current.fileno(), active_marker)
        result['retry'] = dict(exit=retry.returncode, stdout=retry.stdout.strip(), marker=identity(current.fileno()),
                               exclusiveRepositoryLockDuringRetry=True)

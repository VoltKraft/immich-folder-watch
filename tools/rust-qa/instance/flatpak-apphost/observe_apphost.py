"""Observe one original executable inode in an isolated Flatpak user installation."""

from contextlib import ExitStack
import errno
import hashlib
import json
import os
from pathlib import Path
import platform
import select
import stat
import subprocess
import sys

sys.path[:0] = ['/app', '/driver', '/portal-fixture']
from gi.repository import Gio, GLib
from flatpak_fixture import LAUNCH_BUS, prepare_runtime, setup_command, start_launch_bus
from observe import quit_footer, window, witness
from run import APP, COMMITS, KEY, SIGNATURES, namespaces, native_elf_machine, require, save, sha
from session import check_alive, checked_start, private_session, wait_for

OUT = Path('/qa')
USER_INSTALL = Path('/tmp/home/.local/share/flatpak')
FLAGS = os.O_WRONLY | os.O_NOFOLLOW | os.O_CLOEXEC
HOST = 'immich-folder-watch'


def output(argv):
    return subprocess.check_output(argv, text=True, timeout=20).strip()


def signed_deployment(ref, pins, report):
    require(output(['flatpak', '--user', 'info', '--show-commit', ref]) == pins['ostree'], 'Unexpected deployed release')
    base = USER_INSTALL / ref / pins['ostree']
    require(Path(output(['flatpak', '--user', 'info', '--show-location', ref])) == base
            and base.resolve(strict=True) == base, 'Unexpected deployment path')
    stored = USER_INSTALL / 'repo' / 'objects' / pins['ostree'][:2] / (pins['ostree'][2:] + '.commit')
    require(sha(stored) == pins['ostree'], 'Installed OSTree commit differs')
    signature = GLib.Variant.new_from_bytes(GLib.VariantType.new('a{sv}'), GLib.Bytes.new(Path('/original.commitmeta').read_bytes()), False)
    signed, = signature.unpack()['ostree.gpgsigs']
    (OUT / 'commit.sig').write_bytes(bytes(signed))
    setup_command(['gpg', '--batch', '--dearmor', '--output', '/tmp/signing.gpg', '/public-key.asc'])
    result = output(['gpgv', '--keyring', '/tmp/signing.gpg', '--status-fd=1', str(OUT / 'commit.sig'), str(stored)])
    (OUT / 'signature.log').write_text(result + '\n')
    signers = [line.split() for line in result.splitlines() if line.startswith('[GNUPG:] VALIDSIG ')]
    require(len(signers) == 1 and len(signers[0]) == 12 and signers[0][2] == signers[0][-1] == KEY, 'Unexpected release signer')
    files = base / 'files'
    rel = Path('lib') / HOST / HOST
    exe = files / rel
    require(exe.resolve(strict=True) == exe and os.readlink(files / 'bin' / HOST) == '/app/' + str(rel),
            'The ordinary command must refer to the expected native executable')
    original = subprocess.check_output(['ostree', '--repo=' + str(USER_INSTALL / 'repo'), 'cat', pins['ostree'], '/files/' + str(rel)])
    report['apphost'] = hashlib.sha256(original).hexdigest()
    require(sha(exe) == report['apphost'], 'Installed executable differs from the signed file')
    report['apphostElfMachine'] = native_elf_machine(exe, pins['architecture'])
    return exe


def node(s):
    return (s.st_dev, s.st_ino)


def write_open(path):
    try:
        return os.open(path, FLAGS), None
    except OSError as error:
        return None, error.errno


def launch(display, command, tag, pins, report, subject, *, while_running=None, may_refuse=False):
    log = OUT / (tag + '.log')
    with ExitStack() as stack:
        child = checked_start(stack, command, log)
        def outcome():
            if child.poll() is not None:
                return 'refused', child.returncode
            xid = display.visible()
            return ('window', xid) if xid else None
        kind, value = wait_for(outcome, 25, 'No terminal result or editor window')
        result = dict(command=command, kind=kind)
        if kind == 'refused':
            require(may_refuse and value != 0, f'Unexpected early exit in {tag}: {value}')
            busy = f'bwrap: execvp {HOST}: {os.strerror(errno.ETXTBSY)}'
            result.update(exit=value, textBusyFromLauncher=busy in log.read_text().splitlines())
        else:
            original = witness(child, window(display, value), pins, report, OUT, tag)
            pid = original['gui']['pid']
            require(node(subject.stat()) == node(Path(f'/proc/{pid}/exe').stat()), 'The running apphost has a different inode')
            result['observed'] = original
            poll = select.poll()
            handle = os.pidfd_open(pid)
            stack.callback(os.close, handle)
            poll.register(handle, select.POLLIN)
            if while_running:
                while_running()
                check_alive(child, log)
            quit_footer(display, value)
            result['exit'] = child.wait(timeout=16)
            require(result['exit'] == 0 and poll.poll(1000), 'Original apphost did not quit normally')
    wait_for(lambda: not output(['flatpak', 'ps', '--columns=application']), 5, 'A Flatpak instance survived')
    return result


def observe(display, exe, pins, report):
    st = exe.stat()
    report['file'] = dict(device=st.st_dev, inode=st.st_ino, links=st.st_nlink, mode=oct(stat.S_IMODE(st.st_mode)),
                          uid=st.st_uid, gid=st.st_gid, filesystem=output(['stat', '-f', '-c', '%T', str(exe)]))
    profile = Path.home() / '.var/app' / APP / 'config'
    alt = profile / 'r'
    alt.mkdir(mode=0o700, parents=True)
    config = profile / HOST / 'config.yaml'
    require(not config.exists(), 'The synthetic account must be unconfigured')
    base = ['flatpak', 'run', '--user', '--arch=' + pins['architecture'], '--branch=master']
    commands = [base + [APP], base + ['--env=XDG_RUNTIME_DIR=' + str(alt), APP]]
    def probe_running():
        fd, status = write_open(exe)
        if fd is not None:
            os.close(fd)
        report['openWhileRunningErrno'] = status
    report['runningFirst'] = launch(display, commands[0], 'running-first', pins, report, exe, while_running=probe_running)
    guard, status = write_open(exe)
    report['openAfterQuitErrno'] = status
    current = False
    if guard is not None:
        try:
            require(node(os.fstat(guard)) == node(st), 'Write-open returned a different inode')
            trials = [launch(display, cmd, f'held-{i}', pins, report, exe, may_refuse=True) for i, cmd in enumerate(commands)]
            report['heldLaunches'] = trials
            current = all(r['kind'] == 'refused' and r['textBusyFromLauncher'] for r in trials)
            if current:
                # Compare the kernel errno on this same path with the Flatpak launcher's diagnostic.
                try:
                    child = subprocess.Popen([str(exe)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                             stderr=subprocess.DEVNULL)
                except OSError as error:
                    report['directExecErrno'] = error.errno
                else:
                    child.terminate()
                    child.wait(timeout=8)
                    report['directExecErrno'] = None
                current = report['directExecErrno'] == errno.ETXTBSY
        finally:
            os.close(guard)
    reopened = [launch(display, cmd, f'released-{i}', pins, report, exe) for i, cmd in enumerate(commands)]
    report['afterRelease'] = reopened
    a, b = [r['observed'] for r in reopened]
    require(a['directoryIdentity']['XDG_CONFIG_HOME'] == b['directoryIdentity']['XDG_CONFIG_HOME']
            and a['directoryIdentity']['XDG_RUNTIME_DIR'] != b['directoryIdentity']['XDG_RUNTIME_DIR']
            and b['paths']['XDG_RUNTIME_DIR'] == str(alt), 'Controls need the same settings and different launch directories')
    report['finalSha256'] = sha(exe)
    require(not config.exists() and node(exe.stat()) == node(st) and report['finalSha256'] == report['apphost'],
            'The release identity, bytes or synthetic settings changed')
    report['outcome'] = ('ordinary-apphost-excluded' if current and report['openWhileRunningErrno'] == errno.ETXTBSY
                         else 'ordinary-apphost-exclusion-unproven')


def main():
    pins = json.loads((OUT / 'inputs.json').read_bytes())
    report = dict(qualified=False, inputs=sha(OUT / 'inputs.json'), namespaces=namespaces(),
                  kernel=platform.release(), uid=os.getuid(), capabilities=next(line.split()[1] for line in
                  Path('/proc/self/status').read_text().splitlines() if line.startswith('CapEff:')))
    try:
        arch = platform.machine()
        require(arch == pins['architecture'] and COMMITS[arch] == pins['ostree'] and pins['kernel'] == platform.release()
                and os.getuid() == 0 and Path.home() == Path('/tmp/home') and not Path.home().exists()
                and os.environ['FLATPAK_USER_DIR'] == str(USER_INSTALL) and not Path('/var/lib/flatpak').exists()
                and all(v != pins['outerNamespaces'][k] for k, v in report['namespaces'].items())
                and not Path('/proc/net/route').read_text().splitlines()[1:], 'Private offline namespaces required')
        require(sha(Path('/original.flatpak')) == pins['bundle']['sha256'] and sha(Path('/public-key.asc')) == pins['key']
                and sha(Path('/original.commitmeta')) == SIGNATURES[arch], 'Mounted release inputs changed')
        os.umask(0o077)
        Path.home().mkdir()
        Path('/run/user/0').chmod(0o700)
        prepare_runtime(pins['platform']['commit'])
        gl = Path('/tmp/private-flatpak-system') / pins['glRef'] / pins['glCommit']
        require(sha(gl / 'metadata') == pins['glMetadata'], 'Graphics deployment metadata differs')
        (gl.parent / 'active').symlink_to(gl.name)
        with ExitStack() as stack:
            display, report['xserver'] = private_session(stack)
            report['launchBus'] = start_launch_bus(stack, Gio.bus_get_sync(Gio.BusType.SESSION))
            os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = LAUNCH_BUS
            setup_command(['flatpak', '--user', 'install', '--noninteractive', '--no-deps', '--no-related', '--bundle', '/original.flatpak'])
            ref = f'app/{APP}/{arch}/master'
            try:
                exe = signed_deployment(ref, pins, report)
                observe(display, exe, pins, report)
            finally:
                setup_command(['flatpak', '--user', 'uninstall', '--noninteractive', ref])
                report['removed'] = not output(['flatpak', '--user', 'list', '--app', '--columns=ref'])
                require(report['removed'], 'Synthetic application ref remains')
        report['qualified'] = report['outcome'] == 'ordinary-apphost-excluded'
    except Exception as error:
        report['error'] = str(error)
        raise
    finally:
        save(OUT / 'result.json', report)


if __name__ == '__main__':
    main()

"""Run the disposable GNOME desktop with its own volatile systemd journal."""
import os
from pathlib import Path
import subprocess
import sys
import time
import uuid


HERE = Path(__file__).resolve().parent
NAMESPACES = ('mnt', 'pid', 'user', 'ipc', 'net', 'cgroup')
XDG_DIRS = ('HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_STATE_HOME', 'XDG_RUNTIME_DIR')


def wrap(command, work, output):
    work, output = work.resolve(strict=True), output.resolve(strict=True)
    if command[0] != 'dbus-run-session' or not work.is_dir() or not output.is_dir():
        raise ValueError('Expected the private GNOME session, work and output directories')
    args = ['bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--clearenv',
            '--uid', str(os.getuid()), '--gid', str(os.getgid()), '--ro-bind', '/usr', '/usr', '--dev', '/dev', '--proc', '/proc',
            '--tmpfs', '/tmp', '--tmpfs', '/etc', '--tmpfs', '/run', '--tmpfs', '/var',
            '--ro-bind', str(HERE.parent), str(HERE.parent)]
    for name in ('bin', 'sbin', 'lib', 'lib64'):
        path = Path('/') / name
        if path.is_symlink():
            args += ['--symlink', os.readlink(path), str(path)]
        elif path.is_dir():
            args += ['--ro-bind', str(path), str(path)]
    for path in ('/etc/fonts', '/etc/ld.so.cache', '/etc/localtime', '/etc/alternatives', '/etc/dbus-1', '/etc/xdg'):
        if Path(path).exists():
            args += ['--ro-bind', path, path]
    # The worker constructs its system TLS verifier even for the opted-in loopback HTTP peer.
    bundle = next((Path(p) for p in ('/etc/ssl/certs/ca-certificates.crt',
                                      '/etc/pki/ca-trust/extracted/pem/tls-ca-bundle.pem',
                                      '/etc/ssl/ca-bundle.pem') if Path(p).is_file()), None)
    if bundle is None:
        raise RuntimeError('The desktop trial requires the system CA certificate bundle')
    args += ['--ro-bind', str(bundle.resolve()), '/etc/ssl/certs/ca-certificates.crt']
    for line in Path('/proc/self/cgroup').read_text().splitlines():
        if line.startswith('0::'):
            member = Path(line[3:])
            if member.is_absolute() and '..' not in member.parts:
                group = Path('/sys/fs/cgroup') / member.relative_to('/')
                if (group / 'cgroup.controllers').is_file():
                    args += ['--ro-bind', str(group), '/sys/fs/cgroup']
    if '--exe' in command:
        editor = Path(command[command.index('--exe') + 1]).resolve(strict=True)
        worker = editor.with_name('immich-folder-watch-worker').resolve(strict=True)
        for path in (editor, worker):
            args += ['--ro-bind', str(path), str(path)]
    args += ['--bind', str(work), str(work), '--bind', str(output), str(output), '--chdir', str(work),
             '--setenv', 'PATH', '/usr/bin:/usr/sbin', '--setenv', 'LC_ALL', 'C.UTF-8',
             '--setenv', 'PYTHONDONTWRITEBYTECODE', '1']
    for key in XDG_DIRS:
        args += ['--setenv', key, str(work / key.lower())]
    spaces = [os.readlink('/proc/self/ns/' + name) for name in NAMESPACES]
    return [*args, '--', '/usr/bin/python3', '-B', str(Path(__file__).resolve()), str(os.getuid()),
            str(os.getgid()), *spaces, *command]


def inside(uid, gid, outer, command):
    if os.getuid() != int(uid) or any(os.readlink('/proc/self/ns/' + k) == v for k, v in zip(NAMESPACES, outer, strict=True)):
        raise RuntimeError('The journal must run in private Linux namespaces')
    if any(Path(p).exists() for p in ('/etc/machine-id', '/run/log/journal', '/run/systemd/journal', '/var/log/journal')):
        raise RuntimeError('The private machine identity and journal directories must start empty')
    for path in ('/run/systemd/journal', '/run/log/journal', '/etc/systemd', '/var/log'):
        Path(path).mkdir(parents=True, exist_ok=True)
    machine = uuid.uuid4().hex
    Path('/etc/machine-id').write_text(machine + '\n')
    Path('/etc/passwd').write_text(f'root:x:0:0:root:/tmp:/bin/false\nfixture:x:{uid}:{gid}:Fixture:{os.environ["HOME"]}:/bin/false\n')
    Path('/etc/group').write_text(f'root:x:0:\nfixture:x:{gid}:\nsystemd-journal:x:190:\n')
    Path('/etc/systemd/journald.conf').write_text(
        '[Journal]\nStorage=volatile\nReadKMsg=no\nForwardToSyslog=no\nForwardToKMsg=no\n'
        'ForwardToConsole=no\nForwardToWall=no\nRateLimitIntervalSec=0\nMaxLevelStore=debug\n')
    journal = Path('/run/log/journal') / machine
    env = dict(os.environ, XDG_CURRENT_DESKTOP='GNOME', XDG_SESSION_TYPE='wayland', GSETTINGS_BACKEND='keyfile',
               GIO_USE_VFS='local', ATSPI_DBUS_IMPLEMENTATION='dbus-daemon', NO_PROXY='127.0.0.1',
               IFW_QA_JOURNAL_DIR=str(journal))
    daemon = subprocess.Popen(['/usr/lib/systemd/systemd-journald'])
    try:
        deadline = time.monotonic() + 10
        while not Path('/run/systemd/journal/stdout').is_socket():
            if daemon.poll() is not None or time.monotonic() >= deadline:
                raise RuntimeError('The private journald stream did not become available')
            time.sleep(.04)
        return subprocess.run(command, env=env).returncode
    finally:
        daemon.terminate()
        try:
            daemon.wait(timeout=5)
        except subprocess.TimeoutExpired:
            daemon.kill()
            daemon.wait()


if __name__ == '__main__':
    sys.exit(inside(sys.argv[1], sys.argv[2], sys.argv[3:3 + len(NAMESPACES)], sys.argv[3 + len(NAMESPACES):]))

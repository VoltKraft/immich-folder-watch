"""Install a temporary application ref using the real offline Flatpak CLI in a private profile."""

import os
from pathlib import Path
import platform
import shutil
import subprocess
from runtime_pin import COMMITS, LOCAL_X64_UPDATE
APP = 'org.example.IfwPortalDialog'
LAUNCH_BUS = 'unix:path=/tmp/flatpak-launch-bus'
SYS_DIRS = ('/sys/block', '/sys/bus', '/sys/class', '/sys/dev', '/sys/devices')


def _connect_launch_bus():
    from gi.repository import Gio, GLib

    flags = Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION
    try:
        return Gio.DBusConnection.new_for_address_sync(LAUNCH_BUS, flags, None, None)
    except GLib.Error as error:
        # bind() makes the socket visible before listen() accepts connections.
        if error.matches(Gio.io_error_quark(), Gio.IOErrorEnum.CONNECTION_REFUSED):
            return None
        raise


def start_launch_bus(stack, desktop):
    """Provide the distribution's Flatpak launcher with a private system bus."""
    from gi.repository import Gio
    from session import check_alive, checked_start, wait_for

    config = Path('/tmp/flatpak-launch-bus.conf')
    config.write_text(f'''<busconfig>
  <type>system</type><listen>{LAUNCH_BUS}</listen><auth>EXTERNAL</auth>
  <policy context="default"><allow user="*"/><allow send_destination="*"/>
    <allow receive_sender="*"/></policy>
</busconfig>
''')
    log = Path('/qa/flatpak-launch-bus.log')
    daemon = checked_start(stack, ['dbus-daemon', '--nofork', '--nopidfile', '--config-file', str(config)], log)
    def connect():
        check_alive(daemon, log)
        if Path('/tmp/flatpak-launch-bus').is_socket():
            return _connect_launch_bus()

    launch = wait_for(connect, 5, 'The isolated Flatpak launch bus did not start')
    stack.callback(launch.close_sync, None)

    def call(bus, method):
        return bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', method,
                             None, None, Gio.DBusCallFlags.NONE, 2000, None).unpack()[0]

    bus_id = call(launch, 'GetId')
    activatable = sorted(call(launch, 'ListActivatableNames'))
    if bus_id == call(desktop, 'GetId') or set(activatable) - {'org.freedesktop.DBus'}:
        raise RuntimeError('Flatpak requires an independent private launch bus without service activation')
    return {'address': LAUNCH_BUS, 'bus_id': bus_id, 'activatable': activatable}


def setup_command(args):
    with Path('/qa/flatpak-prepare.log').open('a') as log:
        log.write('+ ' + ' '.join(str(n) for n in args) + '\n')
        log.flush()
        subprocess.run(args, stdout=log, stderr=subprocess.STDOUT, text=True, check=True, timeout=25)


def prepare_runtime(commit, *, local_refresh=False):
    # This root is private tmpfs. The launcher binds only the public 26.08 platform deployment read-only.
    if any(any(Path(name).iterdir()) for name in SYS_DIRS):
        raise RuntimeError('Expected empty synthetic device directories in the private Flatpak desktop')
    system = Path('/tmp/private-flatpak-system')
    private_home = Path('/tmp/home')
    arch = platform.machine()
    if local_refresh and arch != 'x86_64':
        raise RuntimeError('The refreshed desktop runtime requires local x64')
    expected = LOCAL_X64_UPDATE if local_refresh else COMMITS.get(arch)
    platform_ref = system / 'runtime/org.freedesktop.Platform' / arch / '26.08'
    deployment = platform_ref / commit
    mounts = Path('/proc/self/mountinfo').read_text().splitlines()
    private_tmp = any(row.split()[4] == '/tmp' and ' - tmpfs ' in row for row in mounts)
    readonly = any(row.split()[4] == str(deployment) and 'ro' in row.split()[5].split(',') for row in mounts)
    if (Path.home() != private_home or os.environ.get('FLATPAK_SYSTEM_DIR') != str(system)
            or Path('/var/lib/flatpak').exists() or not (deployment / 'files').is_dir() or not private_tmp
            or commit != expected or not readonly):
        raise RuntimeError('Missing dedicated Flatpak environment')
    # Flatpak requires the checksum-named deployment itself to be a real directory.
    (platform_ref / 'active').symlink_to(commit, target_is_directory=True)
    setup_command(['ostree', '--repo=/tmp/private-flatpak-system/repo', 'init', '--mode=bare-user-only'])


def export_install(app, app_id, finish_args):
    arch = platform.machine()
    setup_command(['flatpak', 'build-finish', *finish_args, str(app)])
    setup_command(['flatpak', 'build-export', '--arch=' + arch, '/tmp/app-ref', str(app), 'test'])
    setup_command(['flatpak', '--user', 'remote-add', '--no-gpg-verify', 'fixture', 'file:///tmp/app-ref'])
    ref = f'app/{app_id}/{arch}/test'
    setup_command(['flatpak', '--user', 'install', '--noninteractive', '--no-deps', '--no-related', 'fixture', ref])
    info = subprocess.check_output(['flatpak', '--user', 'info', '--show-commit', ref], text=True, timeout=10).strip()
    return {'installed_ref': ref, 'commit': info}


def prepare(commit):
    prepare_runtime(commit)
    arch = platform.machine()
    app = Path('/tmp/app-build')
    (app / 'files/bin').mkdir(parents=True)
    desktop = app / 'files/share/applications'
    desktop.mkdir(parents=True)
    (app / 'var').mkdir()
    (app / 'metadata').write_text(f'[Application]\nname={APP}\nruntime=org.freedesktop.Platform/{arch}/26.08\nsdk=org.freedesktop.Sdk/{arch}/26.08\n')
    shutil.copy2('/probe/portal-dialog-assessment', app / 'files/bin/portal-dialog-assessment')
    (desktop / (APP + '.desktop')).write_text('[Desktop Entry]\nType=Application\nName=Synthetic Portal Dialog\nExec=portal-dialog-assessment\n')
    installed = export_install(app, APP, ['--command=portal-dialog-assessment', '--socket=x11', '--socket=wayland'])
    runtime = (Path('/tmp/private-flatpak-system/runtime/org.freedesktop.Platform') / arch / '26.08/active').readlink()
    return {**installed, 'runtime': str(runtime),
            'empty_device_directories': SYS_DIRS}


def command(action, *arguments, without_session_bus=False):
    launch = ['env', 'DBUS_SYSTEM_BUS_ADDRESS=' + LAUNCH_BUS, 'flatpak', '--verbose', 'run', '--user',
              '--branch=test', '--env=IFW_QA_ISOLATED=1']
    if without_session_bus:
        return [*launch, '--command=/usr/bin/env', APP, 'DBUS_SESSION_BUS_ADDRESS=unix:path=/dev/null/ifw-bus',
                '/app/bin/portal-dialog-assessment', action, *arguments]
    return [*launch, APP, action, *arguments]

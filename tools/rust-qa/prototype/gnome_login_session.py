"""Observe the installed GNOME session manager opening the private test desktop."""
import ctypes
import os
from pathlib import Path
import subprocess

from gi.repository import Gio, GLib


def launch_at_session_open(stack, work, output, entry, bus):
    from session import check_alive, checked_start, wait_for

    # GIO double-forks the desktop. Adopt the child in this disposable observer
    # so the ordinary fixture can hold a pidfd and check its actual exit status.
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:  # Linux PR_SET_CHILD_SUBREAPER
        raise OSError(ctypes.get_errno(), 'Could not adopt the GNOME desktop child')

    config, data = work/'session-config', work/'session-data'
    config.mkdir()
    data.mkdir()
    # Hide system-wide GNOME autostarts while preserving the installed graphics
    # drivers, schemas and themes used when the background editor is activated.
    for source in Path('/usr/share').iterdir():
        if source.name != 'gnome':
            (data/source.name).symlink_to(source)
            continue
        (data/'gnome').mkdir()
        for item in source.iterdir():
            if item.name != 'autostart':
                (data/'gnome'/item.name).symlink_to(item)
    keys = ('HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_RUNTIME_DIR', 'XDG_CACHE_HOME',
            'XDG_STATE_HOME', 'XDG_CURRENT_DESKTOP', 'XDG_SESSION_TYPE', 'DBUS_SESSION_BUS_ADDRESS',
            'DBUS_SYSTEM_BUS_ADDRESS', 'WAYLAND_DISPLAY', 'GIO_USE_VFS', 'GSETTINGS_BACKEND',
            'LC_ALL', 'ATSPI_DBUS_IMPLEMENTATION', 'HTTPS_PROXY', 'NO_PROXY')
    env = {key: os.environ[key] for key in keys}
    assert Path(env['XDG_RUNTIME_DIR']).is_relative_to(work)
    assert env['DBUS_SYSTEM_BUS_ADDRESS'] == env['DBUS_SESSION_BUS_ADDRESS']
    env.update(PATH='/usr/bin:/bin', XDG_CONFIG_DIRS=str(config), XDG_DATA_DIRS=str(data),
               GNOME_SESSION_DEBUG='1', G_MESSAGES_DEBUG='gnome-session')

    launched = []
    def on_launch(connection, sender, path, interface, signal, parameters):
        desktop_file, _, pid, _, details = parameters.unpack()
        if bytes(desktop_file).rstrip(b'\0') == os.fsencode(entry):
            launched.append((pid, details['origin-pid'], sender))
    subscription = bus.signal_subscribe(None, 'org.gtk.gio.DesktopAppInfo', 'Launched',
        '/org/gtk/gio/DesktopAppInfo', None, Gio.DBusSignalFlags.NONE, on_launch)
    stack.callback(bus.signal_unsubscribe, subscription)
    def bus_query(method, name):
        return bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
            method, GLib.Variant('(s)', (name,)), None, Gio.DBusCallFlags.NONE, 1500, None).unpack()[0]

    assert not bus_query('NameHasOwner', 'org.freedesktop.systemd1')
    assert not bus_query('NameHasOwner', 'org.gnome.SessionManager')
    service = '/usr/libexec/gnome-session-service'
    log = output/'gnome-session-manager.log'
    manager = checked_start(stack, [service, '--session=gnome'], log, env=env)
    wait_for(lambda: check_alive(manager, log) or ('GsmManager: read ' + str(entry) in log.read_text()
        and bus_query('NameHasOwner', 'org.gnome.SessionManager')), 12, 'GNOME did not read the private entry')
    assert bus_query('GetConnectionUnixProcessID', 'org.gnome.SessionManager') == manager.pid
    assert 'GsmManager: starting phase APPLICATION' not in log.read_text()
    subprocess.run(['/usr/libexec/gnome-session-ctl', '--signal-init'], env=env, check=True, timeout=8)

    def signal_received():
        check_alive(manager, log)
        context = GLib.MainContext.default()
        while context.pending():
            context.iteration(False)
        return launched
    (pid, origin, sender), = wait_for(signal_received, 15, 'No GNOME DesktopAppInfo.Launched signal')
    assert bus_query('GetConnectionUnixProcessID', sender) == origin == manager.pid
    def session_running():
        check_alive(manager, log)
        running, = bus.call_sync('org.gnome.SessionManager', '/org/gnome/SessionManager',
            'org.gnome.SessionManager', 'IsSessionRunning', None, None, Gio.DBusCallFlags.NONE, 1500, None).unpack()
        return running and 'GsmManager: starting phase APPLICATION' in log.read_text()
    running = wait_for(session_running, 12, 'GNOME did not enter the running session')
    return pid, dict(manager=service, managerPid=manager.pid, launchedPid=pid, sender=sender, desktopEntry=str(entry),
                     sessionRunning=running, initializationSignal='gnome-session-ctl --signal-init',
                     privateWayland=env['WAYLAND_DISPLAY'], displayManagerLogin=False)

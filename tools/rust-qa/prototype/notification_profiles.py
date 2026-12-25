"""Check which ordinary editor opens when a private notification service activates an issued ID."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gnome_album_poll
from gi.repository import Gio, GLib

SERVICE = 'org.freedesktop.Notifications'
PATH = '/org/freedesktop/Notifications'
DAEMON = 'org.freedesktop.DBus'
APP = 'org.freedesktop.Application'
APP_PATH = '/io/github/voltkraft/ImmichFolderWatch/Prototype'
INTERFACE = Gio.DBusNodeInfo.new_for_xml(f'''<node><interface name="{SERVICE}">
<method name="Notify"><arg type="s" direction="in"/><arg type="u" direction="in"/>
<arg type="s" direction="in"/><arg type="s" direction="in"/><arg type="s" direction="in"/>
<arg type="as" direction="in"/><arg type="a{{sv}}" direction="in"/><arg type="i" direction="in"/>
<arg type="u" direction="out"/></method>
<method name="GetCapabilities"><arg type="as" direction="out"/></method>
<signal name="ActionInvoked"><arg type="u"/><arg type="s"/></signal>
<signal name="NotificationClosed"><arg type="u"/><arg type="u"/></signal>
</interface></node>''')


def wait(check, what, seconds=18):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        ctx = GLib.MainContext.default()
        while ctx.pending():
            ctx.iteration(False)
        result = check()
        if result:
            return result
        time.sleep(.025)
    raise RuntimeError('Timed out waiting for ' + what)


def call(bus, name, path, interface, method, params):
    return bus.call_sync(name, path, interface, method, params, None, Gio.DBusCallFlags.NONE, 1500, None).unpack()


class Service:
    def __init__(self):
        self.items = {}
        self.history = []
        self.bus = Gio.DBusConnection.new_for_address_sync(os.environ['DBUS_SESSION_BUS_ADDRESS'],
            Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
        self.bus.register_object(PATH, INTERFACE.interfaces[0], self.receive)
        claimed, = call(self.bus, DAEMON, '/org/freedesktop/DBus', DAEMON, 'RequestName',
                        GLib.Variant('(su)', (SERVICE, 4)))
        assert claimed == 1

    def close(self):
        if not self.bus.is_closed():
            self.bus.close_sync(None)

    def receive(self, bus, sender, path, interface, method, arguments, reply):
        if method == 'GetCapabilities':
            return reply.return_value(GLib.Variant('(as)', (['actions'],)))
        app, previous, _, title, body, actions, _, expiration = arguments.unpack()
        assert app == title == 'Immich Folder Watch'
        pid, = call(bus, DAEMON, '/org/freedesktop/DBus', DAEMON, 'GetConnectionUnixProcessID',
                    GLib.Variant('(s)', (sender,)))
        number = previous or (max((r['id'] for r in self.items.values()), default=0) + 1)
        self.items[pid] = dict(id=number, client=sender, actions=actions, body=body,
                               replaces=previous, expires=expiration)
        self.history.append((pid, time.monotonic(), self.items[pid]))
        reply.return_value(GLib.Variant('(u)', (number,)))

    def click(self, notice):
        assert 'default' in notice['actions'][::2], notice
        self.bus.emit_signal(None, PATH, SERVICE, 'ActionInvoked', GLib.Variant('(us)', (notice['id'], 'default')))
        self.bus.flush_sync(None)


def child(stack, argv, logfile, env=None):
    out = stack.enter_context(logfile.open('wb'))
    p = subprocess.Popen(argv, stdout=out, stderr=out, env=env)
    def stop():
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(timeout=5)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
    stack.callback(stop)
    return p


def start_desktop(stack, output):
    child(stack, ['mutter', '--headless', '--no-x11', '--wayland', '--virtual-monitor', '1024x768',
                  '--wayland-display', 'ifw-notifications'], output/'mutter.log')
    wait(lambda: (Path(os.environ['XDG_RUNTIME_DIR'])/'ifw-notifications').is_socket(), 'private Mutter display')
    os.environ['WAYLAND_DISPLAY'] = 'ifw-notifications'
    child(stack, [sys.executable, '-IB', str(Path(__file__).resolve().parents[1]/'gui/watcher.py')], output/'watcher.log')
    wait(lambda: 'WATCHER_READY' in (output/'watcher.log').read_text(), 'private tray service')


def check_profiles(exe, area, output, previous):
    assert Path(os.environ['HOME']).parent == area and Path(os.environ['XDG_RUNTIME_DIR']).parent == area
    shell = Gio.bus_get_sync(Gio.BusType.SESSION)
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
    apps, traces, notices = [], [], []
    def opened():
        assert all(app.poll() is None for app in apps), 'An editor exited during activation'
        return [i for i, trace in enumerate(traces) if 'set_title("Immich Folder Watch")' in trace.read_text(errors='replace')]
    with ExitStack() as stack:
        start_desktop(stack, output)
        server = Service()
        stack.callback(server.close)
        owners = [server.bus.get_unique_name()]
        for i in range(2 if previous else 3):
            if i == 2:
                server.close()
                server = Service()
                stack.callback(server.close)
                owners.append(server.bus.get_unique_name())
                assert owners[0] != owners[1]
            profile = area/f'profile-{i}'
            media = area/f'media-{i}'
            media.mkdir()
            peer, _ = gnome_album_poll.prepare(stack, exe, profile, media)
            worker = [str(exe.with_name('immich-folder-watch-worker')), '--profile', str(profile)]
            draft = json.loads(subprocess.check_output([*worker, 'describe'], text=True))
            draft.update(batchIntervalSeconds=1, apiKey=gnome_album_poll.remote_poll.flow['KEY'])
            subprocess.run([*worker, 'save'], input=json.dumps(draft), text=True, capture_output=True, check=True)
            traces.append(area/f'wayland-{i}.log')
            app = child(stack, [exe, '--profile', profile, '--background'], traces[-1], dict(os.environ, WAYLAND_DEBUG='client'))
            apps.append(app)
            notice = wait(lambda: server.items.get(app.pid), 'background problem notification')
            assert notice['body'].startswith('Synchronization needs attention'), (notice, len(peer.upload_attempts))
            assert peer.upload_attempts and 'failed.jpg' not in notice['body']
            notices.append(notice)
            if i == 1:
                assert not opened() and notices[0]['id'] != notice['id']
                if previous:
                    assert not any(n['actions'] for n in notices)
                    call(shell, notice['client'], APP_PATH, APP, 'Activate', GLib.Variant('(a{sv})', ({},)))
                else:
                    server.click(notice)
                wait(lambda: opened() == [1], 'second editor surface only')
            if i == 2:
                assert notice['id'] == notices[0]['id'] and opened() == [1]
                server.click(notice)
                wait(lambda: opened() == [1, 2], 'third editor surface after service restart')
        time.sleep(.4)
        visible = opened()
        assert visible == list(range(1, len(apps)))
        for app, notice in zip(apps, notices, strict=True):
            call(shell, notice['client'], APP_PATH, APP, 'ActivateAction', GLib.Variant('(sava{sv})', ('quit', [], {})))
            assert app.wait(timeout=8) == 0
    return dict(desktopSha256=hashlib.sha256(exe.read_bytes()).hexdigest(), previous=previous, serviceOwners=owners,
                editors=[app.pid for app in apps], notifications=notices, mappedEditors=[apps[i].pid for i in visible])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('desktop', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--previous', action='store_true', help='observe the empty actions from a46f9ad and ordinary activation')
    parser.add_argument('--private-session', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    exe, output = args.desktop.resolve(strict=True), args.output.resolve()
    if args.private_session:
        result = check_profiles(exe, args.private_session, output, args.previous)
        (output/'result.json').write_text(json.dumps(result, indent=2)+'\n')
        return
    run_private(__file__, exe, output, args.previous)


def run_private(script, exe, output, previous, extra=(), timeout=100):
    output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='ifw-proto-notices-') as name:
        area = Path(name)
        env = {k:v for k,v in os.environ.items() if not k.lower().endswith('_proxy') and k not in
               ('DISPLAY','WAYLAND_DISPLAY','DBUS_SESSION_BUS_ADDRESS','DBUS_SYSTEM_BUS_ADDRESS','XAUTHORITY','AT_SPI_BUS_ADDRESS')}
        for k in ('HOME','XDG_CONFIG_HOME','XDG_STATE_HOME','XDG_CACHE_HOME','XDG_DATA_HOME','XDG_RUNTIME_DIR'):
            (area/k).mkdir(mode=0o700)
            env[k] = str(area/k)
        env.update(XDG_SESSION_TYPE='wayland', XDG_CURRENT_DESKTOP='GNOME', GSETTINGS_BACKEND='memory', ATSPI_DBUS_IMPLEMENTATION='dbus-daemon', LC_ALL='C.UTF-8', NO_PROXY='127.0.0.1,localhost',
                   HTTPS_PROXY='http://127.0.0.1:9', HTTP_PROXY='http://127.0.0.1:9')
        subprocess.run(['dbus-run-session','--',sys.executable,'-IB',script,exe,'--output',output,'--private-session',area,
                        *(['--previous'] if previous else []), *extra], env=env, check=True, timeout=timeout)


if __name__ == '__main__':
    main()

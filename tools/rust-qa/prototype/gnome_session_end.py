"""Cancel a logout and finish a held upload on a private Mutter desktop."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import select
import sys
import time

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE/'flatpak/login-guest'), str(HERE/'shipping-handover/windows')]
from gi.repository import Gio, GLib
import editor_disconnect as fixture
import end_guest
from gnome_desktop import desktop_worker_pids
from gnome_ime import EDITOR, WORKER, digest
from gnome_tray_restart import invoke, watch_counts
from notification_profiles import DAEMON, call, child, run_private, start_desktop, wait
from product_ime import PROBES

SERVICE = 'org.freedesktop.portal.Desktop'
PATH = '/org/freedesktop/portal/desktop'
INHIBIT = 'org.freedesktop.portal.Inhibit'
RUNNING, QUERY, ENDING = 1, 2, 3
NODE = Gio.DBusNodeInfo.new_for_xml(f'''<node><interface name="{INHIBIT}">
  <property name="version" type="u" access="read"/>
  <method name="CreateMonitor">
    <arg type="s" direction="in"/><arg type="a{{sv}}" direction="in"/><arg type="o" direction="out"/>
  </method>
  <method name="QueryEndResponse"><arg type="o" direction="in"/></method>
  <signal name="StateChanged"><arg type="o"/><arg type="a{{sv}}"/></signal>
</interface></node>''')


def exited(fd):
    return bool(select.select([fd], [], [], 0)[0])


def private_bus(stack, area):
    # Never claim the portal on the user's session bus, including on direct invocation.
    assert Path(f'/proc/{os.getppid()}/exe').samefile('/usr/bin/dbus-run-session')
    assert all(Path(os.environ[k]) == area/k for k in ('HOME', 'XDG_RUNTIME_DIR', 'XDG_CONFIG_HOME'))
    assert os.environ['GSETTINGS_BACKEND'] == 'memory' and 'WAYLAND_DISPLAY' not in os.environ
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
    bus = Gio.DBusConnection.new_for_address_sync(os.environ['DBUS_SESSION_BUS_ADDRESS'],
        Gio.DBusConnectionFlags.AUTHENTICATION_CLIENT | Gio.DBusConnectionFlags.MESSAGE_BUS_CONNECTION, None, None)
    stack.callback(bus.close_sync, None)
    return bus


class Portal:
    def __init__(self, stack, area):
        self.bus = private_bus(stack, area)
        self.bus.register_object(PATH, NODE.interfaces[0], self.receive, lambda *_: GLib.Variant('u', 3), None)
        claimed, = call(self.bus, DAEMON, '/org/freedesktop/DBus', DAEMON, 'RequestName',
                        GLib.Variant('(su)', (SERVICE, 4)))
        assert claimed == 1
        self.session = self.client = self.error = None
        self.responses = []

    def change(self, state):
        fields = {'session-state': GLib.Variant('u', state)}
        self.bus.emit_signal(self.client, PATH, INHIBIT, 'StateChanged',
                             GLib.Variant('(oa{sv})', (self.session, fields)))
        self.bus.flush_sync(None)

    def receive(self, bus, sender, path, interface, method, arguments, reply):
        try:
            if method == 'CreateMonitor':
                pid, = call(bus, DAEMON, '/org/freedesktop/DBus', DAEMON, 'GetConnectionUnixProcessID',
                            GLib.Variant('(s)', (sender,)))
                assert pid == self.app.pid and self.session is None
                window, options = arguments.unpack()
                assert not window and set(options) == {'handle_token', 'session_handle_token'}
                name = sender.removeprefix(':').replace('.', '_')
                request = f"{PATH}/request/{name}/{options['handle_token']}"
                self.session = f"{PATH}/session/{name}/{options['session_handle_token']}"
                self.client = sender
                # Exercise a portal that emits both signals before the method returns.
                data = {'session_handle': GLib.Variant('s', self.session)}
                bus.emit_signal(sender, request, 'org.freedesktop.portal.Request', 'Response',
                                GLib.Variant('(ua{sv})', (0, data)))
                self.change(RUNNING)
                return reply.return_value(GLib.Variant('(o)', (request,)))
            assert method == 'QueryEndResponse' and sender == self.client and arguments.unpack() == (self.session,)
            self.responses.append(dict(elapsedMs=round((time.monotonic()-self.started)*1000),
                                       workerExited=exited(self.watcher)))
            reply.return_value(None)
        except Exception as error:
            self.error = error
            reply.return_dbus_error('org.freedesktop.DBus.Error.Failed', 'Unexpected monitor call')

    def until(self, condition, what, seconds=18):
        def checked():
            if self.error:
                raise self.error
            assert self.app.poll() is None, 'Editor exited before Ending'
            return condition()
        return wait(checked, what, seconds)

    def query(self, watcher, expected):
        self.watcher = watcher
        self.started = time.monotonic()
        self.change(QUERY)
        self.change(QUERY)
        self.until(lambda: len(self.responses) >= expected, 'QueryEndResponse', 3)
        assert len(self.responses) == expected and self.responses[-1]['elapsedMs'] < 1000


def exercise(exe, area):
    worker = exe.with_name(WORKER)
    profile, media, logs = area/'profile', area/'media', area/'logs'
    with ExitStack() as stack:
        portal = Portal(stack, area)
        media.mkdir()
        logs.mkdir()
        start_desktop(stack, area)
        peer = stack.enter_context(fixture.serving())
        end_guest.track_permissions(peer, fixture)
        peer.answer_ping.set()
        draft = invoke(exe, profile, 'describe')
        draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=fixture.KEY,
                     allowInsecureHttp=True, batchIntervalSeconds=1, maxBatchSize=1,
                     logging=dict(draft['logging'], target='file', logDirectory=str(logs)),
                     sources=[dict(path=str(media), mode='uploadAll', albumName='', extensions=['.png'])])
        invoke(exe, profile, 'save', draft)
        config = profile/'active/config.yaml'
        saved = digest(config)
        app = portal.app = child(stack, [exe, '--profile', profile, '--background'], area/'editor.log')
        stack.callback(peer.release.set)

        def watchers():
            return list(desktop_worker_pids(app.pid, (b'watch',)))

        def pin():
            pid, = portal.until(watchers, 'one watcher')
            fd = os.pidfd_open(pid)
            stack.callback(os.close, fd)
            assert Path(f'/proc/{pid}/exe').samefile(worker)
            return pid, fd

        portal.until(lambda: portal.session and len(peer.answered) >= 2 and len(peer.probes) >= len(PROBES),
                     'monitor session and both startup checks')
        end_guest.access_report(peer)
        original, first = pin()
        portal.query(first, 1)
        assert portal.responses[0]['workerExited'] and not watchers()
        assert watch_counts(invoke(exe, profile, 'describe')) == (1, 1)

        # Only the replacement monitor's ping should be held through the next query.
        peer.answer_ping.clear()
        portal.change(RUNNING)
        portal.change(RUNNING)
        replacement, second = pin()
        assert replacement != original and exited(first)
        portal.until(peer.ping_started.is_set, 'replacement monitor ping')
        photo = media/fixture.FIRST
        photo.write_bytes(fixture.FILES[fixture.FIRST])
        portal.until(peer.received.is_set, 'original upload after cancellation')
        assert peer.posts == [fixture.FIRST] and not peer.ping_closed.is_set()
        portal.query(second, 2)
        assert peer.ping_closed.is_set() and peer.closure in ('EOF', 'TCP reset')
        assert not portal.responses[1]['workerExited'] and portal.responses[1]['elapsedMs'] >= 500
        assert watchers() == [replacement] and fixture.database(profile) == ([], [])
        portal.change(ENDING)
        peer.release.set()
        wait(lambda: app.poll() is not None, 'normal editor exit', 12)
        assert app.returncode == 0 and exited(second) and not portal.error and len(portal.responses) == 2
        starts, stops = watch_counts(invoke(exe, profile, 'describe'))
        assert starts == stops == 2 and digest(config) == saved
        rows, clocks = fixture.database(profile)
        assert rows == [(1, fixture.FIRST, fixture.IDS[fixture.FIRST], photo.stat().st_size, 0, 0)]
        assert len(clocks) == 1 and clocks[0] and photo.read_bytes() == fixture.FILES[fixture.FIRST]
        assert peer.posts == [fixture.FIRST]
        end_guest.access_report(peer)
        return dict(desktopSha256=digest(exe), workerSha256=digest(worker), editor=app.pid,
                    watchers=[original, replacement], watchStarts=starts, watchStops=stops,
                    monitorVersion=3, responses=portal.responses, stopBeforeReply=peer.closure,
                    posts=peer.posts, rows=rows, exitCode=app.returncode, privateMutter=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('desktop', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--private-session', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    exe, output = args.desktop.resolve(strict=True), args.output.resolve()
    if not __debug__ or exe.name != EDITOR or not exe.with_name(WORKER).is_file():
        parser.error('Use the paired editor and worker with assertions enabled.')
    if args.private_session is None:
        return run_private(str(Path(__file__).resolve()), exe, output, False)
    result = exercise(exe, args.private_session)
    with (output/'result.json').open('x') as out:
        json.dump(result, out, indent=2)
        out.write('\n')


if __name__ == '__main__':
    main()

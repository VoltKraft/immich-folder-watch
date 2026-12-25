"""Observe the signed application's mixed-case background flag on a private X11 desktop."""

from contextlib import ExitStack
import os
from pathlib import Path
import select
import subprocess
import time

from gi.repository import Gio, GLib
from native import X11Observer
from observe import app_identity, launching_app, window, witness
from run import APP, require, save
from session import check_alive, checked_start, wait_for


WATCHER = 'org.kde.StatusNotifierWatcher'
TRAY = APP + '.Tray'
ARGUMENTS = ['--unrelated-launch-option', '--AuToStArT']


def bus_name(bus, method, name):
    interface = 'org.freedesktop.DBus'
    return bus.call_sync(interface, '/org/freedesktop/DBus', interface, method, GLib.Variant('(s)', (name,)),
                         None, Gio.DBusCallFlags.NO_AUTO_START, 3000, None).unpack()[0]


def click(bus, owner, item):
    event = GLib.Variant('(isvu)', (item, 'clicked', GLib.Variant('i', 0), 0))
    bus.call_sync(owner, '/StatusNotifierItem/Menu', 'com.canonical.dbusmenu', 'Event', event, None,
                  Gio.DBusCallFlags.NO_AUTO_START, 3000, None)


def observe_startup(display, bus, inputs, report, out):
    observer = X11Observer(display)
    config = Path.home() / '.var/app' / APP / 'config/immich-folder-watch/config.yaml'
    results = []
    for present in (False, True):
        name = 'alias-tray-present' if present else 'alias-tray-absent'
        log = out / (name + '.log')
        watcher_log = out / (name + '-watcher.log')
        with ExitStack() as stack:
            require(not config.exists() and not bus_name(bus, 'NameHasOwner', WATCHER)
                    and not bus_name(bus, 'NameHasOwner', TRAY) and not observer.poll(),
                    'Expected a clean application profile and private desktop')
            watcher_owner = None
            if present:
                panel = checked_start(stack, ['/usr/bin/python3', '-B', '/watcher.py'], watcher_log)
                wait_for(lambda: check_alive(panel, watcher_log) or 'WATCHER_READY' in watcher_log.read_text(),
                         5, 'No private watcher')
                watcher_owner = bus_name(bus, 'GetNameOwner', WATCHER)
                require(bus_name(bus, 'GetConnectionUnixProcessID', watcher_owner) == panel.pid, 'Foreign tray watcher')

            observer.poll()
            mark = len(observer.events)
            launcher = checked_start(stack, ['flatpak', 'run', '--user', APP, *ARGUMENTS], log)
            pid = wait_for(lambda: check_alive(launcher, log) or launching_app(launcher), 12, 'Missing signed apphost')
            first = app_identity(launcher, pid, inputs, report, out, name)
            argv = Path(f'/proc/{pid}/cmdline').read_bytes().rstrip(b'\0').split(b'\0')
            require(argv[1:] == [arg.encode() for arg in ARGUMENTS], 'Unexpected signed apphost arguments')
            fd = os.pidfd_open(pid)
            stack.callback(os.close, fd)
            exited = select.poll()
            exited.register(fd, select.POLLIN)
            wait_for(lambda: check_alive(launcher, log) or bus_name(bus, 'NameHasOwner', TRAY), 12, 'Missing tray item')
            owner = bus_name(bus, 'GetNameOwner', TRAY)
            before_open = None
            if present:
                registered = f'REGISTERED {TRAY} {owner}'
                wait_for(lambda: check_alive(launcher, log) or registered in watcher_log.read_text().splitlines(),
                         10, 'Missing registration from the signed application')
                deadline = time.monotonic() + 1
                while time.monotonic() < deadline:
                    require(not observer.poll() and not exited.poll(0), 'The hidden signed apphost mapped or exited')
                    time.sleep(.02)
                observer.poll()
                before_open = observer.events[mark:]
                require(not any(event['event'] == 'map' for event in before_open), 'A window mapped before tray Open')
                click(bus, owner, 1)
            else:
                require(not bus_name(bus, 'NameHasOwner', WATCHER), 'Unexpected watcher before the fallback window')

            xid = wait_for(lambda: check_alive(launcher, log) or observer.poll(), 15, 'Missing signed editor window')
            shown = witness(launcher, window(display, xid), inputs, report, out, name + '-shown')
            require(first['gui'] == shown['gui'] and first['instance'] == shown['instance'] and not exited.poll(0)
                    and bus_name(bus, 'GetNameOwner', TRAY) == owner, 'The signed application changed before Quit')
            click(bus, owner, 3)
            require(launcher.wait(timeout=15) == 0 and exited.poll(1200) and not observer.poll(),
                    'Quit did not release the original editor and apphost')
            wait_for(lambda: not bus_name(bus, 'NameHasOwner', TRAY) and not subprocess.check_output(
                ['flatpak', 'ps', '--columns=application'], text=True, timeout=4).strip(), 6, 'A Flatpak instance survived')
            require(not config.exists(), 'The empty profile acquired a worker configuration')
            result = dict(tray=present, watcherOwner=watcher_owner, applicationTrayOwner=owner,
                          argv=[arg.decode() for arg in argv], first=first, shown=shown,
                          beforeTrayOpenEvents=before_open, x11Events=observer.events[mark:],
                          windowRoute='tray-open' if present else 'initial-no-watcher-fallback',
                          exit=launcher.returncode, pidfdExited=True)
            save(out / (name + '.json'), result)
            results.append(result)
    return results

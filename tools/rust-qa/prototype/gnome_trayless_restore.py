"""Private Xwayland half of gnome_quit_check.py --trayless-restore."""
import ctypes as c
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import subprocess
import threading
import time

from desktop_input import Atspi, GLib, nodes
from gnome_desktop import DesktopPeer, desktop_worker_pids
from gnome_quit_check import EXE, MEDIA, PROFILE, ROOT, TRACE, digest
from gnome_tray_restart import invoke, prepare, tray_menu
from native import X11Observer
from session import checked_start, check_alive, wait_for
from x11 import Display, XEvent, bind


def private_display(stack):
    directory = Path('/tmp/.X11-unix')
    directory.mkdir(exist_ok=True)
    directory.chmod(0o1777)
    log = ROOT/'xwayland.log'
    server = checked_start(stack, ['Xwayland', ':93', '-geometry', '1280x900', '-nolisten', 'tcp',
                                   '-ac', '-noreset'], log)
    os.environ['DISPLAY'] = ':93'

    def connect():
        check_alive(server, log)
        try:
            return Display()
        except OSError:
            return None

    screen = wait_for(connect, 15, 'Private Xwayland did not open')
    stack.callback(screen.close, screen.display)
    return screen


def minimize_and_restore(screen, xid, readers):
    # This rootful Xwayland has no inner window manager. Honor only a real
    # IconicState request from the original client, then restore its XID
    # without invoking the application's Open command.
    wm = X11Observer(screen)
    lib = c.CDLL('libX11.so.6')
    atom = bind(lib, 'XInternAtom', c.c_ulong, c.c_void_p, c.c_char_p, c.c_int)
    change = bind(lib, 'XChangeProperty', c.c_int, c.c_void_p, c.c_ulong, c.c_ulong,
                  c.c_ulong, c.c_int, c.c_int, c.POINTER(c.c_ulong), c.c_int)
    unmap = bind(lib, 'XUnmapWindow', c.c_int, c.c_void_p, c.c_ulong)
    restore = bind(lib, 'XMapRaised', c.c_int, c.c_void_p, c.c_ulong)
    display = screen.display
    request = atom(display, b'WM_CHANGE_STATE', 0)
    state = atom(display, b'_NET_WM_STATE', 0)
    hidden = c.c_ulong(atom(display, b'_NET_WM_STATE_HIDDEN', 0))
    xtype = atom(display, b'ATOM', 0)
    assert wm.close() == 'WM_DELETE_WINDOW'

    def minimized():
        event = XEvent()
        while screen.pending(display):
            screen.next_event(display, c.byref(event))
            msg = event.client
            if msg.type == 33 and msg.window == xid and msg.message_type == request:
                assert msg.format == 32 and msg.data[0] == 3
                return True
        return False

    wait_for(minimized, 8, 'The editor did not request minimization')
    assert screen.visible() == xid
    change(display, xid, state, xtype, 32, 0, c.byref(hidden), 1)
    unmap(display, xid)
    wait_for(lambda: not wm.poll() and not readers(), 8, 'Editor or log reader still active')
    change(display, xid, state, xtype, 32, 0, None, 0)
    restore(display, xid)
    wait_for(lambda: wm.poll() == xid, 5, 'Failed to restore original X11 editor')
    wm.focus_for_input()
    events = [entry['event'] for entry in wm.events if entry['window'] == xid]
    assert events == ['unmap', 'map'], events
    return events


def exercise(stack, display, spec):
    screen = private_display(stack)
    peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), DesktopPeer))
    peer.uploads, peer.assignments = [], []
    peer.http_log, peer.vanish_after_checks = ROOT/'peer.log', 0
    thread = threading.Thread(target=peer.serve_forever)
    thread.start()
    stack.callback(thread.join)
    stack.callback(peer.shutdown)
    prepare(EXE, PROFILE, MEDIA, peer, f'http://127.0.0.1:{peer.server_port}/api')
    peer.permission_gate[1].set()
    yaml = PROFILE/'active/config.yaml'
    saved = digest(yaml)
    env = dict(os.environ, HTTPS_PROXY='http://127.0.0.1:9', NO_PROXY='127.0.0.1', XDG_SESSION_TYPE='x11')
    env.pop('WAYLAND_DISPLAY')
    app = checked_start(stack, [EXE, '--profile', PROFILE], TRACE, env=env)
    xid = wait_for(lambda: check_alive(app, TRACE) or screen.visible(), 20, 'X11 editor did not open')

    def workers(verb):
        return list(desktop_worker_pids(app.pid, (verb,)))

    def readers():
        return workers(b'--follow')

    def find(label, role=None):
        assert app.poll() is None and screen.visible() == xid
        try:
            return next((node for node in nodes(app.pid) if node.get_name() == label and
                         (role is None or node.get_role_name() == role)), None)
        except GLib.Error:
            return None

    def click(label):
        node = wait_for(lambda: find(label), 8, 'Missing '+label)
        assert Atspi.Action.do_action(node, 0), label
        time.sleep(.2)

    def call(service, path, interface, method, params=None):
        return display.bus.call_sync(service, path, interface, method, params, None, display.flags, 3000, None).unpack()

    def tray_present():
        return call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'NameHasOwner',
                    GLib.Variant('(s)', ('org.kde.StatusNotifierWatcher',)))[0]

    watcher, = wait_for(lambda: workers(b'watch'), 10, 'No original watcher')
    X11Observer(screen).focus_for_input()
    click('Settings')
    wait_for(lambda: find('Language', 'combo box'), 8, 'Settings missing before Close')
    click('Open logs')
    first, = wait_for(readers, 8, 'No log follower before Close')
    assert not tray_present()
    events = minimize_and_restore(screen, xid, readers)
    wait_for(lambda: find('Close log'), 8, 'Log viewer did not survive restore')
    if spec['control']:
        for _ in range(20):
            assert not readers()
            time.sleep(.1)
        resumed = None
    else:
        resumed, = wait_for(readers, 8, 'Log follower did not resume after restore')
        assert resumed != first
    click('Close log')
    wait_for(lambda: not readers(), 8, 'Log follower survived Close log')
    assert not tray_present() and find('Language', 'combo box')
    log = ROOT/'watcher.log'
    host = checked_start(stack, ['python3', '-B', '/gui/watcher.py'], log)
    wait_for(lambda: check_alive(host, log) or 'REGISTERED io.github.voltkraft.ImmichFolderWatch.Prototype.'
             in log.read_text(), 12, 'Missing editor registration')
    assert tray_present()
    click('Overview')
    wait_for(lambda: find('Stop watching'), 8, 'No monitoring after tray registration')
    click('Settings')
    if spec['control']:
        for _ in range(15):
            assert not find('Language', 'combo box') and not find('Stop watching')
            time.sleep(.1)
    else:
        language = wait_for(lambda: find('Language', 'combo box'), 8, 'Settings disappeared with tray')
        assert Atspi.Action.do_action(language, 0)
        wait_for(lambda: find('Deutsch'), 8, 'Settings no longer interactive')
    assert workers(b'watch') == [watcher] and screen.visible() == xid
    with tray_menu(app.pid, display.bus, call) as (menu_click, menu, _):
        menu_click('Quit')
    assert app.wait(timeout=12) == 0 and not screen.visible()
    activity = invoke(EXE, PROFILE, 'describe')['activity']
    starts, stops = [sum(f'Folder monitoring {state}.' in line for line in activity) for state in ('started', 'stopped')]
    assert starts == stops == 1 and not peer.uploads and saved == digest(yaml)
    return dict(inputs=spec, protocol='Xwayland', desktop=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                trayQuit=menu, editorPid=app.pid, originalWatcherPid=watcher, xid=xid, events=events,
                firstReader=first, restoredReader=resumed, languageMenuOpenedAfterRegistration=not spec['control'],
                watchStarts=starts, watchStops=stops, configSha256=saved, uploads=len(peer.uploads), quitExit=app.returncode)

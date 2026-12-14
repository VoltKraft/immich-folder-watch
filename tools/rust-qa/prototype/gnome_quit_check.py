"""Exercise a delayed check or a trayless taskbar restore on an isolated GNOME desktop."""
import argparse
from contextlib import closing, ExitStack
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import select
import shutil
import socket
import sqlite3
import ssl
import subprocess
import sys
import tempfile
import threading
import time

from gnome_ime import EDITOR, WORKER, NAMESPACES, digest, write
from gnome_login_quit import CONTROL
from worker_flow import KEY, PHOTO

ROOT = Path('/qa')
TRACE = ROOT/'editor.log'
EXE = Path('/app')/EDITOR
PROFILE = Path('/tmp/profile')
MEDIA = Path('/tmp/media')
START = 'Start watching'
SCAN = 'Scan once'
DECEMBER_CONTROL = {
    EDITOR: '282b6716f2b59b45a680e5c453e1f0c0c35dbf76458518e68cd885726cb158f2',
    WORKER: 'c6615899c3e16e441751e0a8a65a329131074c12dae2462bdba93438c74d9c88',
}


def isolated(exe, output, control, paused_scan=False, trayless_restore=False):
    qa = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(qa/'performance'))
    from linux import namespace

    files = {f: digest(exe.parent/f) for f in (EDITOR, WORKER)}
    previous = DECEMBER_CONTROL if paused_scan or trayless_restore else CONTROL
    if exe.name != EDITOR or (control and files != previous) or (not control and files[EDITOR] == previous[EDITOR]):
        revision = 'a83ecf87' if paused_scan or trayless_restore else '5f8f3644'
        raise ValueError(f'Pass the original {revision} pair with --control or a different candidate editor.')
    spec = dict(control=control, pausedScan=paused_scan, traylessRestore=trayless_restore, files=files,
                driverSha256=digest(Path(__file__)),
                namespaces={key: os.readlink('/proc/self/ns/'+key) for key in NAMESPACES})
    if trayless_restore:
        spec['restoreSha256'] = digest(qa/'prototype/gnome_trayless_restore.py')
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    write(output/'inputs.json', spec)
    with tempfile.TemporaryDirectory(prefix='ifw-quit-check-') as name:
        work = Path(name)
        write(work/'inputs.json', spec)
        cmd = namespace(work, exe.parent, None, desktop_spike=True)
        cmd = cmd[:cmd.index('--chdir')]
        index = cmd.index('/app')
        cmd[index-2:index+1] = ['--dir', '/app']
        for filename in files:
            cmd += ['--ro-bind', str(exe.parent/filename), '/app/'+filename]
        roots = next(Path(p).resolve() for p in (ssl.get_default_verify_paths().cafile,
                     '/etc/ssl/cert.pem', '/etc/ssl/certs/ca-certificates.crt') if p and Path(p).is_file())
        cmd += ['--ro-bind', str(qa/'gui'), '/gui', '--ro-bind', str(qa/'prototype'), '/prototype',
                '--ro-bind', str(roots), '/trust.pem', '--setenv', 'SSL_CERT_FILE', '/trust.pem',
                '--unsetenv', 'DISPLAY', '--setenv', 'XDG_RUNTIME_DIR', '/tmp/runtime',
                '--setenv', 'WAYLAND_DISPLAY', 'ifw-test', '--setenv', 'XDG_CURRENT_DESKTOP', 'GNOME',
                '--setenv', 'XDG_SESSION_TYPE', 'wayland', '--setenv', 'GIO_USE_VFS', 'local',
                '--setenv', 'GSETTINGS_BACKEND', 'keyfile', '--setenv', 'ATSPI_DBUS_IMPLEMENTATION', 'dbus-daemon',
                '--chdir', '/qa', '--', 'python3', '-B', '/prototype/gnome_quit_check.py', '--session']
        try:
            with (work/'session.log').open('wb') as log:
                subprocess.run(cmd, check=True, timeout=100, stdout=log, stderr=subprocess.STDOUT)
        finally:
            for filename in ('session.log', 'peer.log', 'pointer.json'):
                path = work/filename
                if path.is_file() and not path.is_symlink() and KEY.encode() not in path.read_bytes():
                    shutil.copyfile(path, output/filename)
        result = json.loads((work/'result.json').read_bytes())
        if result['inputs'] != spec or result['watchStarts'] != (2 if control and previous == CONTROL else 1):
            raise RuntimeError('Unexpected trial receipt')
    write(output/'result.json', result)
    print((output/'result.json').read_text())


def pointer_state():
    from wayland import protocol
    trace = protocol(TRACE.read_text(errors='replace'))
    surfaces = re.findall(r'get_xdg_surface\(new id xdg_surface#\d+, wl_surface#(\d+)\)', trace)
    if len(surfaces) != 1:
        raise RuntimeError('Expected exactly one editor surface')
    current = point = None
    clicks = []
    server = protocol((ROOT/'mutter.log').read_text(errors='replace'))
    events = re.findall(r'wl_pointer#\d+\.(enter|leave|motion|button)\(([^)]*)\)', server)
    # Mutter fans one physical button event out to the application's
    # wl_pointer resources. Match the complete serial/time/payload tuple.
    for event, values in dict.fromkeys(events):
        args = values.split(', ')
        if event == 'enter':
            current = args[1]
        elif event == 'leave':
            current = point = None
        if current == 'wl_surface#'+surfaces[0]:
            if event in ('motion', 'enter'):
                point = list(map(float, args[-2:]))
            elif event == 'button':
                clicks.append(dict(point=point, button=int(args[-2]), state=int(args[-1])))
    write(ROOT/'pointer.json', dict(surface=surfaces[0], current=current, point=point, clicks=clicks, events=events[-18:]))
    return point, clicks


def pointer_input(stack, display):
    from desktop_input import GLib
    from session import wait_for

    def call(service, path, interface, method, params=None):
        return display.bus.call_sync(service, path, interface, method, params, None, display.flags, 3000, None).unpack()

    remote = display.service
    screen = 'org.gnome.Mutter.ScreenCast'
    config = 'org.gnome.Mutter.DisplayConfig'
    session, = call(remote, '/org/gnome/Mutter/RemoteDesktop', remote, 'CreateSession')
    monitor = call(config, '/org/gnome/Mutter/DisplayConfig', config, 'GetCurrentState')[1][0][0][0]
    session_id, = call(remote, session, 'org.freedesktop.DBus.Properties', 'Get',
                       GLib.Variant('(ss)', (remote+'.Session', 'SessionId')))
    capture, = call(screen, '/org/gnome/Mutter/ScreenCast', screen, 'CreateSession',
                    GLib.Variant('(a{sv})', ({'remote-desktop-session-id': GLib.Variant('s', session_id)},)))
    stream, = call(screen, capture, screen+'.Session', 'RecordMonitor', GLib.Variant('(sa{sv})', (monitor, {})))
    streams = []
    subscription = display.bus.signal_subscribe(screen, screen+'.Stream', 'PipeWireStreamAdded', stream, None,
                                                0, lambda *args: streams.append(args[5].unpack()[0]))
    stack.callback(display.bus.signal_unsubscribe, subscription)
    call(remote, session, remote+'.Session', 'Start')
    stack.callback(call, remote, session, remote+'.Session', 'Stop')

    def ready():
        context = GLib.MainContext.default()
        while context.pending():
            context.iteration(False)
        return streams

    video, = wait_for(ready, 8, 'The private monitor stream did not start')
    from session import checked_start
    checked_start(stack, ['gst-launch-1.0', '-q', 'pipewiresrc', f'path={video}', '!', 'fakesink'], ROOT/'capture.log')
    call(remote, session, remote+'.Session', 'NotifyPointerMotionAbsolute', GLib.Variant('(sdd)', (stream, 636., 446.)))
    return session, stream


def click_button(display, button, pointer_session):
    from desktop_input import Atspi, GLib

    session, stream = pointer_session

    def move(dx, dy):
        display.call(session, display.service+'.Session', 'NotifyPointerMotionAbsolute',
                     GLib.Variant('(sdd)', (stream, dx, dy)))
        time.sleep(.15)

    def bounds():
        rect = Atspi.Component.get_extents(button, Atspi.CoordType.WINDOW)
        return [rect.x, rect.y, rect.width, rect.height]

    display.bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties',
                          'Set', GLib.Variant('(ssv)', ('org.gnome.Shell', 'OverviewActive', GLib.Variant('b', False))),
                          None, display.flags, 3000, None)
    x, y, width, height = bounds()
    assert width > 4 and height > 4
    # Learn the window origin from the product's actual client coordinates.
    mx, my = 640, 450
    move(mx, my)
    for _ in range(5):
        point, clicks = pointer_state()
        assert point and not clicks, 'No pointer on the original editor'
        dx, dy = x+width/2-point[0], y+height/2-point[1]
        if abs(dx) <= 2 and abs(dy) <= 2:
            break
        mx, my = mx+dx, my+dy
        move(mx, my)
    else:
        raise RuntimeError('Pointer did not reach the requested button')
    assert bounds() == [x, y, width, height]
    for down in (True, False):
        display.call(session, display.service+'.Session', 'NotifyPointerButton',
                     GLib.Variant('(ib)', (0x110, down)))
        time.sleep(.12)
    _, clicks = pointer_state()
    assert clicks == [dict(point=point, button=0x110, state=v) for v in (1, 0)]
    return dict(buttonBounds=[x, y, width, height], clicks=clicks)


def exercise(stack, display, spec):
    from desktop_input import Atspi, GLib, nodes
    from session import checked_start, wait_for
    from gnome_desktop import DesktopPeer, desktop_worker_pids
    from gnome_tray_restart import invoke, prepare, tray_menu

    pointer_session = pointer_input(stack, display)
    peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), DesktopPeer))
    peer.uploads, peer.assignments = [], []
    peer.http_log, peer.vanish_after_checks = ROOT/'peer.log', 0
    thread = threading.Thread(target=peer.serve_forever)
    thread.start()
    stack.callback(thread.join)
    stack.callback(peer.shutdown)
    prepare(EXE, PROFILE, MEDIA, peer, f'http://127.0.0.1:{peer.server_port}/api')
    entered, release, _ = peer.permission_gate
    yaml = PROFILE/'active/config.yaml'
    saved = digest(yaml)
    env = dict(os.environ, WAYLAND_DEBUG='client', HTTPS_PROXY='http://127.0.0.1:9', NO_PROXY='127.0.0.1')
    app = checked_start(stack, [EXE, '--profile', PROFILE], TRACE, env=env)
    stack.callback(release.set)

    def workers(verb):
        return list(desktop_worker_pids(app.pid, (verb,)))

    def button(label):
        def find():
            assert app.poll() is None, 'The editor exited during the pending check'
            try:
                return next((n for n in nodes(app.pid) if n.get_name() == label and
                             n.get_role_name() in ('button', 'push button')), None)
            except GLib.Error:
                return None
        return wait_for(find, 8, 'Missing '+label)

    def call(service, path, interface, method, params=None):
        return display.bus.call_sync(service, path, interface, method, params, None, display.flags, 3000, None).unpack()

    def pin(pid):
        fd = os.pidfd_open(pid)
        stack.callback(os.close, fd)
        assert Path(f'/proc/{pid}/exe').samefile(EXE.with_name(WORKER))
        return fd

    wait_for(display.poll, 20, 'No mapped editor')
    assert entered.wait(12), 'Saved permissions did not reach the delayed probe'
    first, = workers(b'watch')
    checker, = workers(b'check')
    watcher_fd, check_fd = pin(first), pin(checker)
    paused_scan = spec['pausedScan']
    restart_control = spec['control'] and not paused_scan
    stop = button('Stop watching')
    if paused_scan:
        assert Atspi.Action.do_action(stop, 0)
    else:
        with tray_menu(app.pid, display.bus, call) as (menu_click, menu, _):
            menu_click('Quit')
    assert select.select([watcher_fd], [], [], 8)[0] and not workers(b'watch')
    start = button(START)
    states = sorted(state.value_nick for state in start.get_state_set().get_states())
    assert ('enabled' in states) == ('sensitive' in states) == (paused_scan or restart_control), states
    scan_states = {}
    target = start
    if paused_scan:
        target = button(SCAN)
        held = sorted(state.value_nick for state in target.get_state_set().get_states())
        assert ('enabled' in held) == ('sensitive' in held) == spec['control'], held
        scan_states['held'] = held
    assert workers(b'check') == [checker] and not select.select([check_fd], [], [], 0)[0]
    photo = MEDIA/('after-stop.jpg' if paused_scan else 'after-quit.jpg')
    photo.write_bytes(PHOTO)
    pointer = click_button(display, target, pointer_session)
    replacement = None
    if restart_control:
        replacement, = wait_for(lambda: workers(b'watch'), 5, 'The control did not restart')
        assert replacement != first
        replacement_fd = pin(replacement)
        wait_for(lambda: peer.assignments == ['synthetic-photo-id'], 10, 'No upload from the restarted control')
    else:
        assert not workers(b'watch') and not workers(b'scan') and not peer.uploads and button(START)
    assert app.poll() is None and workers(b'check') == [checker]
    assert not release.is_set() and not select.select([check_fd], [], [], 0)[0]
    release.set()
    assert select.select([check_fd], [], [], 8)[0], 'The saved check did not stop'
    if paused_scan:
        def enabled_scan():
            scan = button(SCAN)
            current = sorted(state.value_nick for state in scan.get_state_set().get_states())
            if {'enabled', 'sensitive'} <= set(current):
                scan_states['released'] = current
                return scan
        scan = wait_for(enabled_scan, 8, 'Scan did not become available after the check')
        assert not workers(b'watch') and not peer.uploads and not peer.assignments
        assert Atspi.Action.do_action(scan, 0)
        wait_for(lambda: peer.assignments == ['synthetic-photo-id'], 12, 'Missing manual scan upload')
        wait_for(lambda: not workers(b'scan'), 8, 'Manual scan did not finish')
        assert not workers(b'watch')
        with tray_menu(app.pid, display.bus, call) as (menu_click, menu, _):
            menu_click('Quit')
    elif restart_control:
        # The old process needs a separate Stop after the unwanted restart.
        assert workers(b'watch') == [replacement]
        assert Atspi.Action.do_action(button('Stop watching'), 0)
        assert select.select([replacement_fd], [], [], 8)[0]
    assert app.wait(timeout=12) == 0
    wait_for(lambda: not display.poll(), 6, 'The original editor did not disappear')
    assert [event['event'] for event in display.events] == ['map', 'unmap']
    # The disposable namespace has no system journal. The editor's ordinary
    # fallback appends this diagnosis to records saved in the private profile.
    fallback = ' System log unavailable. Saved in this profile.'
    activity = [line.removesuffix(fallback) for line in invoke(EXE, PROFILE, 'describe')['activity']]
    starts = sum(line.endswith('Folder monitoring started.') for line in activity)
    stops = sum(line.endswith('Folder monitoring stopped.') for line in activity)
    assert starts == stops == (2 if restart_control else 1), (starts, stops)
    assert digest(yaml) == saved and photo.read_bytes() == PHOTO
    checks = [line for line in peer.http_log.read_text().splitlines() if line.startswith('PATCH /api/albums/not-a-valid-id ')]
    assert len(checks) == 1 and checks[0].split()[2] == '200'
    transferred = paused_scan or restart_control
    assert peer.uploads == ([PHOTO] if transferred else [])
    assert peer.assignments == (['synthetic-photo-id'] if transferred else [])
    with closing(sqlite3.connect((PROFILE/'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as db:
        rows = db.execute('SELECT relative_path, asset_id FROM sync_entries').fetchall()
    assert rows == ([(photo.name, 'synthetic-photo-id')] if transferred else [])
    return dict(inputs=spec, protocol='Wayland', desktop=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                trayQuit=menu, editorPid=app.pid, originalWatcherPid=first, checkPid=checker, checkHeldThroughClick=True,
                startButtonStates=states, scanButtonStates=scan_states, pointer=pointer,
                replacementPid=replacement, extraStopNeeded=bool(replacement),
                watchStarts=starts, watchStops=stops, configSha256=saved, unchangedPhotoSha256=digest(photo),
                uploads=len(peer.uploads), mappings=rows, quitExit=app.returncode, events=display.events)


def session():
    if not __debug__ or Path(__file__) != Path('/prototype/gnome_quit_check.py'):
        raise RuntimeError('Use the isolated launcher with assertions enabled')
    spec = json.loads((ROOT/'inputs.json').read_bytes())
    if (Path.home() != Path('/tmp/home') or os.environ['XDG_RUNTIME_DIR'] != '/tmp/runtime'
            or os.environ['DBUS_SESSION_BUS_ADDRESS'] != 'unix:path=/tmp/session-bus'
            or 'DISPLAY' in os.environ or {n for _, n in socket.if_nameindex()} != {'lo'}
            or any(os.readlink('/proc/self/ns/'+k) == spec['namespaces'][k] for k in NAMESPACES)
            or any(digest(Path('/app')/f) != spec['files'][f] for f in (EDITOR, WORKER))):
        raise RuntimeError('Expected the verified pair on a private GNOME desktop')
    os.umask(0o077)
    for path in (Path('/tmp/home'), Path('/tmp/runtime'), MEDIA):
        path.mkdir(mode=0o700)
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
    sys.path[:0] = ['/gui', '/driver']
    from desktop_input import Atspi, GLib
    from session import checked_start, wait_for
    from wayland import WaylandObserver
    from wayland_input import prepare_shell
    with ExitStack() as stack:
        checked_start(stack, ['dbus-daemon', '--session', '--nofork', '--nopidfile',
                              '--address=unix:path=/tmp/session-bus'], ROOT/'dbus.log')
        wait_for(lambda: Path('/tmp/session-bus').is_socket(), 5, 'Missing private session bus')
        prepare_shell(stack, False, False, None)
        checked_start(stack, ['pipewire'], ROOT/'pipewire.log')
        wait_for(lambda: Path('/tmp/runtime/pipewire-0').is_socket(), 6, 'PipeWire startup')
        checked_start(stack, ['wireplumber'], ROOT/'wireplumber.log')
        display = WaylandObserver(stack, shell=True, window_title='Immich Folder Watch')
        wait_for(lambda: 'GNOME Shell started at ' in display.log.read_text(errors='replace'), 20, 'GNOME startup')
        display.bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties',
                              'Set', GLib.Variant('(ssv)', ('org.gnome.Shell', 'OverviewActive', GLib.Variant('b', False))),
                              None, display.flags, 3000, None)
        subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.a11y.Bus', '--object-path', '/org/a11y/bus',
                        '--method', 'org.freedesktop.DBus.Properties.Set', 'org.a11y.Status', 'IsEnabled', '<true>'], check=True)
        Atspi.set_timeout(1500, 2500)
        if spec['traylessRestore']:
            import gnome_trayless_restore
            assert digest(Path(gnome_trayless_restore.__file__)) == spec['restoreSha256']
            result = gnome_trayless_restore.exercise(stack, display, spec)
        else:
            result = exercise(stack, display, spec)
    write(ROOT/'result.json', result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path)
    parser.add_argument('--output', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--paused-scan', action='store_true', help='Stop watching, then check Scan once before and after the reply.')
    mode.add_argument('--trayless-restore', action='store_true', help='Restore a minimized X11 editor before starting the tray host.')
    parser.add_argument('--control', action='store_true', help='Use 5f8f3644 for Quit or a83ecf87 for paused scan or trayless restore.')
    parser.add_argument('--session', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.session:
        session()
    elif not args.exe or not args.output:
        parser.error('Pass --exe and a new --output directory.')
    else:
        isolated(args.exe.resolve(strict=True), args.output.resolve(), args.control, args.paused_scan, args.trayless_restore)

"""Activate the same Wayland editor while its native Close is still pending."""
import argparse
from contextlib import closing, ExitStack
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import select
import signal
import socket
import sqlite3
import ssl
import subprocess
import sys
import threading
import time

from gnome_ime import EDITOR, WORKER, NAMESPACES, digest, write

ROOT = Path('/qa')
OBJECT = '/io/github/voltkraft/ImmichFolderWatch/Prototype'
INTERFACE = 'org.freedesktop.Application'
DBUS = 'org.freedesktop.DBus'
FIELD = 'Immich album'


def isolated(exe, out, control):
    qa = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(qa/'performance'))
    from linux import namespace

    if exe.name != EDITOR:
        raise ValueError('Pass the ordinary Immich Folder Watch editor next to its worker.')
    files = {f: digest(exe.parent/f) for f in (EDITOR, WORKER)}
    spec = dict(control=control, files=files,
                namespaces={key: os.readlink('/proc/self/ns/'+key) for key in NAMESPACES})
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    write(out/'inputs.json', spec)
    cmd = namespace(out, exe.parent, None, desktop_spike=True)
    cmd = cmd[:cmd.index('--chdir')]
    # Local debug directories can contain unrelated binaries. Expose only this pair.
    index = cmd.index('/app')
    cmd[index-2:index+1] = ['--dir', '/app']
    for name in files:
        cmd.extend(['--ro-bind', str(exe.parent/name), '/app/'+name])
    roots = next(Path(p).resolve() for p in (ssl.get_default_verify_paths().cafile,
                 '/etc/ssl/cert.pem', '/etc/ssl/certs/ca-certificates.crt') if p and Path(p).is_file())
    cmd += ['--ro-bind', str(qa/'gui'), '/gui', '--ro-bind', str(qa/'prototype'), '/prototype',
            '--ro-bind', str(roots), '/trust.pem', '--setenv', 'SSL_CERT_FILE', '/trust.pem',
            '--unsetenv', 'DISPLAY', '--setenv', 'XDG_RUNTIME_DIR', '/tmp/runtime',
            '--setenv', 'WAYLAND_DISPLAY', 'ifw-test', '--setenv', 'XDG_CURRENT_DESKTOP', 'GNOME',
            '--setenv', 'XDG_SESSION_TYPE', 'wayland', '--setenv', 'GIO_USE_VFS', 'local',
            '--setenv', 'GSETTINGS_BACKEND', 'keyfile', '--setenv', 'ATSPI_DBUS_IMPLEMENTATION', 'dbus-daemon',
            '--chdir', '/qa', '--', 'python3', '-B', '/prototype/gnome_rapid_activation.py', '--session']
    with (out/'session.log').open('w') as log:
        subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
    print((out/'result.json').read_text())


def pair(bus, app, exe, wait_for):
    from desktop_input import Gio, GLib

    def query(method, name=None):
        args = None if name is None else GLib.Variant('(s)', (name,))
        return bus.call_sync(DBUS, '/org/freedesktop/DBus', DBUS, method, args, None,
                             Gio.DBusCallFlags.NONE, 3000, None).unpack()[0]

    name, = [s for s in query('ListNames') if s.startswith('io.github.voltkraft.ImmichFolderWatch.Prototype.p')]
    owner = query('GetNameOwner', name)
    replies = {}

    def completed(connection, result, action):
        try:
            replies[action] = connection.call_finish(result).unpack()
        except GLib.Error as error:
            replies[action] = str(error)

    def answered():
        context = GLib.MainContext.default()
        while context.pending():
            context.iteration(False)
        return len(replies) == 2

    # Pin the child before consulting /proc. Never signal a PID from the bus.
    with ExitStack() as stack:
        fd = os.pidfd_open(app.pid)
        stack.callback(os.close, fd)
        proc = Path('/proc')/str(app.pid)
        if (app.poll() is not None or not (proc/'exe').samefile(exe)
                or f'PPid:\t{os.getpid()}' not in (proc/'status').read_text().splitlines()
                or query('GetConnectionUnixProcessID', owner) != app.pid):
            raise RuntimeError('The D-Bus target is not the private editor child.')
        try:
            signal.pidfd_send_signal(fd, signal.SIGSTOP)
            stopped = wait_for(lambda: os.waitid(os.P_PIDFD, fd, os.WSTOPPED | os.WNOHANG),
                               3, 'Editor did not stop')
            assert stopped.si_code == os.CLD_STOPPED and stopped.si_status == signal.SIGSTOP
            for action in ('close', 'open'):
                bus.call(owner, OBJECT, INTERFACE, 'ActivateAction', GLib.Variant('(sava{sv})', (action, [], {})),
                         GLib.VariantType.new('()'), Gio.DBusCallFlags.NO_AUTO_START, 8000, None,
                         completed, action)
            # Round-trip on the very same connection. The bus must have routed
            # both requests before the compositor client can submit another frame.
            if query('GetNameOwner', name) != owner:
                raise RuntimeError('Editor election changed before the second request.')
        finally:
            signal.pidfd_send_signal(fd, signal.SIGCONT)
    wait_for(answered, 10, 'Missing activation replies')
    if replies != {'close': (), 'open': ()}:
        raise RuntimeError(f'Unsuccessful activation pair {replies}')
    return name, owner, query


def replacement(events):
    # A recreated client can reuse a surface number after destroying it.
    # Mutter may also see the new map before the old unmap on a second connection.
    if len(events) != 3 or events[0]['event'] != 'map':
        return False
    old = events[0]['surface']
    if events[1]['event'] == 'unmap':
        return events[1]['surface'] == old and events[2]['event'] == 'map'
    return (events[1]['event'] == 'map' and events[1]['surface'] != old
            and events[2]['event'] == 'unmap' and events[2]['surface'] == old)


def trial(stack, spec):
    from desktop_input import Atspi, GLib, nodes, tap
    from session import checked_start, wait_for
    from wayland import WaylandObserver
    from wayland_input import prepare_shell
    from gnome_desktop import DesktopPeer, desktop_worker_pids
    from worker_flow import KEY, PHOTO

    checked_start(stack, ['dbus-daemon', '--session', '--nofork', '--nopidfile', '--address=unix:path=/tmp/session-bus'],
                  ROOT/'dbus.log')
    wait_for(lambda: Path('/tmp/session-bus').is_socket(), 5, 'Missing private session bus')
    prepare_shell(stack, False, False, None)
    display = WaylandObserver(stack, shell=True, window_title='Immich Folder Watch')
    wait_for(lambda: 'GNOME Shell started at ' in display.log.read_text(errors='replace'), 20, 'GNOME startup')
    display.bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties',
                          'Set', GLib.Variant('(ssv)', ('org.gnome.Shell', 'OverviewActive', GLib.Variant('b', False))),
                          None, display.flags, 3000, None)
    subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.a11y.Bus', '--object-path', '/org/a11y/bus',
                    '--method', 'org.freedesktop.DBus.Properties.Set', 'org.a11y.Status', 'IsEnabled', '<true>'], check=True)
    Atspi.set_timeout(1500, 2500)
    peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), DesktopPeer))
    peer.uploads, peer.albums, peer.assignments = [], [], []
    peer.http_log, peer.vanish_after_checks = ROOT/'peer.log', 0
    thread = threading.Thread(target=peer.serve_forever)
    thread.start()
    stack.callback(thread.join)
    stack.callback(peer.shutdown)
    exe, worker = Path('/app')/EDITOR, Path('/app')/WORKER
    profile, media = Path('/tmp/profile'), Path('/tmp/media')

    def invoke(verb, draft=None):
        result = subprocess.run([worker, '--profile', profile, verb], input=json.dumps(draft) if draft else '',
                                capture_output=True, encoding='utf-8', check=True, timeout=15)
        return json.loads(result.stdout)

    draft = invoke('describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY, allowInsecureHttp=True,
                 localization=dict(draft['localization'], language='en'), batchIntervalSeconds=1,
                 sources=[dict(path=str(media), mode='uploadAll', albumName='', extensions=['.jpg'])])
    invoke('save', draft)
    yaml = profile/'active/config.yaml'
    saved = digest(yaml)
    app = checked_start(stack, [exe, '--profile', profile], ROOT/'editor.log')

    def find(label, entry=False):
        assert app.poll() is None, 'Editor exited unexpectedly'
        try:
            return next((n for n in nodes(app.pid) if n.get_name() == label and
                         (not entry or n.get_role_name() in ('text', 'entry'))), None)
        except GLib.Error:
            return None

    def click(label):
        node = wait_for(lambda: find(label), 10, 'Missing '+label)
        if not Atspi.Action.do_action(node, 0):
            raise RuntimeError('Rejected '+label)

    def album():
        item = find(FIELD, True)
        return Atspi.Text.get_text(item, 0, -1) if item else None

    def watchers():
        return list(desktop_worker_pids(app.pid, (b'watch',)))

    wait_for(display.poll, 20, 'No mapped editor')
    display.focus_for_input()
    first, = wait_for(watchers, 25, 'Missing initial watcher')
    watcher_fd = os.pidfd_open(first)
    stack.callback(os.close, watcher_fd)
    assert Path(f'/proc/{first}/exe').samefile(worker)
    click('Folders')
    field = wait_for(lambda: find(FIELD, True), 10, 'No album field')
    assert album() == ''
    try:
        Atspi.Component.grab_focus(field)
    except GLib.Error:
        pass
    for _ in range(25):
        time.sleep(.15)
        item = find(FIELD, True)
        if item and item.get_state_set().contains(Atspi.StateType.FOCUSED):
            break
        tap(display, 0xff09)
    else:
        raise RuntimeError('No focus on album field')
    for ch in 'draft':
        tap(display, ord(ch))
        time.sleep(.05)
    wait_for(lambda: album() == 'draft' and find('Unsaved changes'), 6, 'Could not confirm unsaved album')
    assert display.poll() and len(display.events) == 1 and watchers() == [first]
    name, owner, query = pair(display.bus, app, exe, wait_for)
    report = dict(files=spec['files'], control=spec['control'], editorPid=app.pid, watcherPid=first,
                  protocol='Wayland', desktop=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                  successfulActions=['close', 'open'], draftBefore='draft', configSha256=saved)

    def events():
        display.poll()
        return [e['event'] for e in display.events]

    try:
        if spec['control']:
            assert app.wait(timeout=12) == 0
            wait_for(lambda: events() == ['map', 'unmap'] and not display.mapped, 5, 'Expected one closed surface')
            assert not query('NameHasOwner', name) and not peer.uploads and digest(yaml) == saved
            report.update(exitedBeforeQuit=True)
        else:
            def restored():
                assert app.poll() is None, 'The activation pair terminated the editor'
                return display.poll() and replacement(display.events) and len(display.mapped) == 1

            wait_for(restored, 15, 'Missing replacement editor surface')
            current, = display.mapped
            display.focus_for_input()
            wait_for(lambda: album() == 'draft' and find('Unsaved changes'), 8, 'The draft was lost')
            assert query('GetNameOwner', name) == owner and watchers() == [first]
            (media/'reopened.jpg').write_bytes(PHOTO)
            wait_for(lambda: peer.uploads, 18, 'The original watcher did not upload after Open')
            assert (watchers() == [first] and not select.select([watcher_fd], [], [], 0)[0]
                    and album() == 'draft' and digest(yaml) == saved and peer.uploads == [PHOTO])
            display.bus.call_sync(owner, OBJECT, INTERFACE, 'ActivateAction',
                                  GLib.Variant('(sava{sv})', ('quit', [], {})), None, display.flags, 3000, None)
            click('Discard and quit')
            assert app.wait(timeout=15) == 0 and select.select([watcher_fd], [], [], 3)[0]
            wait_for(lambda: not display.poll() and len(display.events) == 4 and
                     display.events[-1]['event'] == 'unmap' and display.events[-1]['surface'] == current,
                     5, 'The editor did not close normally')
            assert not query('NameHasOwner', name) and digest(yaml) == saved and peer.uploads == [PHOTO]
            with closing(sqlite3.connect((profile/'active/sync-state.db').as_uri()+'?mode=ro', uri=True)) as db:
                rows = db.execute('SELECT relative_path, asset_id FROM sync_entries').fetchall()
            assert rows == [('reopened.jpg', 'synthetic-photo-id')]
            report.update(draftAfter='draft', sameWatcher=True, sameOwner=True, uploads=1,
                          mappings=rows, discardedOnQuit=True, exitedBeforeQuit=False)
    finally:
        write(ROOT/'activation.json', dict(report, events=display.events, exitStatus=app.poll()))
    write(ROOT/'result.json', dict(report, events=display.events, exitStatus=app.returncode))


def session():
    spec = json.loads((ROOT/'inputs.json').read_bytes())
    if (not __debug__ or Path.home() != Path('/tmp/home') or os.environ['XDG_RUNTIME_DIR'] != '/tmp/runtime'
            or os.environ['DBUS_SESSION_BUS_ADDRESS'] != 'unix:path=/tmp/session-bus'
            or 'DISPLAY' in os.environ or {n for _, n in socket.if_nameindex()} != {'lo'}
            or any(os.readlink('/proc/self/ns/'+k) == spec['namespaces'][k] for k in NAMESPACES)
            or any(digest(Path('/app')/f) != spec['files'][f] for f in (EDITOR, WORKER))):
        raise RuntimeError('Use the isolated driver with a verified binary pair.')
    for directory in ('/tmp/runtime', '/tmp/home', '/tmp/media'):
        Path(directory).mkdir(mode=0o700)
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
    sys.path[:0] = ['/gui', '/driver']
    with ExitStack() as stack:
        trial(stack, spec)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--control', action='store_true', help='require the original exit before Quit')
    parser.add_argument('--session', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.session:
        return session()
    if not args.exe or not args.output:
        parser.error('--exe and a new --output directory are required')
    isolated(args.exe.resolve(strict=True), args.output.resolve(), args.control)


if __name__ == '__main__':
    main()

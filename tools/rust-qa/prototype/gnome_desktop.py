"""Drive the ordinary paired executables through a disposable GNOME Wayland desktop."""
import argparse
from contextlib import ExitStack, contextmanager
import errno
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import sync_flow
from worker_flow import KEY, PHOTO, Peer

PATCHED_DOCUMENTS_SHA256 = 'd58417869c6961c5ea318744b563ec728fa6101af9e228a83dd332ac371f90b6'


class RefusingReleaseProxy(BaseHTTPRequestHandler):
    """Observe the desktop's TLS tunnel destination without forwarding any traffic."""

    def do_CONNECT(self):
        self.server.attempts.append((self.path, 'x-api-key' in self.headers))
        self.send_error(403)

    def log_message(self, *args):
        pass


class DesktopPeer(Peer):
    def log_request(self, code='-', size='-'):
        key = self.headers.get('x-api-key', '')
        with self.server.http_log.open('a') as out:
            print(self.command, self.path.split('?')[0], code, len(key), key == KEY, file=out)
    def album(self):
        body = self.rfile.read(int(self.headers.get('Content-Length', '0')))
        if self.headers.get('x-api-key') != KEY:
            return self.respond(401, {})
        if self.command == 'GET' and self.path == '/api/albums':
            return self.respond(200, self.server.albums)
        if self.command == 'POST' and self.path == '/api/albums':
            name = json.loads(body).get('albumName')
            if name:
                album = {'id': f'test-album-{len(self.server.albums) + 1}', 'albumName': name}
                self.server.albums.append(album)
                return self.respond(201, album)
        if self.command == 'PUT' and self.path != '/api/albums':
            ids = json.loads(body).get('ids', [])
            self.server.assignments.extend(ids)
            return self.respond(200, [{'id': item, 'success': True} for item in ids])
        return self.respond(400, {})

    def dispatch(self):
        probe = getattr(self.server, 'permission_probe', ('PATCH', '/api/albums/not-a-valid-id'))
        if (self.command, self.path) == probe:
            gate = getattr(self.server, 'permission_gate', None)
            if gate:
                entered, resume, status = gate
                entered.set()
                if not resume.wait(getattr(self.server, 'permission_gate_timeout', 8)):
                    return self.respond(503, {})
                if status != 200:
                    self.rfile.read(int(self.headers.get('Content-Length', 0)))
                    return self.respond(status, {})
        if getattr(self.server, 'tray_offline', False) and self.path in ('/api/server/ping', '/api/server-info/ping', '/api/server-info'):
            return self.respond(503, {})
        if self.command == 'POST' and self.path == '/api/assets' and hasattr(self.server, 'reject') and self.server.reject.is_set():
            from upload_new_stop import UploadPeer
            return UploadPeer.do_POST(self)
        if self.command == 'POST' and self.path == '/api/assets' and getattr(self.server, 'hold_upload', False):
            self.server.upload_started.set()
            if not self.server.release_upload.wait(20):
                return self.respond(503, {})
        if self.headers.get('x-api-key') == 'valid-during-initial-check-only':
            if self.path == '/api/server/ping':
                self.server.transient_checks += 1
            if self.server.transient_checks == 1:
                self.headers.replace_header('x-api-key', KEY)
        if self.command == 'PATCH' and self.path == '/api/albums/not-a-valid-id' and self.server.vanish_after_checks:
            self.server.vanish_after_checks -= 1
            if self.server.vanish_after_checks == 0:
                self.server.vanish_source.rename(self.server.vanish_source.with_suffix('.moved'))
        if self.path == '/api/albums' or any(self.path == '/api/albums/' + a['id'] + '/assets' for a in self.server.albums):
            self.album()
        else:
            Peer.do_GET(self)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = dispatch


def role_matches(role, allowed):
    # AT-SPI role 43 is "push button" on Ubuntu 24.04 and "button" on
    # newer releases. Keep toggles, radio buttons and check boxes distinct.
    return role in allowed or (role == 'push button' and 'button' in allowed)


def wait_for(callback, description, timeout=18):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        value = callback()
        if value:
            return value
        time.sleep(0.1)
    raise RuntimeError(f'Timed out waiting for {description}')


def observe_menu_change(bus, call, owner, select, Gio, GLib):
    """Match the reopened editor's language switch to its own DBusMenu signal and layout."""
    menu, = call(owner, '/StatusNotifierItem', 'org.freedesktop.DBus.Properties', 'Get',
                 GLib.Variant('(ss)', ('org.kde.StatusNotifierItem', 'Menu')))
    assert menu == '/StatusNotifierItem/Menu'
    interface = 'com.canonical.dbusmenu'

    def layout(labels):
        revision, root = call(owner, menu, interface, 'GetLayout',
                              GLib.Variant('(iias)', (0, 1, ['label', 'enabled', 'visible'])))
        assert root[0] == 0 and len(root[2]) == len(labels)
        for expected, (item, properties, children) in enumerate(root[2], 1):
            assert item == expected and not children
            assert properties['enabled'] is True and properties['visible'] is True
            assert properties['label'] == labels[item - 1]
        return revision

    signals = []

    def changed(connection, sender, path, iface, name, parameters):
        # Check outside the callback so a failure reaches the test runner.
        signals.append((sender, path, iface, name, parameters))

    def received():
        context = GLib.MainContext.default()
        while context.pending():
            context.iteration(False)
        return signals

    subscription = bus.signal_subscribe(owner, interface, 'LayoutUpdated', menu, None,
                                        Gio.DBusSignalFlags.NONE, changed)
    try:
        before = layout(['Open GUI', 'Restart', 'Quit'])
        select('Language', 'Deutsch')
        (sender, path, iface, name, arguments), = wait_for(received, 'tray menu language signal', 5)
        assert (sender, path, iface, name) == (owner, menu, interface, 'LayoutUpdated')
        assert arguments.get_type_string() == '(ui)'
        revision, parent = arguments.unpack()
        assert parent == 0 and revision == (before + 1) % (1 << 32)
        after = layout(['GUI öffnen', 'Neustart', 'Beenden'])
        assert after == revision
        return dict(path=menu, englishRevision=before, signalRevision=revision,
                    parent=parent, germanRevision=after)
    finally:
        bus.signal_unsubscribe(subscription)


def child_processes(parent, proc):
    # The per-thread children file requires CONFIG_PROC_CHILDREN or
    # CONFIG_CHECKPOINT_RESTORE. Minimal kernels still expose PPid in status.
    tasks = proc / str(parent) / 'task'
    if (tasks / str(parent) / 'children').exists():
        for children in tasks.glob('*/children'):
            try:
                for pid in children.read_text().split():
                    yield proc / pid
            except FileNotFoundError:
                continue
    else:
        expected = f'PPid:\t{parent}'.encode()
        for path in proc.glob('[0-9]*'):
            try:
                if expected in (path / 'status').read_bytes().splitlines():
                    yield path
            except (FileNotFoundError, ProcessLookupError):
                continue


def desktop_worker_pids(parent, verbs, proc=Path('/proc')):
    for path in child_processes(parent, proc):
        try:
            if (path / 'exe').resolve().name == 'immich-folder-watch-worker':
                arguments = (path / 'cmdline').read_bytes().split(b'\0')
                if any(v in arguments for v in verbs):
                    yield int(path.name)
        except (FileNotFoundError, ProcessLookupError):
            continue


def private_trial(exe, output, work, check_autostart, check_chooser, check_grant_label, patched_documents, check_tray, real_server=False, check_startup_settings=False, check_permission_draft=False, check_album_failure=False, check_final_inventory=False, check_logs=False, large_deletion=None, large_unassign=None, mixed_delete=None, duplicate_names=None, duplicate_albums=None, imported_exclusions=None, new_folder_scope=None, filter_entry=None, overlapping_uploads=None, first_folder_album=None, named_mirror=False, library_mirror=False, scan_revision=None, key_display=None, key_import=None, upload_clock=None, cleanup_retry=None, check_appearance=False, pending_filters=None, remote_dates=False, missing_album=None, queue_order=None, download_space=None, paired=None, failure_notification=None, folder_removal=False, large_upload_folder=False, three_modes=False, https_first=False):
    import gi
    gi.require_version('Atspi', '2.0')
    from gi.repository import Atspi, Gio, GLib
    profile, media = work / 'synthetic-profile', work / ('Synthetic media folder' if check_chooser else 'synthetic-media')
    media.mkdir()
    if key_display:
        evidence = output
        output = work / 'key-display-diagnostics'
        output.mkdir(mode=0o700)
    reports = {}
    sensitive = [KEY, sync_flow.KEY]
    children = []
    trust = None
    if https_first:
        from gnome_https import TrustView
        trust = TrustView(work)
    def run(args, filename):
        env = desktop_env if args[0] == str(exe) else os.environ
        if trust and args[0] == str(exe):
            args = trust.launch(args)
        with (output / filename).open('w') as log:
            child = subprocess.Popen(args, stdout=log, stderr=subprocess.STDOUT, env=env)
        children.append(child)
        return child

    def stop(child):
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=6)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)

    with ExitStack() as stack:
        stack.callback(lambda: [stop(c) for c in reversed(children)])
        if large_deletion or large_unassign:
            import gnome_large_deletion
            peer = gnome_large_deletion.prepare(stack, exe, profile, media)
        elif duplicate_albums:
            import gnome_duplicate_album_titles
            peer = gnome_duplicate_album_titles.prepare(stack, exe, profile, media)
        elif duplicate_names:
            import gnome_duplicate_names
            peer = gnome_duplicate_names.prepare(stack, exe, profile, media)
        elif mixed_delete:
            import gnome_mixed_mode_delete
            peer = gnome_mixed_mode_delete.prepare(stack, exe, profile, media)
        elif failure_notification in ('pending-scan', 'pending-scan-control'):
            import gnome_scan_notification as gnome_failure_notification
            peer = gnome_failure_notification.prepare(stack, exe, profile, media)
        elif failure_notification and failure_notification not in ('open', 'previous'):
            import gnome_access_notification
            peer = gnome_access_notification.prepare(stack, exe, profile, media)
        elif failure_notification:
            import gnome_failure_notification
            peer = gnome_failure_notification.prepare(stack, exe, profile, media)
        elif missing_album:
            import gnome_missing_album
            peer = gnome_missing_album.prepare(stack, exe, profile, media, missing_album)
            initial_album_scan = gnome_missing_album.worker_scan(exe, profile, missing_album == 'previous')
        elif remote_dates:
            import remote_timestamps
            peer = stack.enter_context(remote_timestamps.receiver())
            remote_timestamps.download_order.Session(exe.with_name('immich-folder-watch-worker'), work, peer,
                                                    [media], batch=1, selection=('One',))
            remote_timestamps.populate(peer)
            profile = work / 'profile'
        elif check_album_failure:
            import gnome_album_poll
            peer, failed_upload = gnome_album_poll.prepare(stack, exe, profile, media)
        elif overlapping_uploads:
            import gnome_overlapping_uploads
            peer = gnome_overlapping_uploads.prepare(stack, exe, profile, media)
        elif imported_exclusions:
            import gnome_exclusions
            from unicode_filters import FilterPeer
            peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), FilterPeer))
            peer.uploads, peer.rejected_key_requests = [], 0
            threading.Thread(target=peer.serve_forever, daemon=True).start()
            stack.callback(peer.shutdown)
            filter_trial = gnome_exclusions.prepare(exe, profile, imported_exclusions, peer)
        elif key_display:
            import gnome_key_display
            trial = gnome_key_display.prepare(stack, exe, profile, media, key_import)
        elif folder_removal in ('rejection', 'rejection-control'):
            import gnome_folder_rejection
            peer = gnome_folder_rejection.prepare(stack, exe, profile, media)
        elif folder_removal or scan_revision in ('folder-reorder', 'folder-reorder-control'):
            import gnome_folder_selection
            peer = gnome_folder_selection.prepare(stack, exe, profile, media)
        elif scan_revision:
            import gnome_scan_revision
            peer, second = gnome_scan_revision.prepare(stack, exe, profile, media)
        elif check_logs in ('realtime-history', 'realtime-history-control'):
            from gnome_realtime_history import AlbumTrial
            realtime_trial = AlbumTrial(stack, exe, profile, media)
            sensitive.extend((realtime_trial.token, realtime_trial.scoped, realtime_trial.all_access))
        elif check_logs == 'connection-details':
            import connection_details
            import gnome_connection_details
            from gnome_logs import invoke
            sensitive.append(connection_details.PRIVATE_BODY)
            recovered = work / 'recovered'
            peer = stack.enter_context(connection_details.receiver(recovered))
            connection_details.prepare(lambda verb, draft=None: invoke(exe, profile, verb, draft), peer, media, 'de')
        elif not real_server and not (queue_order or download_space or paired):
            peer_type = DesktopPeer
            if filter_entry or pending_filters:
                from unicode_filters import FilterPeer
                class DesktopFilterPeer(DesktopPeer, FilterPeer):
                    """Use the ordinary album routes and a distinct asset ID for each filtered original."""
                peer_type = DesktopFilterPeer
            peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), peer_type))
            peer.uploads, peer.albums, peer.assignments = [], [], []
            peer.rejected_key_requests = 0
            peer.http_log = output / "peer.log"
            peer.transient_checks = 0
            peer.vanish_after_checks = 0
            threading.Thread(target=peer.serve_forever, daemon=True).start()
            stack.callback(peer.shutdown)
            url = f'http://127.0.0.1:{peer.server_port}/api'
        socket = Path(os.environ['XDG_RUNTIME_DIR']) / 'ifw-gnome'
        os.environ.update(WAYLAND_DISPLAY=socket.name, DBUS_SYSTEM_BUS_ADDRESS=os.environ['DBUS_SESSION_BUS_ADDRESS'])
        # The private bus was started before the virtual display was named.
        # Its activated portal backends must connect to this display too.
        subprocess.run(['dbus-update-activation-environment', 'WAYLAND_DISPLAY', 'DBUS_SYSTEM_BUS_ADDRESS'], check=True)
        proxy = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), RefusingReleaseProxy))
        proxy.attempts = []
        threading.Thread(target=proxy.serve_forever, daemon=True).start()
        stack.callback(proxy.shutdown)
        address = f'http://127.0.0.1:{proxy.server_port}'
        desktop_env = dict(os.environ, https_proxy=address, HTTPS_PROXY=address)
        if remote_dates:
            desktop_env['TZ'] = 'Europe/Berlin'
        for schema, key_name in [('org.gnome.desktop.interface', 'enable-hot-corners'), ('org.gnome.desktop.interface', 'enable-animations'), ('org.gnome.desktop.notifications', 'show-banners')]:
            subprocess.run(['gsettings','set',schema,key_name,'false'],check=True)
        # Start the private accessibility bus with AT-SPI enabled, before
        # GNOME Shell or the editor can cache a disabled toolkit setting.
        subprocess.run(['gsettings', 'set', 'org.gnome.desktop.interface', 'toolkit-accessibility', 'true'], check=True)
        run(['pipewire'], 'pipewire.log')
        wait_for((socket.parent / 'pipewire-0').is_socket, 'private PipeWire socket')
        run(['wireplumber'], 'wireplumber.log')
        shell = run(['gnome-shell', '--wayland', '--headless', '--no-x11', '--virtual-monitor=1024x768',
                     '--wayland-display=' + socket.name], 'gnome-shell.log')
        wait_for(socket.is_socket, 'GNOME compositor socket')
        # Mutter accepts connections before the Shell finishes initializing
        # accessibility and the overview on GNOME 46. A software-rendered
        # Shell 51 took 22 seconds to start on the two-CPU test account.
        wait_for(lambda: 'GNOME Shell started at ' in (output / 'gnome-shell.log').read_text(errors='replace'),
                 'GNOME Shell initial startup', timeout=45)
        subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.a11y.Bus', '--object-path', '/org/a11y/bus',
                        '--method', 'org.freedesktop.DBus.Properties.Set', 'org.a11y.Status', 'IsEnabled', '<true>'], check=True)
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        remote = 'org.gnome.Mutter.RemoteDesktop'
        def command(path, interface, verb, arguments=None):
            return bus.call_sync(remote, path, interface, verb, arguments, None, Gio.DBusCallFlags.NONE, 2000, None).unpack()
        def open_input():
            try:
                return command('/org/gnome/Mutter/RemoteDesktop', remote, 'CreateSession')[0]
            except GLib.Error:
                return None
        session = wait_for(open_input, 'Mutter remote input session')
        def key(code, down):
            command(session, remote + '.Session', 'NotifyKeyboardKeysym', GLib.Variant('(ub)', (code, down)))
        def tap(code):
            key(code, True)
            key(code, False)
        screen = 'org.gnome.Mutter.ScreenCast'
        display = 'org.gnome.Mutter.DisplayConfig'
        def call(name, path, iface, method, params=None):
            return bus.call_sync(name, path, iface, method, params, None, Gio.DBusCallFlags.NONE, 3000, None).unpack()
        notify_log = output / 'notifications.log'
        notification_filters = ["type='method_call',interface='org.freedesktop.Notifications',member='Notify'"]
        if failure_notification:
            notification_filters.append("type='signal',interface='org.freedesktop.Notifications',member='ActionInvoked'")
            notification_filters.append("type='signal',interface='org.freedesktop.Notifications',member='NotificationClosed'")
        if failure_notification in ('delivery', 'delivery-control'):
            notification_filters.append("type='error',sender='org.freedesktop.DBus'")
        run(['stdbuf', '-oL', 'dbus-monitor', '--session', *notification_filters], notify_log.name)
        def notification(sender_pid):
            for entry in re.split(r'(?m)(?=^method call )', notify_log.read_text()):
                header = entry.splitlines()[0] if entry else ''
                sender = re.search(r'\bsender=([^ ]+)', header)
                values = re.findall(r'(?m)^   string "([^"]*)"$', entry)
                if (not sender or 'destination=org.freedesktop.Notifications' not in header
                        or len(values) < 4 or values[0] != 'Immich Folder Watch'
                        or values[3] != 'Your requested scan has finished.'):
                    continue
                endpoint, = call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                                 'GetConnectionUnixProcessID', GLib.Variant('(s)', (sender.group(1),)))
                if endpoint == sender_pid:
                    return {'application': values[0], 'title': values[2], 'body': values[3],
                            'busName': sender.group(1), 'process': endpoint}
            return None
        monitor = call(display, '/org/gnome/Mutter/DisplayConfig', display, 'GetCurrentState')[1][0][0][0]
        remote_id, = call(remote, session, 'org.freedesktop.DBus.Properties', 'Get', GLib.Variant('(ss)', (remote + '.Session', 'SessionId')))
        capture, = call(screen, '/org/gnome/Mutter/ScreenCast', screen, 'CreateSession', GLib.Variant('(a{sv})', ({'remote-desktop-session-id': GLib.Variant('s', remote_id)},)))
        stream, = call(screen, capture, screen + '.Session', 'RecordMonitor', GLib.Variant('(sa{sv})', (monitor, {'cursor-mode':GLib.Variant('u',1)})))
        streams = []
        bus.signal_subscribe(screen, screen + '.Stream', 'PipeWireStreamAdded', stream, None, Gio.DBusSignalFlags.NONE,
                             lambda _, __, ___, ____, _____, params: streams.append(params.unpack()[0]))
        command(session, remote + '.Session', 'Start')
        tap(0xffe1)
        def video_node():
            ctx = GLib.MainContext.default()
            while ctx.pending(): ctx.iteration(False)
            return streams
        video, = wait_for(video_node, 'GNOME screen capture node')
        capture_dir = work / 'frames'
        capture_dir.mkdir()
        if not key_display:
            run(['gst-launch-1.0', '-q', 'pipewiresrc', f'path={video}', '!', 'videoconvert', '!', 'pngenc', '!', 'multifilesink', 'max-files=2',
                 'location=' + str(capture_dir / 'frame-%07d.png')], 'screenshots.log')
        def picture(name):
            for image in sorted(capture_dir.glob('*.png'), reverse=True):
                try: data = image.read_bytes()
                except FileNotFoundError: continue
                if data.endswith(b'IEND\xaeB`\x82'):
                    (output / (name + '.png')).write_bytes(data)
                    return True
            return False
        if check_final_inventory:
            import gnome_final_inventory
            roots = gnome_final_inventory.prepare(exe, work, peer)
            profile = work / 'profile'
        if check_logs in ('live', 'snapshot-control', 'connection-history') or check_appearance:
            import gnome_logs
            gnome_logs.prepare(exe, profile, media, url, seed_photo=check_logs != 'connection-history')
        if check_logs in ('native-target', 'native-target-control'):
            import gnome_log_target
            original_log_config = gnome_log_target.prepare(exe, profile, media, url)
        tray_restart = check_permission_draft in ('tray-restart', 'tray-restart-control', 'tray-restart-busy',
                                                 'tray-restart-wal')
        if tray_restart:
            import gnome_tray_restart
            gnome_tray_restart.prepare(exe, profile, media, peer, url, wal=check_permission_draft == 'tray-restart-wal')
            stack.callback(peer.permission_gate[1].set)
        command_line = [str(exe)] if imported_exclusions or key_import else [str(exe), '--profile', str(profile)]
        app = None if queue_order or download_space else run(command_line, 'desktop-first.log')

        def nodes():
            assert app.poll() is None and shell.poll() is None, 'App or GNOME desktop exited'
            ctx = GLib.MainContext.default()
            while ctx.pending():
                ctx.iteration(False)
            queue = [Atspi.get_desktop(0)]
            found = []
            while queue and len(found) < 240:
                item = queue.pop(0)
                if item is None:
                    continue
                item.clear_cache()
                if item.get_role() == Atspi.Role.APPLICATION and item.get_process_id() != app.pid:
                    continue
                found.append(item)
                queue.extend(item.get_child_at_index(i) for i in range(min(80, item.get_child_count())))
            return found
        def control(name, roles=None, prefix=False, *, timeout=18):
            def find():
                try:
                    for item in nodes():
                        if ((item.get_name().startswith(name) if prefix else item.get_name() == name)
                                and (not roles or role_matches(item.get_role_name(), roles))):
                            return item
                except GLib.Error:
                    return None
                return None
            try:
                return wait_for(find, f'{roles or "control"} {name}', timeout)
            except RuntimeError:
                if key_display:
                    raise
                picture('failed')
                tree = [(x.get_role_name(), x.get_name()) for x in nodes()]
                for value in sensitive:
                    tree = [(role, label.replace(value, '[redacted]')) for role, label in tree]
                (output / 'failed-tree.json').write_text(json.dumps(tree, indent=2))
                raise
        def focus_editor():
            # A new GNOME session can finish its initial overview after the application maps.
            for _ in range(3):
                active, = call('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties', 'Get',
                               GLib.Variant('(ss)', ('org.gnome.Shell', 'OverviewActive')))
                if not active:
                    return
                tap(0xff1b)
                time.sleep(.35)
            raise RuntimeError('GNOME overview covered the editor')
        def pointer(node):
            focus_editor()
            from PIL import Image
            wait_for(lambda: picture('placement'), 'window placement frame')
            with Image.open(output / 'placement.png') as image:
                # The virtual monitor contains exactly one product surface. Its dominant color
                # is the opaque egui panel fill, ending at the client-side window decorations.
                color = max(image.getcolors(1024 * 768), key=lambda value: value[0])[1]
                pixels = image.load()
                left = next(x for x in range(image.width) if pixels[x, 505] == color)
                top = next(y for y in range(54, image.height) if pixels[left + 55, y] == color)
            rect = Atspi.Component.get_extents(node, Atspi.CoordType.WINDOW)
            x, y = left + rect.x + rect.width / 2, top + rect.y + rect.height / 2
            with (output / 'pointer.log').open('a') as log:
                print(node.get_name(), left, top, rect.x, rect.y, rect.width, rect.height, x, y, file=log)
            command(session, remote + '.Session', 'NotifyPointerMotionAbsolute', GLib.Variant('(sdd)', (stream, x, y)))
            time.sleep(.2)
            focus_editor()
            for down in (True, False):
                command(session, remote + '.Session', 'NotifyPointerButton', GLib.Variant('(ib)', (0x110, down)))
                time.sleep(.08)
        def click(name):
            node = control(name, ('button', 'toggle button', 'check box', 'radio button'))
            focus_editor()
            assert Atspi.Action.do_action(node, 0), name
            time.sleep(.3)
        def select(name, option):
            node = control(name, ('combo box',))
            assert Atspi.Action.do_action(node, 0), name
            click(option)
        def type_field(name, value, focus_accessible=False):
            roles = ('entry', 'text', 'password text')
            node = control(name, roles)
            for attempt in range(3):
                node = control(name, roles)
                if not (focus_accessible and Atspi.Component.grab_focus(node)):
                    pointer(node)
                time.sleep(.25)
                if not control(name, roles).get_state_set().contains(Atspi.StateType.FOCUSED):
                    continue
                key(0xffe3, True)
                time.sleep(.08)
                tap(ord('a'))
                time.sleep(.08)
                key(0xffe3, False)
                tap(0xff08)
                for ch in value:
                    tap(0xff0d if ch == '\n' else ord(ch))
                    time.sleep(.04)
                time.sleep(.25)
                observed = Atspi.Text.get_text(control(name, roles), 0, -1)
                if name in ('API key', 'API-Schlüssel'):
                    assert value not in observed, 'Accessibility exposed the key'
                    return
                if observed == value:
                    return
            picture('failed-field')
            raise AssertionError(f'Field did not accept keyboard input: {name}')
        def snapshot(name):
            picture(name)
            def current_tree():
                try:
                    return [(n.get_role_name(), n.get_name()) for n in nodes()]
                except GLib.Error:
                    # The native chooser can leave the accessibility bus during enumeration.
                    return None
            result = wait_for(current_tree, name + ' accessible controls')
            assert all(value not in json.dumps(result) for value in sensitive)
            reports[name] = result
            (output / 'screens.json').write_text(json.dumps(reports, indent=2), encoding='utf-8')
        def choose_folder(selected=media, display_path=media):
            def chooser():
                ctx = GLib.MainContext.default()
                while ctx.pending():
                    ctx.iteration(False)
                root = Atspi.get_desktop(0)
                try:
                    for i in range(root.get_child_count()):
                        client = root.get_child_at_index(i)
                        if client is None or client.get_process_id() == app.pid:
                            continue
                        for n in range(client.get_child_count()):
                            top = client.get_child_at_index(n)
                            if top and top.get_name() == 'Choose watched folder':
                                return top
                except GLib.Error:
                    return None
                return None
            click('Choose folder…')
            frame = wait_for(chooser, 'native GNOME folder chooser')
            pid = frame.get_process_id()
            picture('nativeFolderChooser')
            key(0xffe3, True)
            tap(ord('l'))
            key(0xffe3, False)
            time.sleep(.3)
            for char in str(selected):
                tap(ord(char))
                time.sleep(.03)
            tap(0xff0d)
            time.sleep(.8)
            frame = chooser()
            if frame:
                queue = [frame]
                while queue:
                    node = queue.pop(0)
                    if role_matches(node.get_role_name(), ('button',)):
                        if node.get_name() in ('Select', 'Open', 'Choose'):
                            assert Atspi.Action.do_action(node, 0)
                            break
                    queue.extend(filter(None, (node.get_child_at_index(i) for i in range(node.get_child_count()))))
            wait_for(lambda: Atspi.Text.get_text(control('Local folder', ('entry', 'text')), 0, -1) == str(display_path),
                     'selected directory returned by the native chooser')
            return {'chooserProcess': pid, 'selectedDirectory': selected.name, 'editorMatched': True}

        def worker_pids(verbs):
            return desktop_worker_pids(app.pid, verbs)

        def worker_pid(verbs=(b'watch',)):
            return next(worker_pids(verbs), None)

        def editor_unmapped():
            try:
                return all(n.get_role_name() != 'frame' for n in nodes())
            except GLib.Error:
                # AT-SPI can retire a frame between enumeration and the follow-up query.
                return False

        def hide_editor():
            key(0xffe9, True)
            tap(0xffc1)
            key(0xffe9, False)
            wait_for(editor_unmapped, 'original GNOME window to close')

        def show_editor():
            subprocess.run([str(exe), '--profile', str(profile)], env=desktop_env, timeout=12, check=True)
        if tray_restart:
            from types import SimpleNamespace
            def reopen_tray_editor():
                nonlocal app
                app = run(command_line, 'desktop-tray-reopened.log')
                return app
            ui = SimpleNamespace(click=click, control=control, type_field=type_field, wait=wait_for,
                                 workers=lambda verb: sorted(worker_pids((verb,))), snapshot=snapshot, relaunch=reopen_tray_editor)
            if check_permission_draft == 'tray-restart-wal':
                gnome_tray_restart.verify_wal(app, exe, profile, media, peer, output, ui, bus, call)
                return
            gnome_tray_restart.verify(app, exe, profile, media, peer, output, ui, bus, call,
                                      check_permission_draft == 'tray-restart-control',
                                      busy=check_permission_draft == 'tray-restart-busy')
            return
        if failure_notification:
            from types import SimpleNamespace
            def click_screen(x, y):
                command(session, remote + '.Session', 'NotifyPointerMotionAbsolute', GLib.Variant('(sdd)', (stream, x, y)))
                time.sleep(.15)
                for down in (True, False):
                    command(session, remote + '.Session', 'NotifyPointerButton', GLib.Variant('(ib)', (0x110, down)))
                    time.sleep(.08)
            def relaunch():
                nonlocal app
                app = run(command_line, 'desktop-reopened.log')
                return app
            def sender_pid(name):
                return call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                            'GetConnectionUnixProcessID', GLib.Variant('(s)', (name,)))[0]
            ui = SimpleNamespace(click=click, control=control, nodes=nodes, worker_pid=worker_pid, wait=wait_for,
                                 pointer=pointer, hide=hide_editor, hidden=editor_unmapped, key=key, tap=tap,
                                 click_screen=click_screen, picture=picture, open_existing=show_editor, select=select,
                                 relaunch=relaunch, sender_pid=sender_pid)
            if failure_notification == 'retained':
                import gnome_notification_replacement
                gnome_notification_replacement.verify(app, exe, profile, media, peer, shell.pid, output, ui)
            elif failure_notification.startswith(('access-first', 'sync-first')):
                import gnome_distinct_notifications
                gnome_distinct_notifications.verify(app, exe, profile, media, peer, shell.pid, output,
                                                    failure_notification, ui)
            elif failure_notification in ('delivery', 'delivery-control'):
                import gnome_notification_delivery
                gnome_notification_delivery.verify(app, exe, profile, media, peer, shell.pid, output,
                                                   failure_notification == 'delivery-control', ui)
            elif failure_notification == 'access':
                gnome_access_notification.verify(app, exe, profile, media, peer, shell.pid, output, ui)
            else:
                gnome_failure_notification.verify(app, exe, profile, media, peer, shell.pid, output, failure_notification, ui)
            return
        if queue_order or download_space:
            def open_profile(profile, log):
                nonlocal app
                app = run([str(exe), '--profile', str(profile)], log)
                return app
            if download_space:
                import gnome_download_free_space
                if download_space in ('paced', 'repeated-control'):
                    gnome_download_free_space.retry_trial(exe, work, output, download_space == 'repeated-control',
                                                          open_profile, click, nodes, worker_pid, wait_for, GLib.Error)
                else:
                    gnome_download_free_space.verify(exe, work, output, download_space == 'previous', open_profile,
                                                     click, nodes, worker_pid, wait_for, GLib.Error)
            else:
                import gnome_upload_queue_order
                gnome_upload_queue_order.verify(exe, work, output, queue_order, open_profile,
                                               click, nodes, worker_pid, wait_for, GLib.Error, control)
            return
        if check_appearance:
            import gnome_appearance
            gnome_appearance.verify(app, exe, profile, peer, output, control, click, focus_editor,
                                    picture, worker_pid, wait_for)
            return
        if key_display:
            from types import SimpleNamespace
            def reopen_key_app():
                nonlocal app
                app = run(command_line, f'desktop-key-{len(children)}.log')
                return app
            def focus_away():
                marker = work / 'other-window-focus'
                child = run([sys.executable, '-B', gnome_key_display.__file__, '--focus-witness', str(marker)], 'gtk-focus.log')
                wait_for(lambda: marker.with_suffix('.mapped').exists(), 'second native window to appear')
                time.sleep(.4)
                if not marker.exists():
                    key(0xffe9, True)
                    tap(0xff09)
                    key(0xffe9, False)
                wait_for(marker.is_file, 'other native window to hold the keyboard focus')
                def close():
                    still_active = marker.is_file()
                    stop(child)
                    assert still_active, 'The focus witness lost focus before the saved field was checked'
                return close
            def tray_reopen():
                from gnome_tray import Tooltip
                tooltip = Tooltip(bus, app.pid)
                try:
                    call(tooltip.owner, '/StatusNotifierItem', 'org.kde.StatusNotifierItem', 'Activate',
                         GLib.Variant('(ii)', (0, 0)))
                finally:
                    tooltip.close()
            ui = SimpleNamespace(click=click, control=control, nodes=nodes, worker_pid=worker_pid,
                                 focus=focus_editor, key=key, tap=tap, wait=wait_for, relaunch=reopen_key_app,
                                 focus_away=focus_away, tray_reopen=tray_reopen, enter=lambda value: type_field('API key', value, focus_accessible=True))
            gnome_key_display.verify(app, exe, profile, trial, key_display, output, evidence, ui, Atspi)
            return
        if scan_revision or folder_removal:
            from types import SimpleNamespace
            def reopen_scan_app():
                nonlocal app
                app = run(command_line, 'desktop-scan-reopened.log')
                return app
            def field(name):
                return Atspi.Text.get_text(control(name, ('entry', 'text')), 0, -1)
            ui = SimpleNamespace(click=click, control=control, field=field, snapshot=snapshot, wait=wait_for,
                                 worker_pid=worker_pid, relaunch=reopen_scan_app, type=type_field,
                                 key=key, tap=tap)
            if folder_removal:
                import gnome_folder_removal
                if folder_removal == 'watch':
                    gnome_folder_removal.verify(app, exe, profile, media, peer, output, ui)
                elif folder_removal in ('rejection', 'rejection-control'):
                    ui.nodes = nodes
                    ui.sender_pid = lambda name: call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                                                      'GetConnectionUnixProcessID', GLib.Variant('(s)', (name,)))[0]
                    gnome_folder_rejection.verify(app, exe, profile, media, peer, output, ui, folder_removal == 'rejection-control')
                else:
                    gnome_folder_removal.undo(app, exe, profile, media, peer, output, ui, folder_removal == 'undo-control')
            elif scan_revision in ('folder-reorder', 'folder-reorder-control'):
                gnome_folder_selection.verify(app, exe, profile, media, peer, scan_revision == 'folder-reorder-control',
                                             output, ui)
            else:
                gnome_scan_revision.verify(app, exe, profile, media, peer, second, scan_revision, output, ui)
            return
        if imported_exclusions:
            from types import SimpleNamespace
            def reopen_import():
                nonlocal app
                app = run(command_line, 'desktop-import-reopened.log')
                return app
            ui = SimpleNamespace(click=click, control=control, worker_pid=worker_pid, snapshot=snapshot,
                                 wait=wait_for, relaunch=reopen_import, nodes=nodes, access_error=GLib.Error)
            gnome_exclusions.verify(app, exe, profile, filter_trial, peer, output, ui)
            return
        if check_logs:
            from types import SimpleNamespace

            def relaunch(log):
                nonlocal app
                app = run([str(exe), '--profile', str(profile)], log)
                return app

            def displayed_url():
                return Atspi.Text.get_text(control('Immich API URL', ('entry', 'text')), 0, -1)

            def open_locations():
                try:
                    return call('org.freedesktop.FileManager1', '/org/freedesktop/FileManager1',
                                'org.freedesktop.DBus.Properties', 'Get',
                                GLib.Variant('(ss)', ('org.freedesktop.FileManager1', 'OpenLocations')))[0]
                except GLib.Error:
                    return []

            ui = SimpleNamespace(click=click, control=control, type_field=type_field, wait=wait_for, select=select,
                                 snapshot=snapshot, worker_pid=worker_pid, relaunch=relaunch,
                                 log_readers=lambda: sorted(set(worker_pids((b'--follow',)))),
                                 displayed_url=displayed_url, open_locations=open_locations,
                                 hide=hide_editor, show=show_editor)
            if check_logs in ('realtime-history', 'realtime-history-control'):
                realtime_trial.run(app, ui, output, check_logs == 'realtime-history-control')
            elif check_logs == 'connection-details':
                gnome_connection_details.verify(app, exe, profile, peer, media, recovered, output, ui, nodes)
            elif check_logs == 'connection-history':
                gnome_logs.verify_connection_history(app, exe, profile, peer, output, ui)
            elif check_logs in ('native-target', 'native-target-control'):
                gnome_log_target.verify(app, exe, profile, media, peer, output, ui, original_log_config,
                                        check_logs == 'native-target-control')
            else:
                gnome_logs.verify(app, exe, profile, media, peer, output, ui, check_logs)
            return
        if overlapping_uploads:
            gnome_overlapping_uploads.verify(app, exe, profile, media, peer, output, overlapping_uploads == 'duplicate-control',
                                             click, control, wait_for, worker_pid, snapshot)
            return
        if large_deletion:
            gnome_large_deletion.verify(app, exe, profile, media, peer, output, large_deletion,
                                        click, control, wait_for, worker_pid, snapshot)
            return
        if large_unassign:
            import gnome_large_album_unassign
            gnome_large_album_unassign.verify(app, exe, profile, media, peer, output, large_unassign,
                                              click, control, wait_for, worker_pid, snapshot)
            return
        if duplicate_albums:
            gnome_duplicate_album_titles.verify(app, exe, profile, media, peer, output, duplicate_albums,
                                               click, control, wait_for, worker_pid, snapshot)
            return
        if duplicate_names:
            gnome_duplicate_names.verify(app, exe, profile, media, peer, output, duplicate_names,
                                         click, control, wait_for, worker_pid, snapshot)
            return
        if mixed_delete:
            gnome_mixed_mode_delete.verify(app, exe, profile, media, peer, output, mixed_delete,
                                          click, control, wait_for, worker_pid, snapshot)
            return
        if check_final_inventory:
            from types import SimpleNamespace
            ui = SimpleNamespace(click=click, control=control, worker_pid=worker_pid, snapshot=snapshot, wait=wait_for)
            gnome_final_inventory.verify(app, exe, work, peer, roots, output, ui)
            return
        if missing_album:
            from types import SimpleNamespace
            def relaunch_album():
                nonlocal app
                app = run(command_line, 'desktop-missing-album-reopened.log')
                return app
            ui = SimpleNamespace(click=click, nodes=nodes, worker_pid=worker_pid, snapshot=snapshot, wait=wait_for)
            gnome_missing_album.verify(app, exe, profile, media, peer, output, missing_album,
                                       initial_album_scan, relaunch_album, ui)
            return
        if remote_dates:
            database = profile / 'active/sync-state.db'
            wanted = {name + '.jpg': name for name in remote_timestamps.DATES}
            def complete():
                return remote_timestamps.rows(database) == wanted
            watcher = wait_for(worker_pid, 'first timestamp watcher')
            wait_for(complete, 'all seven downloaded originals', 40)
            files = remote_timestamps.checked_originals(media, peer)
            requests = list(peer.originals)
            snapshot('originalDates')
            first_editor = app.pid
            click('Quit')
            assert app.wait(timeout=12) == 0
            peer.originals.clear()
            peer.events.clear()
            app = run(command_line, 'desktop-timestamps-reopened.log')
            next_watcher = wait_for(worker_pid, 'restarted timestamp watcher')
            wait_for(lambda: any(n.get_role_name() == 'label' and '7 unchanged' in n.get_name() for n in nodes()),
                     'seven unchanged originals after relaunch', 35)
            assert next_watcher != watcher and complete() and remote_timestamps.snapshot(media) == files
            assert not peer.originals and ('list', 'one') in peer.events
            snapshot('reopenedOriginalDates')
            click('Quit')
            assert app.wait(timeout=12) == 0
            result = dict(revision=exe.with_name('REVISION.txt').read_text().strip(),
                          session=os.environ['XDG_SESSION_TYPE'], zone=desktop_env['TZ'],
                          gnome=subprocess.check_output(['gnome-shell','--version'],text=True).strip(),
                          originals=requests, files=files, reopenedOriginals=peer.originals,
                          editorPids=[first_editor,app.pid], watcherPids=[watcher,next_watcher])
            (output / 'result.json').write_text(json.dumps(result, indent=2)+'\n')
            return
        if check_album_failure:
            from types import SimpleNamespace
            ui = SimpleNamespace(click=click, select=select, nodes=nodes, worker_pid=worker_pid,
                                 snapshot=snapshot, wait=wait_for, access_error=GLib.Error)
            gnome_album_poll.verify(app, exe, profile, peer, failed_upload, notify_log, output, ui)
            return
        control('Profile opened')
        time.sleep(2)
        tap(0xff1b)
        time.sleep(.5)
        focus_editor()
        assert worker_pid() is None
        snapshot('overview')
        click('Add watched folder')
        control('Local folder', ('entry', 'text'))
        snapshot('folders')
        if paired:
            from types import SimpleNamespace
            from paired_desktops import gnome_trial

            def reopen_paired():
                nonlocal app
                app = run(command_line, 'desktop-paired-reopened.log')
                return app

            ui = SimpleNamespace(choose=choose_folder, select=select, tap=tap, type=type_field, click=click,
                                 control=control, wait=wait_for, watcher=worker_pid, snapshot=snapshot, restart=reopen_paired)
            return gnome_trial(app, ui, media, profile, paired, output, sensitive)
        if filter_entry or pending_filters:
            from types import SimpleNamespace
            def reopen_filters_app():
                nonlocal app
                app = run(command_line, 'desktop-filter-reopened.log')
                return app
            def open_filters():
                if not any(n.get_name() == 'File extensions' and n.get_role_name() in ('entry', 'text') for n in nodes()):
                    click('File filters')
            ui = SimpleNamespace(click=click, select=select, type_field=type_field, control=control, worker_pid=worker_pid,
                                 snapshot=snapshot, wait=wait_for, relaunch=reopen_filters_app, open_filters=open_filters,
                                 edit_list=lambda name, value: type_field(name, value, focus_accessible=True))
            if pending_filters:
                import gnome_pending_filters
                gnome_pending_filters.verify(app, exe, profile, media, peer, url, pending_filters, output, ui)
            else:
                import gnome_filter_entry
                gnome_filter_entry.verify(app, exe, profile, media, peer, url, filter_entry, output, ui)
            return
        if new_folder_scope:
            from types import SimpleNamespace
            import gnome_folder_scope
            def relaunch_folder():
                nonlocal app
                app = run(command_line, 'desktop-folder-reopened.log')
                return app
            def checked():
                return control('Include subfolders', ('check box',)).get_state_set().contains(Atspi.StateType.CHECKED)
            ui = SimpleNamespace(click=click, control=control, checked=checked, worker_pid=worker_pid,
                                 snapshot=snapshot, wait=wait_for, type_field=type_field, relaunch=relaunch_folder)
            gnome_folder_scope.verify(app, exe, profile, media, peer, url, new_folder_scope, output, ui)
            return
        if check_permission_draft:
            from types import SimpleNamespace
            from gnome_permissions import verify_draft
            def reopen_permissions():
                nonlocal app
                app = run(command_line, 'desktop-permissions-reopened.log')
                return app
            ui = SimpleNamespace(click=click, select=select, type_field=type_field, control=control, pointer=pointer, tap=tap,
                                 nodes=nodes, worker_pid=worker_pid, wait=wait_for, relaunch=reopen_permissions,
                                 checked=lambda name: control(name, ('check box',)).get_state_set().contains(Atspi.StateType.CHECKED),
                                 active_check=lambda: worker_pid((b'check', b'check-draft', b'inspect-connection', b'apply')))
            if check_permission_draft == 'draft':
                result = verify_draft(app, peer, url, profile, media, ui, Atspi)
            elif check_permission_draft in ('offline-folder', 'offline-folder-control'):
                from gnome_offline_connection import verify
                result = verify(app, exe, peer, url, profile, media, ui, check_permission_draft)
            else:
                from gnome_permission_scope import verify
                result = verify(app, exe, peer, url, profile, media, ui, check_permission_draft)
            result['sha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                for p in (exe, exe.with_name('immich-folder-watch-worker'))}
            result['desktop'] = subprocess.check_output(['gnome-shell', '--version'], text=True).strip()
            result['protocol'] = 'Wayland'
            (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
            print(json.dumps(result))
            if check_permission_draft == 'draft':
                assert all(result['previousPermissionRowsCleared'].values()), result['previousPermissionRowsCleared']
            return
        if check_startup_settings:
            worker = exe.with_name('immich-folder-watch-worker')
            cleanup = 'Permanently delete local files after verified upload'
            mode = 'Synchronization mode'
            def cleanup_checked():
                return control(cleanup, ('check box',)).get_state_set().contains(Atspi.StateType.CHECKED)

            def change_mode(option):
                # AccessKit activates the selected item even if the combo popup stays open.
                tap(0xff1b)
                time.sleep(.2)
                select(mode, option)
                tap(0xff1b)
                time.sleep(.2)

            def saved():
                return json.loads(subprocess.check_output([worker, '--profile', profile, 'describe']))

            def release_count(count):
                wait_for(lambda: len(proxy.attempts) >= count, 'primary desktop release query', 10)
                assert proxy.attempts == [('api.github.com:443', False)] * count, proxy.attempts

            first_pid = app.pid
            release_count(1)
            type_field('Local folder', str(media))
            assert not cleanup_checked()
            click(cleanup)
            assert cleanup_checked()
            change_mode('Bidirectional sync')
            assert all(n.get_name() != cleanup for n in nodes())
            change_mode('Upload all files')
            assert cleanup_checked(), 'Switching back to uploads lost the cleanup preference'
            change_mode('Bidirectional sync')
            click('Connection')
            type_field('Immich API URL', url)
            type_field('API key', KEY)
            click('Allow an unencrypted HTTP connection')
            click('Save changes')
            control('Configuration saved', ('label',))
            before = saved()
            original, = before['sources']
            assert original['mode'] == 'sync' and original['deleteAfterUpload'] is True
            assert subprocess.run([exe, '--profile', profile], env=desktop_env, timeout=12, check=True).returncode == 0
            click('Folders')
            assert app.pid == first_pid and all(n.get_name() != cleanup for n in nodes())
            assert all(n.get_name() != 'Unsaved changes' for n in nodes())
            click('Quit')
            assert app.wait(timeout=10) == 0
            release_count(1)
            app = run([str(exe), '--profile', str(profile)], 'desktop-settings-reopened.log')
            assert app.pid != first_pid
            wait_for(worker_pid, 'configured watcher after primary desktop restart')
            release_count(2)
            control('Stop watching', ('button',))
            click('Stop watching')
            control('Watching stopped', ('label',))
            click('Folders')
            control(str(media), ('toggle button',))
            assert all(n.get_name() != cleanup for n in nodes())
            assert all(n.get_name() != 'Unsaved changes' for n in nodes())
            assert saved()['revision'] == before['revision']
            change_mode('Upload all files')
            assert cleanup_checked(), 'Reopening the saved sync source lost the cleanup preference'
            click('Save changes')
            control('Configuration saved', ('label',))
            updated, = saved()['sources']
            assert updated['mode'] == 'uploadAll' and updated['deleteAfterUpload'] is True
            click('Quit')
            assert app.wait(timeout=10) == 0
            release_count(2)
            result = {'sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (exe, worker)},
                      'desktop': subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                      'protocol': 'Wayland', 'primaryPids': [first_pid, app.pid], 'secondaryLaunches': 1,
                      'releaseProxyConnectAttempts': [target for target, _ in proxy.attempts],
                      'primaryReleaseRequests': 2, 'secondaryReleaseRequests': 0,
                      'cleanupAfterModeRoundTrip': True, 'storedWhileSyncing': True,
                      'displayingSyncSourceKeptRevision': True, 'cleanupAfterRestart': True}
            (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
            print(json.dumps(result))
            return
        if real_server:
            import immich_server
            worker = exe.with_name('immich-folder-watch-worker')
            if not (first_folder_album or named_mirror or library_mirror or upload_clock or cleanup_retry or three_modes or https_first):
                chooser = choose_folder()
                select('Synchronization mode', 'Upload new files' if large_upload_folder == 'new' else 'Upload all files')
                click('Connection')
            chosen = media / 'from-gnome.png'
            picture_bytes = immich_server.png()
            digest = hashlib.sha256(picture_bytes).hexdigest()

            def state():
                return json.loads(subprocess.check_output([worker, '--profile', profile, 'describe']))

            with immich_server.disposable_server(low_memory=three_modes or https_first or named_mirror == 'selection-change') as (_, api):
                login_token, (api_key,) = immich_server.create_api_keys(api, immich_server.PERMISSIONS)
                sensitive.extend((login_token, api_key))
                def check_private_logs():
                    leaked = []
                    for path in output.iterdir():
                        if path.is_file() and path.suffix in ('.log', '.json'):
                            content = path.read_bytes()
                            redacted = content
                            for value in sensitive:
                                redacted = redacted.replace(value.encode(), b'[redacted]')
                            if redacted != content:
                                path.write_bytes(redacted)
                                leaked.append(path.name)
                    if leaked:
                        raise AssertionError(f'Disposable credential was redacted from {leaked}')
                stack.callback(check_private_logs)
                headers = {'x-api-key': api_key}
                def assets():
                    page = api.call('POST', '/search/metadata', {'page': 1, 'size': 100}, headers)['assets']
                    assert page.get('nextPage') is None, 'The disposable account contains more than one page of assets'
                    return page['items']

                assert assets() == []
                if first_folder_album or named_mirror or library_mirror or upload_clock or cleanup_retry or three_modes or https_first:
                    from types import SimpleNamespace

                    def relaunch_album():
                        nonlocal app
                        app = run([str(exe), '--profile', str(profile)], 'desktop-album-reopened.log')
                        return app

                    ui = SimpleNamespace(click=click, select=select, tap=tap, choose=choose_folder, type=type_field,
                                         text=lambda name: Atspi.Text.get_text(control(name, ('entry', 'text')), 0, -1),
                                         control=control, wait=wait_for, snapshot=snapshot, restart=relaunch_album,
                                         state=state, watcher=worker_pid, nodes=nodes, access_error=GLib.Error,
                                         checked=lambda n: control(n, ('check box',)).get_state_set().contains(Atspi.StateType.CHECKED))
                    if https_first:
                        from gnome_https import verify
                        result = verify(app, ui, media, profile, api, api_key, trust, exe,
                                        video=https_first if isinstance(https_first, Path) else None)
                    elif three_modes:
                        from gnome_three_modes import verify
                        result = verify(app, ui, media, profile, api, login_token, api_key)
                    elif cleanup_retry:
                        from gnome_cleanup_retry import verify
                        result = verify(app, ui, media, profile, worker, api, api_key, cleanup_retry)
                    elif upload_clock:
                        from gnome_upload_clock import verify
                        result = verify(app, ui, media, profile, api, api_key, upload_clock)
                    elif library_mirror in ('reserved', 'reserved-control'):
                        from gnome_reserved_albums import verify
                        result = verify(app, ui, media, profile, api, login_token, api_key, library_mirror)
                    elif library_mirror in ('separators', 'separators-control'):
                        from gnome_album_separators import verify
                        result = verify(app, ui, media, profile, api, login_token, api_key, library_mirror)
                    elif library_mirror:
                        import gnome_library_mirror
                        activity = library_mirror if library_mirror in ('activity', 'activity-control') else None
                        result = gnome_library_mirror.verify(app, ui, media, profile, api, login_token, api_key,
                                                             activity, many_folders=library_mirror == 'many-folders')
                    elif named_mirror == 'selection-change':
                        from gnome_album_selection import verify
                        result = verify(app, ui, media, profile, api, login_token, api_key)
                    elif named_mirror:
                        import gnome_named_mirror
                        result = gnome_named_mirror.verify(app, ui, media, profile, api, login_token, api_key, named_mirror, worker)
                    else:
                        import gnome_folder_album
                        result = gnome_folder_album.verify(app, ui, first_folder_album, media, profile, api, api_key, assets)
                    result.update(desktopSha256=hashlib.sha256(exe.read_bytes()).hexdigest(),
                                  workerSha256=hashlib.sha256(worker.read_bytes()).hexdigest())
                    (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
                    return
                if large_upload_folder:
                    space = os.statvfs(media)
                    if space.f_files and space.f_favail < 102000:
                        raise RuntimeError('Insufficient free inodes for the large synthetic folder')
                    for index in range(100000):
                        (media / f'ignored-{index}.txt').touch(exist_ok=False)
                    existing = media / 'before-start.png' if large_upload_folder == 'new' else chosen
                    existing_bytes = immich_server.png() if large_upload_folder == 'new' else picture_bytes
                    existing.write_bytes(existing_bytes)
                    initial_stat = existing.stat()
                type_field('Immich API URL', api.url)
                type_field('API key', api_key)
                click('Allow an unencrypted HTTP connection')
                click('Save and apply')
                control('Connection verified and configuration applied', ('label',))
                first_worker = wait_for(worker_pid, 'the ordinary worker after applying the GUI configuration')
                first = state()
                assert first['hasApiKey'] and first['serverUrl'] == api.url
                saved_source, = first['sources']
                new_only = large_upload_folder == 'new'
                assert saved_source['path'] == str(media) and saved_source['mode'] == ('uploadNew' if new_only else 'uploadAll')
                if new_only:
                    click('Overview')
                    control('0 uploaded  ·  0 downloaded  ·  1 unchanged  ·  0 pending  ·  0 failed', ('label',))
                    assert not assets() and not state()['lastSuccessfulSync']
                if not large_upload_folder or new_only:
                    chosen.write_bytes(picture_bytes)
                chosen_stat = chosen.stat()
                asset, = wait_for(assets, 'the original uploaded through the GNOME desktop', 60)
                asset_id = str(uuid.UUID(asset['id']))
                assert asset_id == asset['id'] and asset['originalFileName'] == chosen.name
                def check_original():
                    found, = assets()
                    assert found['id'] == asset_id and found['originalFileName'] == chosen.name
                    assert api.call('GET', '/assets/' + asset_id + '/original', headers=headers, raw=True) == picture_bytes
                    assert chosen.read_bytes() == picture_bytes
                check_original()
                click('Overview')
                if new_only:
                    def committed_transfer():
                        snapshot = state()
                        return snapshot if snapshot['lastSuccessfulSync'] else None
                    after_upload = wait_for(committed_transfer, 'the saved account transfer time')
                else:
                    control('1 uploaded', ('label',), prefix=True)
                    after_upload = state()
                assert after_upload['lastSuccessfulSync'] and after_upload['revision'] == first['revision']
                clock = after_upload['lastSuccessfulSync']
                first_pid = app.pid
                click('Quit')
                assert app.wait(timeout=12) == 0
                app = run([str(exe), '--profile', str(profile)], 'desktop-real-reopened.log')
                control('Profile opened')
                control('Stop watching', ('button',))
                next_worker = wait_for(worker_pid, 'the automatic worker on desktop restart')
                unchanged = 2 if new_only else 1
                reopened_scan = f'0 uploaded  ·  0 downloaded  ·  {unchanged} unchanged  ·  0 pending  ·  0 failed'
                control(reopened_scan, ('label',))
                click('Folders')
                control(str(media), ('toggle button',))
                click('Connection')
                assert Atspi.Text.get_text(control('Immich API URL', ('entry', 'text')), 0, -1) == api.url
                reopened = state()
                assert (reopened['hasApiKey'] and reopened['revision'] == first['revision'] and reopened['sources'] == first['sources']
                        and reopened['lastSuccessfulSync'] == clock and reopened['serverUrl'] == api.url)
                version = api.call('GET', '/server/version', headers=headers)
                assert (version['major'], version['minor'], version['patch']) == (3, 4, 2)
                assert app.pid != first_pid and next_worker != first_worker
                click('Quit')
                assert app.wait(timeout=12) == 0
                check_original()
                result = {'server': version, 'serverImage': immich_server.SERVER, 'assetId': asset_id,
                          'originalSha256': digest, 'originalBytes': len(picture_bytes), 'assetCountAfterRestart': 1,
                          'chooser': chooser, 'guiPids': [first_pid, app.pid], 'workerPids': [first_worker, next_worker],
                          'normalQuitExitCodes': [0, 0], 'configRevision': first['revision'], 'lastSuccessfulSync': clock,
                          'reopenedScan': reopened_scan,
                          'desktopSha256': hashlib.sha256(exe.read_bytes()).hexdigest(), 'workerSha256': hashlib.sha256(worker.read_bytes()).hexdigest()}
                if large_upload_folder:
                    count = sum(1 for _ in media.iterdir())
                    assert count == 100000 + unchanged
                    assert os.path.samestat(initial_stat, existing.stat()) and existing.read_bytes() == existing_bytes
                    assert os.path.samestat(chosen_stat, chosen.stat())
                    result.update(sourceEntriesAfterRestart=count, mode=saved_source['mode'],
                                  originalIdentity=[chosen_stat.st_dev, chosen_stat.st_ino])
                    if new_only:
                        result.update(baselineName=existing.name, baselineSha256=hashlib.sha256(existing_bytes).hexdigest(),
                                      pendingTransfersBeforeArrival=0)
            (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
            print(json.dumps(result))
            return
        if check_grant_label:
            documents = 'org.freedesktop.portal.Documents'
            obj = '/org/freedesktop/portal/documents'
            raw_mount, = call(documents, obj, documents, 'GetMountPoint')
            mount = Path(os.fsdecode(bytes(raw_mount).removesuffix(b'\0')))
            assert mount == Path(os.environ['XDG_RUNTIME_DIR']) / 'doc'
            daemon_pid, = call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                               'GetConnectionUnixProcessID', GLib.Variant('(s)', (documents,)))
            daemon_hash = hashlib.sha256(Path(f'/proc/{daemon_pid}/exe').read_bytes()).hexdigest()
            if patched_documents:
                assert daemon_hash == PATCHED_DOCUMENTS_SHA256
            fd = os.open(media, os.O_PATH | os.O_DIRECTORY | os.O_CLOEXEC)
            try:
                handles = Gio.UnixFDList.new()
                index = handles.append(fd)
            finally:
                os.close(fd)
            reply, _ = bus.call_with_unix_fd_list_sync(
                documents, obj, documents, 'AddFull',
                GLib.Variant('(ahusas)', ([index], 8, 'org.example.IfwPrototype', ['read', 'write'])), None,
                Gio.DBusCallFlags.NONE, 5000, handles, None)
            (token,), _ = reply.unpack()
            assert token and Path(token).name == token and token not in ('.', '..', 'by-app'), reply
            stack.callback(call, documents, obj, documents, 'Delete', GLib.Variant('(s)', (token,)))
            nested = media / 'Winter 2026'
            nested.mkdir()
            grant = mount / token / media.name / nested.name
            assert grant.is_dir()
            chosen = choose_folder(grant, nested)
            snapshot('grantedFolder')
            select('Synchronization mode', 'Upload all files')
            click('Connection')
            type_field('Immich API URL', url)
            type_field('API key', KEY)
            click('Allow an unencrypted HTTP connection')
            click('Save changes')
            control('Configuration saved', ('label',), prefix=True)
            worker = exe.with_name('immich-folder-watch-worker')
            def saved_path(expected):
                state = json.loads(subprocess.check_output([worker, '--profile', profile, 'describe']))
                assert state['sources'][0]['path'] == str(expected), state['sources']
            saved_path(grant)
            click('Quit')
            assert app.wait(timeout=10) == 0
            (nested / 'granted.jpg').write_bytes(PHOTO)
            import errno
            import fcntl
            # Compare the exact cooperative lease through the backing and FUSE views.
            def lock_error(file):
                with file.open('rb') as stream:
                    try:
                        fcntl.flock(stream.fileno(), fcntl.LOCK_SH | fcntl.LOCK_NB)
                    except OSError as error:
                        return error.errno
            assert lock_error(nested / 'granted.jpg') is None
            unsupported = lock_error(grant / 'granted.jpg')
            if patched_documents:
                assert unsupported is None, unsupported
            def observe_error(filename, screen):
                access_file = str(grant / filename)
                def refusal():
                    for log in (profile / 'active/activity').glob('*.log'):
                        for line in log.read_text().splitlines():
                            if access_file in line and '[Error]' in line:
                                return line
                activity = wait_for(refusal, 'worker refusal on a grant without flock')
                assert 'shared file locks' in activity and f'os error {unsupported}' in activity, activity
                assert not peer.uploads and (nested / filename).read_bytes() == PHOTO
                saved_path(grant)
                expected = str(nested / filename) + activity.split(access_file, 1)[1]
                control(expected, ('label',))
                snapshot(screen)
                tree = reports[screen]
                index = tree.index(('label', 'Sync error'))
                assert tree[index + 1] == ('label', expected), tree[index:index + 3]
                return {'overviewError': expected, 'workerActivity': activity}

            app = run([str(exe), '--profile', str(profile)], 'desktop-grant-reopened.log')
            control('Stop watching', ('button',))
            errors = {}
            if unsupported is None:
                wait_for(lambda: peer.uploads == [PHOTO], 'watcher upload through the stored Documents grant', 40)
                control('1 uploaded  ·  0 downloaded  ·  0 unchanged  ·  0 pending  ·  0 failed', ('label',))
                snapshot('reopenedGrantUpload')
            else:
                assert unsupported in (errno.ENOSYS, errno.EOPNOTSUPP), unsupported
                # The default Overview must resolve its path without a visit to Folders.
                errors['watch'] = observe_error('granted.jpg', 'reopenedWatchError')
            click('Folders')
            wait_for(lambda: Atspi.Text.get_text(control('Local folder', ('entry', 'text')), 0, -1) == str(nested),
                     'reopened grant with original host label')
            snapshot('reopenedGrantedFolder')
            saved_path(grant)
            if unsupported is not None:
                click('Overview')
                click('Stop watching')
                control('Watching stopped', ('label',))
                (nested / 'granted.jpg').rename(nested / 'manual scan.jpg')
                click('Scan once')
                errors['scan'] = observe_error('manual scan.jpg', 'singleScanError')
                # The user must select the direct host folder explicitly.
                click('Folders')
                choose_folder(nested, nested)
                # The readable label is identical before and after this selection.
                # Wait until the picker has actually replaced the last saved grant.
                control('Unsaved changes', ('label',))
                click('Save changes')
                control('Configuration saved', ('label',), prefix=True)
                saved_path(nested)
                click('Overview')
                click('Scan once')
                wait_for(lambda: peer.uploads == [PHOTO], 'upload from the explicitly selected host folder', 40)
            click('Quit')
            assert app.wait(timeout=15) == 0
            result = {'desktopSha256': hashlib.sha256(exe.read_bytes()).hexdigest(),
                      'workerSha256': hashlib.sha256(worker.read_bytes()).hexdigest(), 'folderChooser': chosen,
                      'savedGrant': str(grant), 'displayedHostPath': str(nested), 'reopenedHostPath': True,
                      'documentsSha256': daemon_hash, 'grantFlockErrno': unsupported, 'fileErrors': errors,
                      'desktopVersion': subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                      'protocol': os.environ['XDG_SESSION_TYPE'],
                      'directFolderExplicitlySelected': unsupported is not None,
                      'uploadedSha256': hashlib.sha256(peer.uploads[0]).hexdigest()}
            (output / 'result.json').write_text(json.dumps(result, indent=2) + '\n')
            print(json.dumps(result))
            return
        chooser_result = choose_folder() if check_chooser else None
        if not check_chooser:
            type_field('Local folder', str(media))
        type_field('Immich album', 'synthetic')
        click('Connection')
        control('Immich API URL', ('entry', 'text'))
        snapshot('connection')
        type_field('Immich API URL', url)
        type_field('API key', 'rejected-synthetic-key')
        click('Allow an unencrypted HTTP connection')
        initial = (profile / 'active/config.yaml').read_bytes()
        click('Save and apply')
        control('Immich did not accept', ('label',), prefix=True)
        assert (profile / 'active/config.yaml').read_bytes() == initial
        type_field('API key', KEY)
        click('Save and apply')
        control('Connection verified and configuration applied', ('label',))
        worker = exe.with_name('immich-folder-watch-worker')
        state = json.loads(subprocess.check_output([str(worker), '--profile', str(profile), 'describe']))
        assert state['hasApiKey'] and state['serverUrl'] == url
        assert state['sources'][0]['albumName'] == 'synthetic' and state['sources'][0]['path'] == str(media)
        click('Settings')
        control('Files per batch')
        snapshot('settings')
        if check_autostart:
            entry = Path(os.environ['XDG_CONFIG_HOME']) / 'autostart/immich-folder-watch-prototype.desktop'
            startup = 'Start in background at login'
            def startup_state():
                return control(startup, ('check box',)).get_state_set().contains(Atspi.StateType.CHECKED)
            assert not entry.exists() and not startup_state()
            click(startup)
            wait_for(lambda: entry.is_file() and startup_state(), 'enabled GNOME startup')
            from gi.repository import GioUnix
            saved_entry = GioUnix.DesktopAppInfo.new_from_filename(str(entry))
            parsed, argv = GLib.shell_parse_argv(saved_entry.get_commandline())
            assert parsed and argv == [str(exe), '--background', '--profile', str(profile)]
            click(startup)
            wait_for(lambda: not entry.exists() and not startup_state(), 'disabled GNOME startup')
        click('Overview')
        control('Stop watching', ('button',))
        control('0 uploaded', ('label',), prefix=True)
        initial_worker = wait_for(worker_pid, 'actual watch process')
        first_pid = app.pid
        hide_editor()
        assert app.poll() is None and worker_pid() == initial_worker
        if check_tray:
            from gnome_tray import Tooltip
            tooltip = Tooltip(bus, first_pid)
            stack.callback(tooltip.close)
            def observe(lines, description, timeout=40):
                def match():
                    value = tooltip.read()
                    return value if all(re.fullmatch(pattern, line) for pattern, line in zip(lines, value, strict=True)) else None
                return wait_for(match, description, timeout)
            online = ['Server Connection: OK', 'Last Sync: —', 'Queue: 0']
            tray = {'online': observe(online, 'initial saved connection in the hidden tray')}
            changes_before = tooltip.updates
            peer.tray_offline = True
            tray['offline'] = observe(['Server Connection: Error', *online[1:]], 'unreachable saved server in the tray')
            peer.tray_offline = False
            tray['reconnected'] = observe(online, 'reconnected saved server in the tray')
            peer.upload_started, peer.release_upload = threading.Event(), threading.Event()
            peer.hold_upload = True
            try:
                (media / 'sample.jpg').write_bytes(PHOTO)
                assert peer.upload_started.wait(15)
                tray['uploading'] = observe([*online[:2], 'Queue: 1'], 'active hidden upload in the tray', 10)
            finally:
                peer.hold_upload = False
                peer.release_upload.set()
            finished = ['Server Connection: OK', r'Last Sync: [0-2][0-9]:[0-5][0-9] UTC', 'Queue: 0']
            tray['transferred'] = observe(finished, 'committed hidden transfer in the tray')
            state = json.loads(subprocess.check_output([str(worker), '--profile', str(profile), 'describe']))
            assert tray['transferred'][1] == 'Last Sync: ' + state['lastSuccessfulSync'].split('T')[1][:5] + ' UTC'
            tray['updateSignals'] = tooltip.updates - changes_before
            assert tray['updateSignals'] >= 4 and editor_unmapped() and worker_pid() == initial_worker
        show_editor()
        control('Stop watching', ('button',))
        assert app.pid == first_pid and worker_pid() == initial_worker
        snapshot('reopenedWhileWatching')
        if not check_tray:
            (media / 'sample.jpg').write_bytes(PHOTO)
        wait_for(lambda: peer.uploads, 'uploaded file', 30)
        control('1 uploaded', ('label',), prefix=True)
        snapshot('uploaded')
        assert peer.uploads == [PHOTO]
        previous_config = (profile / 'active/config.yaml').read_bytes()
        click('Connection')
        click('Check saved connection')
        control('Connection check passed', ('label',), prefix=True)
        assert worker_pid() == initial_worker
        type_field('API key', 'rejected-live-key')
        click('Check edited connection')
        control('Immich did not accept', ('label',), prefix=True)
        assert worker_pid() == initial_worker
        assert (profile / 'active/config.yaml').read_bytes() == previous_config
        type_field('API key', KEY)
        click('Check edited connection')
        control('Connection check passed', ('label',), prefix=True)
        assert worker_pid() == initial_worker
        assert (profile / 'active/config.yaml').read_bytes() == previous_config
        click('Last permission check')
        control('asset.upload', ('label',), prefix=True)
        click('Open logs')
        control('Close log', ('button',))
        click('Close log')
        type_field('API key', 'rejected-live-key')
        click('Save and apply')
        control('Immich did not accept', ('label',), prefix=True)
        assert (profile / 'active/config.yaml').read_bytes() == previous_config
        click('Overview')
        control('Stop watching', ('button',))
        assert worker_pid() == initial_worker
        click('Connection')
        type_field('API key', 'valid-during-initial-check-only')
        click('Save and apply')
        wait_for(lambda: peer.transient_checks == 2, 'second permission check under the writer')
        control('Immich did not accept', ('label',), prefix=True)
        control('Connection check failed', ('label',))
        control('Permissions (NotChecked)', ('label',))
        final_check = [n.get_name() for n in nodes() if n.get_role_name() == 'label']
        assert 'Connection check passed' not in final_check and 'asset.upload · Passed' not in final_check
        assert (profile / 'active/config.yaml').read_bytes() == previous_config
        click('Overview')
        wait_for(lambda: worker_pid() and worker_pid() != initial_worker, 'restored watcher with the previous saved revision')
        control('0 uploaded', ('label',), prefix=True)
        recovered = b'after a rejected edit'
        (media / 'recovered.jpg').write_bytes(recovered)
        wait_for(lambda: peer.uploads == [PHOTO, recovered], 'previous source after a rejected apply', 30)
        click('Connection')
        type_field('API key', KEY)
        click('Folders')
        click('Add folder')
        added = work / 'added-live'
        added.mkdir()
        type_field('Local folder', str(added))
        type_field('Immich album', '')
        click('Save and apply')
        control('Connection verified and configuration applied', ('label',))
        click('Overview')
        control('Stop watching', ('button',))
        wait_for(worker_pid, 'watcher with the new saved revision')
        control('0 uploaded', ('label',), prefix=True)
        new_source = b'from the added folder'
        (added / 'added.jpg').write_bytes(new_source)
        wait_for(lambda: peer.uploads == [PHOTO, recovered, new_source], 'new source after a live apply', 30)
        click('Folders')
        click('Add folder')
        disappearing = work / 'moved-before-restart'
        disappearing.mkdir()
        type_field('Local folder', str(disappearing))
        peer.vanish_source, peer.vanish_after_checks = disappearing, 2
        click('Save and apply')
        from gnome_scan import ENGLISH_COUNTS, ScanLabels, read_last_scan, packaged_revision
        previous_diagnostics = packaged_revision(exe) in ENGLISH_COUNTS | {'f6f4ace62809893b0fc46ecdb1e3546f495e6058'}
        prefix = 'Settings were saved, but monitoring could not start.'
        failure = control(prefix, ('label',), prefix=True).get_name()
        assert not disappearing.exists() and worker_pid() is None
        stored = json.loads(subprocess.check_output([str(worker), '--profile', str(profile), 'describe']))
        assert any(s['path'] == str(disappearing) for s in stored['sources'])
        if not previous_diagnostics:
            click('Settings')
            select('Language', 'Deutsch')
            click('Übersicht')
            localized = 'Die Einstellungen wurden gespeichert. Die Überwachung konnte nicht starten.'
            control(localized, ('label',), prefix=True)
            snapshot('startErrorGerman')
            labels = [value for role, value in reports['startErrorGerman'] if role == 'label']
            error = labels[labels.index('Synchronisationsfehler') + 1]
            source = next(i for i, folder in enumerate(stored['sources']) if folder['path'] == str(disappearing))
            field = f'watch.sources[{source}].path'
            assert failure == f'{prefix} {field} does not exist: {disappearing}'
            assert error == f'{localized} Der Ordner „{disappearing}“ ({field}) ist nicht vorhanden.'
            assert not any(s.startswith(prefix) for s in labels)
            click('Einstellungen')
            select('Sprache', 'English')
            click('Overview')
            control(failure, ('label',))
            click('Reload saved profile')
            click('Reload saved settings')
            control('Profile opened', ('label',))
            assert worker_pid() is None
        disappearing.with_suffix('.moved').rename(disappearing)
        stale = subprocess.run([str(worker), '--profile', str(profile), 'watch', '--expect-revision',
                                state['revision']], input='', text=True, capture_output=True, timeout=10)
        assert stale.returncode != 0 and 'Saved settings changed' in stale.stderr
        click('Overview')
        click('Start watching')
        control('Stop watching', ('button',))
        wait_for(worker_pid, 'manual restart after restoring the directory')
        click('Stop watching')
        control('Watching stopped', ('label',))
        assert worker_pid() is None
        click('Quit')
        assert app.wait(timeout=10) == 0
        app = run([str(exe), '--profile', str(profile)], 'desktop-reopened.log')
        control('Profile opened')
        control('Last successful sync:', ('label',), prefix=True)
        control('Stop watching', ('button',))
        wait_for(worker_pid, 'foreground automatic watch')
        control('0 uploaded', ('label',), prefix=True)
        reopened_file = b'from a normal desktop restart'
        (added / 'reopened.jpg').write_bytes(reopened_file)
        expected_uploads = [PHOTO, recovered, new_source, reopened_file]
        wait_for(lambda: peer.uploads == expected_uploads, 'foreground restart upload', 30)
        click('Stop watching')
        control('Watching stopped', ('label',))
        click('Folders')
        control(str(media), ('toggle button',))
        select('Synchronization mode', 'Upload all files')
        click('Save changes')
        control('Configuration saved', ('label',))
        saved = json.loads(subprocess.check_output([str(worker), '--profile', str(profile), 'describe']))
        assert saved['sources'][0]['mode'] == 'uploadAll'
        click('Overview')
        click('Scan once')
        control('0 uploaded', ('label',), prefix=True)
        snapshot('reopened')
        assert peer.uploads == expected_uploads and peer.assignments == ['synthetic-photo-id'] * 2
        assert any('Worker: Scan finished. Uploaded 1' in name for _, name in reports['reopened'])

        server = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), sync_flow.Peer))
        server.albums = {sync_flow.COLLECTION: 'Summer'}
        server.assets = {'remote-id': {'name': 'remote.jpg', 'bytes': sync_flow.EXISTING,
                                      'album': sync_flow.COLLECTION, 'trashed': False}}
        server.creates, server.renames, server.removals, server.originals = [], [], [], []
        server.details, server.uploads, server.trash, server.broken = [], [], [], False
        threading.Thread(target=server.serve_forever, daemon=True).start()
        stack.callback(server.shutdown)
        both = work / 'two-way'
        both.mkdir()
        (both / 'local.jpg').write_bytes(sync_flow.NEW)
        click('Folders')
        type_field('Local folder', str(both))
        type_field('Immich album', 'Summer')
        select('Synchronization mode', 'Bidirectional sync')
        click('Connection')
        type_field('Immich API URL', f'http://127.0.0.1:{server.server_port}/api')
        type_field('API key', sync_flow.KEY)
        click('Save changes')
        control('Configuration saved', ('label',))
        click('Overview')
        gate = server.transfer_gate = sync_flow.TransferGate()
        try:
            click('Scan once')
            for kind, label, filename in [('download', 'Downloading', 'remote.jpg'),
                                          ('upload', 'Uploading', 'local.jpg')]:
                assert gate.started[kind].wait(15)
                control(label, ('label',))
                control(filename, ('label',))
                counter = control('(', ('label',), prefix=True).get_name()
                processed, total = map(int, counter.removeprefix('(').removesuffix(')').split(' of '))
                assert 0 <= processed < total, (kind, counter)
                snapshot('active-' + kind)
                tree = reports['active-' + kind]
                index = tree.index(('label', label))
                assert tree[index + 1] == ('label', filename), tree[index:index + 3]
                gate.resume[kind].set()
        finally:
            for event in gate.resume.values():
                event.set()
            server.transfer_gate = None
        from types import SimpleNamespace
        en, de = ScanLabels(), ScanLabels.german_editor(exe)
        overview = SimpleNamespace(nodes=nodes, access_error=GLib.Error)
        def completed_scan(language):
            expected = language.worker(uploaded=1, downloaded=1, unchanged=len(expected_uploads))
            return read_last_scan(overview, language, expected)
        english_scan = wait_for(lambda: completed_scan(en), 'completed bidirectional scan')
        assert (both / 'remote.jpg').read_bytes() == sync_flow.EXISTING
        assert server.uploads == [sync_flow.NEW] and server.assets['local-id']['album'] == sync_flow.COLLECTION
        snapshot('bidirectional')
        completed_notice = wait_for(lambda: notification(app.pid), 'completed scan notification from the editor')

        click('Settings')
        if check_tray:
            # The first editor exited before the bidirectional scan.
            menu_tip = Tooltip(bus, app.pid)
            stack.callback(menu_tip.close)
            tray['menuLanguage'] = observe_menu_change(bus, call, menu_tip.owner, select, Gio, GLib)
        else:
            select('Language', 'Deutsch')
        click('Übersicht')
        german_scan = wait_for(lambda: completed_scan(de), 'last completed scan after switching to German')
        snapshot('bidirectionalGerman')
        permission = 'asset.upload · ' + ('Passed' if previous_diagnostics else 'Erfolgreich')
        assert ('label', permission) in reports['bidirectionalGerman']
        click('Einstellungen')
        click('Änderungen speichern')
        control('Konfiguration gespeichert', ('label',))
        click('Beenden')
        assert app.wait(timeout=10) == 0
        app = run([str(exe), '--profile', str(profile)], 'desktop-german.log')
        control('Profil geöffnet')
        click('Einstellungen')
        control('Sprache', ('combo box',))
        control('Nach Updates suchen', ('button',))
        snapshot('settingsGerman')
        if check_tray:
            german = Tooltip(bus, app.pid)
            stack.callback(german.close)
            tray['afterGermanRestart'] = german.read()
            assert [line.partition(':')[0] for line in tray['afterGermanRestart']] == ['Server-Verbindung', 'Letzter Sync', 'Warteschlange']
        click('Beenden')
        assert app.wait(timeout=10) == 0
        summary = {'sha256': {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (exe, worker)},
                   'desktop': subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                   'protocol': 'Wayland', 'virtualMonitor': '1024x768', 'newAssetRequests': len(peer.uploads),
                   'desktopPidAcrossClose': first_pid, 'workerPidAcrossClose': initial_worker, 'gracefulQuit': True,
                   'uploadedBytes': len(PHOTO), 'albumAssignments': peer.assignments, 'savedFolderReopened': True,
                   'freshProfileIdle': True, 'foregroundWatch': True, 'explicitStop': True,
                   'connectionCheckKeptWatching': True, 'editedConnectionCheckedWithoutSaving': True, 'sessionLogOpened': True,
                   'rejectedLiveApplyKeptWatching': True, 'previousWatchRestoredAfterSecondRefusal': True,
                   'finalRefusalReplacedSuccessfulPrecheck': True,
                   'newFolderAfterLiveApply': True, 'savedSettingsRestartFailureShown': True,
                   'staleRevisionWatchRefused': True,
                   'activityAfterRestart': True, 'uploadAllAfterRestart': True, 'scanAfterRestart': True,
                   'twoWayUploadedBytes': len(sync_flow.NEW), 'twoWayDownloadedBytes': len(sync_flow.EXISTING),
                   'liveFileProgress': ['download', 'upload'], 'activeOperationCounts': True,
                   'germanAfterRestart': True, 'scanNotification': completed_notice,
                   'lastScanEnglish': english_scan, 'lastScanGerman': german_scan}
        if check_autostart:
            summary['confirmedXdgAutostartEnableDisable'] = True
        if check_tray:
            summary['hiddenTrayStatus'] = tray
        if chooser_result:
            summary['folderChooser'] = chooser_result
        (output / 'result.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
        print(json.dumps(summary))


@contextmanager
def temporary_desktop():
    """Allow a late cache write from Tracker after the private bus closes."""
    directory = tempfile.TemporaryDirectory(prefix='ifw-prototype-gnome-')
    work = Path(directory.name)
    try:
        yield work
    finally:
        for attempt in range(6):
            try:
                directory.cleanup()
                break
            except OSError as error:
                if (error.errno != errno.ENOTEMPTY or attempt == 5 or not error.filename
                        or not Path(error.filename).is_relative_to(work / 'xdg_cache_home')):
                    raise
                time.sleep(0.1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--large-upload-folder', nargs='?', const='all', choices=('all', 'new'),
                        help='check Upload all or Upload new and restart with 100,000 excluded files')
    parser.add_argument('--real-server', action='store_true', help='exercise the ordinary first-run GUI against a disposable Immich 3.4.2 server')
    real_cases = parser.add_mutually_exclusive_group()
    real_cases.add_argument('--interrupted-first-start', action='store_true',
                            help='reopen an interrupted new profile in GNOME, upload one original to Immich and restart')
    real_cases.add_argument('--https-video-clip', type=Path, metavar='PROTOTYPE_CAMERA_MP4',
                            help='upload a verified fixture video over HTTPS while observing the native Overview')
    real_cases.add_argument('--https-first-upload', action='store_true',
                            help='verify the first Immich upload through HTTPS and a private system trust mount')
    real_cases.add_argument('--three-modes', action='store_true',
                            help='configure three folders against Immich, pause, resume and restart')
    real_cases.add_argument('--cleanup-retry', choices=('recover', 'stuck-control'),
                            help='temporarily deny local deletion after a verified album upload')
    real_cases.add_argument('--upload-clock', choices=('separate-control', 'atomic'),
                            help='observe the account transfer time after an accepted upload with a refused mapping')
    real_cases.add_argument('--library-mirror', nargs='?', const='ordinary',
                            choices=('ordinary', 'reserved', 'reserved-control', 'separators', 'separators-control',
                                     'activity', 'activity-control', 'many-folders'),
                            help='sync the Immich library through a GNOME restart with the selected album titles')
    real_cases.add_argument('--named-mirror', choices=('explained', 'checkbox-control', 'linux-backslash', 'selection-change',
                                                       'linux-backslash-control', 'large-filtered',
                                                       'offline-removal', 'offline-removal-control', 'offline-upload-removal',
                                                       'interrupted-removal', 'interrupted-removal-control',
                                                       'interrupted-journal', 'interrupted-journal-control',
                                                       'hot-journal', 'hot-journal-control'),
                            help='download and upload in a named mirror and compare the scope controls on GNOME')
    real_cases.add_argument('--first-folder-album', choices=('suggested', 'empty-control'),
                        help='check folder album suggestions, saved overrides and real Immich memberships')
    parser.add_argument('--check-autostart', action='store_true', help='exercise the unpacked GNOME login entry')
    parser.add_argument('--check-chooser', action='store_true', help='select a directory through the real GNOME portal')
    parser.add_argument('--check-tray', action='store_true', help='observe live connection and transfer status on the native tray item while hidden')
    parser.add_argument('--check-startup-settings', action='store_true',
                        help='check one release query per primary launch and preserve hidden folder preferences across mode changes')
    parser.add_argument('--check-permission-draft', nargs='?', const='draft',
                        choices=('draft', 'explained', 'unexplained-control', 'offline-folder', 'offline-folder-control',
                                 'cleanup-read', 'cleanup-download', 'tray-restart', 'tray-restart-control',
                                 'tray-restart-busy', 'tray-restart-wal'),
                        help='check permission results, draft attribution or tray restart during an open check')
    parser.add_argument('--check-album-failure', action='store_true',
                        help='observe unresolved local uploads between album polls and verify recovery')
    parser.add_argument('--check-final-inventory', action='store_true',
                        help='stop and restart the editor watcher after an arrival outside native watch coverage')
    parser.add_argument('--check-logs', nargs='?', const='live', choices=('live', 'snapshot-control', 'connection-history', 'connection-details', 'realtime-history', 'realtime-history-control', 'native-target', 'native-target-control'),
                        help='read a transfer in the open log viewer and open the saved directory in GNOME Files')
    large = parser.add_mutually_exclusive_group()
    large.add_argument('--failure-notification', choices=('open', 'access', 'previous', 'delivery', 'delivery-control',
                       'pending-scan', 'pending-scan-control',
                       'access-first', 'sync-first', 'access-first-control', 'sync-first-control', 'retained'),
                       help='check GNOME notification actions or refuse and restore notification delivery')
    large.add_argument('--download-free-space', choices=('reserve', 'previous', 'paced', 'repeated-control'),
                       help='recover a download after increasing free space on a private target volume')
    large.add_argument('--upload-queue-order', choices=('first-arrival', 'previous'),
                       help='observe the admission and upload order of new photos with equal file times')
    large.add_argument('--upload-batch-interval', dest='upload_queue_order', action='store_const', const='batch-interval',
                       help='observe partial and full upload batches from the running editor')
    large.add_argument('--check-appearance', action='store_true',
                       help='observe the active GNOME editor as light, dark and high contrast settings change')
    large.add_argument('--large-deletion', choices=('trash', 'preserve'),
                       help="observe the 257th photo on the grouped album's live desktop and on watcher restart")
    large.add_argument('--large-album-unassign', choices=('recover', 'preserve'),
                       help='remove only the 257th membership at the peer and observe the local mirror after restart')
    large.add_argument('--duplicate-album-titles', choices=('isolate','block'),
                       help='observe independent photos during a conflict between two album titles and its resolution')
    large.add_argument('--duplicate-names', choices=('select','refuse'),
                       help='observe the mapped original when an album contains two photos with one filename')
    large.add_argument('--imported-exclusions', type=Path, metavar='SHIPPING_TEST_DB',
                       help='check imported filename and directory exclusions with a retired synthetic Flatpak database')
    large.add_argument('--new-folder-scope', choices=('root', 'recursive-control'),
                       help='test uploads before and after enabling subfolders on a new folder')
    large.add_argument('--overlapping-uploads', choices=('first-source', 'duplicate-control'),
                       help='watch two overlapping upload folders with different albums through restart')
    large.add_argument('--key-display', choices=('saved', 'replacement-control'),
                       help='observe explicit credential display without recording the screen or test values')
    parser.add_argument('--key-display-import', type=Path, metavar='RETIRED_SYNTHETIC_PROFILE',
                        help='use the signed GNOME handover test profile with the saved-key trial')
    large.add_argument('--folder-removal', nargs='?', const='watch', choices=('watch', 'undo', 'undo-control', 'rejection', 'rejection-control'),
                       help='remove a synchronized folder during monitoring and verify both folders through restart')
    large.add_argument('--scan-revision', choices=('reload', 'stale-control', 'folder-reorder', 'folder-reorder-control'),
                       help='replace the saved folder and server while the manual scan editor remains open')
    large.add_argument('--missing-named-album', choices=('external', 'upload', 'previous'),
                       help='observe a missing album, its recovery and the original after cold restart')
    large.add_argument('--remote-timestamps', action='store_true',
                       help='compare seven downloaded dates and restart the GNOME editor')
    large.add_argument('--pending-filters', choices=('recover', 'old-control'),
                       help='stop a queued upload, reorder the extension list and resume it in the editor')
    large.add_argument('--filter-entry', choices=('separated', 'newline-control'),
                       help='test comma, semicolon and multiline filter entries from the ordinary editor')
    large.add_argument('--mixed-mode-delete', choices=('trash', 'preserve'),
                       help='unlink a mirror original after both upload inboxes have transferred their own files')
    parser.add_argument('--check-grant-label', action='store_true', help='check a real Documents grant in the folder editor and Overview')
    parser.add_argument('--patched-documents', type=Path,
                        help='start the qualified private flock-enabled Documents executable in the disposable bus')
    parser.add_argument('--isolated-key-import', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--paired-desktops', type=Path, help=argparse.SUPPRESS)
    parser.add_argument('--private-session', type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.https_video_clip:
        args.https_first_upload = args.https_video_clip.resolve(strict=True)
    if args.large_upload_folder and (args.interrupted_first_start or args.first_folder_album or args.named_mirror or args.library_mirror or args.upload_clock or args.cleanup_retry or args.three_modes or args.https_first_upload):
        parser.error('--large-upload-folder runs its own first upload and restart')
    if args.interrupted_first_start or args.large_upload_folder or args.first_folder_album or args.named_mirror or args.library_mirror or args.upload_clock or args.cleanup_retry or args.three_modes or args.https_first_upload:
        args.real_server = True
    if (args.folder_removal or args.failure_notification or args.download_free_space or args.upload_queue_order or args.large_deletion or args.large_album_unassign or args.mixed_mode_delete or args.duplicate_names or args.duplicate_album_titles or args.imported_exclusions or args.new_folder_scope or args.filter_entry or args.pending_filters or args.remote_timestamps or args.missing_named_album or args.overlapping_uploads or args.scan_revision or args.key_display) and any([args.check_autostart, args.check_chooser, args.check_grant_label, args.check_tray,
                                   args.real_server, args.check_startup_settings, args.check_permission_draft,
                                   args.check_album_failure, args.check_final_inventory, args.check_logs, args.patched_documents]):
        parser.error('the selected test runs its own configured editor and worker')
    if args.check_logs and any([args.check_autostart, args.check_chooser, args.check_grant_label, args.check_tray,
                                args.real_server, args.check_startup_settings, args.check_permission_draft,
                                args.check_album_failure, args.check_final_inventory, args.patched_documents]):
        parser.error('--check-logs runs its own configured editor and worker')
    if args.key_display_import and not args.key_display:
        parser.error('--key-display-import requires --key-display')
    if args.key_display_import and not args.private_session and not args.isolated_key_import:
        from gnome_exclusions import isolated_desktop
        return isolated_desktop(args.exe, args.output, args.key_display_import, '/signed-donor',
                                ['--key-display', args.key_display, '--key-display-import', '/signed-donor', '--isolated-key-import'])
    if args.private_session:
        try:
            return private_trial(args.exe, args.output, args.private_session, args.check_autostart,
                                 args.check_chooser or args.real_server or bool(args.paired_desktops), args.check_grant_label, args.patched_documents, args.check_tray, args.real_server, args.check_startup_settings, args.check_permission_draft, args.check_album_failure, args.check_final_inventory, args.check_logs, args.large_deletion, args.large_album_unassign, args.mixed_mode_delete, args.duplicate_names, args.duplicate_album_titles, args.imported_exclusions, args.new_folder_scope, args.filter_entry, args.overlapping_uploads, args.first_folder_album, args.named_mirror, args.library_mirror, args.scan_revision, args.key_display, args.key_display_import, args.upload_clock, args.cleanup_retry, args.check_appearance, args.pending_filters, args.remote_timestamps, args.missing_named_album, args.upload_queue_order, args.download_free_space, args.paired_desktops, args.failure_notification, args.folder_removal, args.large_upload_folder, args.three_modes, args.https_first_upload)
        except Exception as error:
            if args.key_display:
                import traceback
                frames = traceback.extract_tb(error.__traceback__)
                report = {'errorType': type(error).__name__, 'frames': [
                    f'{Path(f.filename).name}:{f.lineno} {f.name}' for f in frames]}
                (args.output / 'failure.json').write_text(json.dumps(report, indent=2) + '\n')
            raise
    if args.check_final_inventory and (args.check_autostart or args.check_chooser or args.check_grant_label or args.check_tray or args.real_server or args.check_startup_settings or args.check_permission_draft or args.check_album_failure):
        parser.error('--check-final-inventory runs its own configured editor and worker')
    if args.check_album_failure and (args.check_autostart or args.check_chooser or args.check_grant_label or args.check_tray or args.real_server or args.check_startup_settings or args.check_permission_draft):
        parser.error('--check-album-failure runs its own configured editor and worker')
    if args.check_permission_draft and (args.check_autostart or args.check_chooser or args.check_grant_label or args.check_tray or args.real_server or args.check_startup_settings):
        parser.error('--check-permission-draft runs its own folder and connection case')
    if args.check_startup_settings and (args.check_autostart or args.check_chooser or args.check_grant_label or args.check_tray or args.real_server):
        parser.error('--check-startup-settings runs its own folder and restart case')
    if args.real_server and (args.check_grant_label or args.check_autostart or args.check_tray):
        parser.error('--real-server runs its own first-run and restart case')
    if args.patched_documents and not args.check_grant_label:
        parser.error('--patched-documents requires --check-grant-label')
    args.output.mkdir(parents=True, exist_ok=True)
    with temporary_desktop() as work:
        env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy') and k not in ('DISPLAY', 'WAYLAND_DISPLAY', 'DBUS_SESSION_BUS_ADDRESS')}
        for variable in ('HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_STATE_HOME', 'XDG_RUNTIME_DIR'):
            path = work / variable.lower()
            path.mkdir(mode=0o700)
            env[variable] = str(path)
        if args.interrupted_first_start:
            from first_profile_start import interrupt_linux, state as persisted_state
            preparation = work / 'interrupted-bootstrap'
            preparation.mkdir(mode=0o700)
            profile = work / 'synthetic-profile'
            proof = interrupt_linux(args.exe.resolve().with_name('immich-folder-watch-worker'), profile, preparation)
            if (profile / 'prototype-v1').exists():
                raise AssertionError('The preparation already completed first-start publication')
            (args.output / 'interrupted-setup.json').write_text(json.dumps(proof, indent=2) + '\n')
        env.update(XDG_CURRENT_DESKTOP='GNOME', XDG_SESSION_TYPE='wayland', GSETTINGS_BACKEND='keyfile',
                   GIO_USE_VFS='local', ATSPI_DBUS_IMPLEMENTATION='dbus-daemon', LC_ALL='C.UTF-8', NO_PROXY='127.0.0.1')
        cmd = ['dbus-run-session', '--', sys.executable, str(Path(__file__).resolve()), '--exe', str(args.exe.resolve()),
               '--output', str(args.output.resolve()), '--private-session', str(work)]
        if args.failure_notification in ('delivery', 'delivery-control'):
            import gnome_notification_delivery
            cmd.insert(1, '--config-file=' + str(gnome_notification_delivery.bus_policy(work, True)))
        if args.paired_desktops:
            cmd.extend(['--paired-desktops', str(args.paired_desktops.resolve(strict=True))])
        if args.real_server:
            cmd.append('--real-server')
        if args.https_first_upload:
            for variable in ('SSL_CERT_FILE', 'SSL_CERT_DIR'):
                env.pop(variable, None)
            if args.https_video_clip:
                cmd.extend(['--https-video-clip', str(args.https_first_upload)])
            else:
                cmd.append('--https-first-upload')
        if args.three_modes:
            cmd.append('--three-modes')
        if args.large_upload_folder:
            cmd.extend(['--large-upload-folder', args.large_upload_folder])
        if args.cleanup_retry:
            cmd.extend(['--cleanup-retry', args.cleanup_retry])
        if args.upload_clock:
            cmd.extend(['--upload-clock', args.upload_clock])
        if args.library_mirror:
            cmd.extend(['--library-mirror', args.library_mirror])
        if args.named_mirror:
            cmd.extend(['--named-mirror', args.named_mirror])
        if args.first_folder_album:
            cmd.extend(['--first-folder-album', args.first_folder_album])
        if args.check_startup_settings:
            cmd.append('--check-startup-settings')
        if args.check_permission_draft:
            cmd.extend(['--check-permission-draft', args.check_permission_draft])
        if args.check_album_failure:
            cmd.append('--check-album-failure')
        if args.check_final_inventory:
            cmd.append('--check-final-inventory')
        if args.check_appearance:
            env['GSETTINGS_BACKEND'] = 'dconf'
            cmd.append('--check-appearance')
        if args.check_logs:
            cmd.extend(['--check-logs', args.check_logs])
        if args.new_folder_scope:
            cmd.extend(['--new-folder-scope', args.new_folder_scope])
        if args.overlapping_uploads:
            cmd.extend(['--overlapping-uploads', args.overlapping_uploads])
        if args.key_display:
            cmd.extend(['--key-display', args.key_display])
            if args.key_display_import:
                cmd.extend(['--key-display-import', str(args.key_display_import.resolve(strict=True))])
                env.update(FLATPAK_USER_DIR=str(work / 'flatpak-user'), FLATPAK_SYSTEM_DIR=str(work / 'flatpak-system'))
        if args.folder_removal:
            cmd.extend(['--folder-removal', args.folder_removal])
        if args.scan_revision:
            cmd.extend(['--scan-revision', args.scan_revision])
        if args.failure_notification:
            cmd.extend(['--failure-notification', args.failure_notification])
        if args.download_free_space:
            cmd.extend(['--download-free-space', args.download_free_space])
        if args.upload_queue_order == 'batch-interval':
            cmd.append('--upload-batch-interval')
        elif args.upload_queue_order:
            cmd.extend(['--upload-queue-order', args.upload_queue_order])
        if args.missing_named_album:
            cmd.extend(['--missing-named-album', args.missing_named_album])
        if args.remote_timestamps:
            cmd.append('--remote-timestamps')
        if args.pending_filters:
            cmd.extend(['--pending-filters', args.pending_filters])
        if args.filter_entry:
            cmd.extend(['--filter-entry', args.filter_entry])
        if args.imported_exclusions:
            cmd.extend(['--imported-exclusions', str(args.imported_exclusions.resolve(strict=True))])
            env.update(FLATPAK_USER_DIR=str(work / 'flatpak-user'), FLATPAK_SYSTEM_DIR=str(work / 'flatpak-system'))
        if args.large_deletion:
            cmd.extend(['--large-deletion', args.large_deletion])
        if args.large_album_unassign:
            cmd.extend(['--large-album-unassign', args.large_album_unassign])
        if args.duplicate_album_titles:
            cmd.extend(['--duplicate-album-titles', args.duplicate_album_titles])
        if args.duplicate_names:
            cmd.extend(['--duplicate-names', args.duplicate_names])
        if args.mixed_mode_delete:
            cmd.extend(['--mixed-mode-delete', args.mixed_mode_delete])
        if args.check_autostart:
            cmd.append('--check-autostart')
        if args.check_chooser:
            cmd.append('--check-chooser')
        if args.check_tray:
            cmd.append('--check-tray')
        if args.check_grant_label:
            cmd.append('--check-grant-label')
        if args.patched_documents:
            binary = args.patched_documents.resolve(strict=True)
            assert hashlib.sha256(binary.read_bytes()).hexdigest() == PATCHED_DOCUMENTS_SHA256
            # The private bus reads only this test user's override. A short symlink
            # gives Exec a path independent of quoting in the checkout location.
            launcher = work / 'test-documents'
            launcher.symlink_to(binary)
            service = Path(env['XDG_DATA_HOME']) / 'dbus-1/services/org.freedesktop.portal.Documents.service'
            service.parent.mkdir(parents=True)
            service.write_text(f'[D-BUS Service]\nName=org.freedesktop.portal.Documents\nExec={launcher}\n')
            cmd.extend(['--patched-documents', str(binary)])
        if args.download_free_space:
            import download_free_space
            cmd = download_free_space.namespaced(cmd)
        if args.check_logs in ('native-target', 'native-target-control'):
            import gnome_log_journal
            cmd = gnome_log_journal.wrap(cmd, work, args.output.resolve())
        session_log = (work if args.key_display else args.output) / 'private-session.log'
        with session_log.open('w') as log:
            try:
                timeout = (395 if args.failure_notification == 'retained' else 330 if args.paired_desktops
                           else 280 if args.check_tray or args.first_folder_album or args.named_mirror or args.library_mirror or args.three_modes or args.https_first_upload else 180)
                subprocess.run(cmd, env=env, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=timeout)
                if args.interrupted_first_start:
                    assert (profile / 'prototype-v1').read_bytes() == b'Immich Folder Watch private Rust prototype profile v1\n'
                    database = profile / 'active/sync-state.db'
                    for item in (profile, database):
                        before = proof['interruptedTree'][item.relative_to(profile).as_posix()]['identity']
                        after = item.stat()
                        assert before == [after.st_dev, after.st_ino]
                    report_path = args.output / 'result.json'
                    report = json.loads(report_path.read_bytes())
                    rows, clocks = persisted_state(database)
                    row, = rows
                    clock, = clocks
                    assert row[1:] == ('from-gnome.png', report['assetId'], report['originalBytes'])
                    assert clock[1] == report['lastSuccessfulSync']
                    report['recoveredMapping'] = dict(rowId=row[0], filename=row[1], assetId=row[2], bytes=row[3],
                                                      accountClock=clock[1], databaseIdentity=proof['interruptedTree']['active/sync-state.db']['identity'])
                    report_path.write_text(json.dumps(report, indent=2) + '\n')
            finally:
                # The Documents service can still be releasing its FUSE mount after the private bus exits.
                mount = Path(env['XDG_RUNTIME_DIR']) / 'doc'
                def portal_unmounted():
                    return subprocess.run(['findmnt', '--nocanonicalize', '--mountpoint', mount],
                                          stdout=subprocess.DEVNULL, stderr=log).returncode == 1
                wait_for(portal_unmounted, 'private Documents portal to release its mount')


if __name__ == '__main__':
    main()

"""Exercise refusal and recovery through the private GNOME session's stock portals."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import socket
import time


STORE = 'org.freedesktop.impl.portal.PermissionStore'
DENIED = 'Login startup: The Background permission request was cancelled or denied'
RETRY = 'Check login startup again'


def responses(text, portal_owner):
    """Keep only the application's response type and code. Check the actual sender and destination."""
    header = (r'^signal [^\n]*?sender=' + re.escape(portal_owner) +
              r' -> destination=:(\d+)\.(\d+) [^\n]*?path=/org/freedesktop/portal/desktop/request/\1_\2/'
              r'ifw_(background_\d+_\d+|\d+); interface=org.freedesktop.portal.Request; member=Response\n'
              r'\s+uint32 (\d+)\n')
    return [['background' if token.startswith('background_') else 'folder', int(code)]
            for _, _, token, code in re.findall(header, text, re.MULTILINE)]


def validate(report):
    p = report['portal']
    assert p['uid'] == 1000 and p['chooserCancelled'] is True and p['chooserBackend'] == 'nautilus'
    assert p['responses'] == [['background', 1], ['background', 0], ['background', 1], ['background', 0],
                              ['background', 1], ['folder', 1]]
    assert p['permissions'] == ['no', 'yes', 'no', 'yes', 'no']
    assert 0 <= p['rapidDelayMs'] < 2000 and p['message'] == DENIED
    assert p['denials'] == [dict(enabled=on, preserved=True, initiallyVisible=True, visibleAfterPoll=True,
                                 explicitRetry=True, checkedAfterRetry=on) for on in (False, True, False)]
    assert p['initial'] == p['afterChooser'] == p['restart']
    assert p['initial']['grants'] == 0 and p['initial']['mappings'] == 0
    assert p['initial']['neighborAccess'] == 'hidden'
    assert p['initialEditor'] != p['restartedEditor'] and p['initialWorker'] != p['restartedWorker']
    assert all(p[key] is True for key in ('enabled', 'disabled', 'sameWatcher', 'uncheckedAfterRestart',
                                         'chooserTitle', 'chooserActive', 'samePath', 'entryAbsent', 'selectionOff'))


def trial(report, shell, bus):
    from gi.repository import Gio, GLib
    import login_profiles as login
    from gnome_trial import APP, REF, command, sha
    from session import checked_start, check_alive, wait_for

    home = Path.home()
    assert (__debug__ and os.getuid() == 1000 and home == Path('/tmp/home') and report['mode'] == 'installed-portal'
            and os.environ['XDG_RUNTIME_DIR'] == f'/run/user/{os.getuid()}' and os.environ['WAYLAND_DISPLAY'] == 'ifw-flatpak-wayland'
            and os.environ['FLATPAK_USER_DIR'] == str(home/'.local/share/flatpak')
            and [name for _, name in socket.if_nameindex()] == ['lo'] and shell.poll() is None)
    build = report['first']
    root = home/'.var/app'/APP
    profile, media = root/'data/Synthetic profile', root/'data/Synthetic camera'
    record = root/'config/ifw-portal-login-v2/selection.json'
    neighbor = home/'Unshared camera'
    assert not (profile.exists() or login.ENTRY.exists() or record.exists() or login.bus_names())
    media.mkdir(parents=True)
    neighbor.mkdir()
    data = login.worker(profile, 'describe')
    data.update(serverUrl='http://127.0.0.1:9/api', apiKey='synthetic-portal-check', allowInsecureHttp=True,
                sources=[dict(path=str(media), mode='uploadAll', extensions=['.png'])])
    login.worker(profile, 'save', data)
    p = report['portal'] = dict(uid=os.getuid(), processes=login.portal_processes(), responses=[], permissions=[], denials=[])

    def call(service, location, method, signature, *args):
        return bus.call_sync(service, location, service, method, GLib.Variant(signature, args), None,
                             Gio.DBusCallFlags.NONE, 5000, None).unpack()

    portal_owner, = call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'GetNameOwner',
                         '(s)', 'org.freedesktop.portal.Desktop')
    store_path = '/org/freedesktop/impl/portal/PermissionStore'

    def permission(value):
        assert value in ('yes', 'no')
        call(STORE, store_path, 'SetPermission', '(sbssas)', 'background', True, 'background', APP, [value])
        verify_permission(value)
        p['permissions'].append(value)

    def verify_permission(value):
        table, _ = call(STORE, store_path, 'Lookup', '(ss)', 'background', 'background')
        assert table[APP] == [value]

    def state():
        # A cancelled chooser must not create even one persistent document
        # in this fresh desktop. Read the store directly, independently of FUSE.
        grants, = call(STORE, store_path, 'List', '(s)', 'documents')
        active = profile/'active'
        return dict(config=sha(active/'config.yaml'), database=(active/'sync-state.db').stat().st_ino,
                    grants=len(grants), mappings=len(login.rows(profile)),
                    neighborAccess=command(['flatpak', '--user', 'info', '--file-access='+str(neighbor), REF]))

    def trace():
        check_alive(monitor, log)
        return responses(log.read_text(), portal_owner)

    def response(kind, expected):
        found = wait_for(lambda: trace()[len(p['responses']):], 6, 'No matching portal response')
        assert found == [[kind, expected]]
        p['responses'].extend(found)

    def option(app, enabled):
        def ready():
            node = login.control(login.LABEL, ('check box',), application=app)
            assert node.app.bus_name == app
            flags = node.get_state_set()
            if (flags.contains(login.Atspi.StateType.ENABLED)
                    and flags.contains(login.Atspi.StateType.CHECKED) == enabled):
                return node
        return wait_for(ready, 5, 'The login setting did not become available')

    def denied(app, enabled=False, *, disabled_at=None):
        assert login.ENTRY.exists() == enabled
        previous = record.read_bytes() if record.exists() else None
        entry = login.entry() if enabled else None
        observed = dict(enabled=enabled, initiallyVisible=False, visibleAfterPoll=False, explicitRetry=False)
        p['denials'].append(observed)
        node = option(app, enabled)
        if disabled_at is not None:
            p['rapidDelayMs'] = int((time.monotonic() - disabled_at)*1000)
        assert login.Atspi.Action.do_action(node, 0)
        response('background', 1)
        try:
            message = login.control(DENIED, ('label',), application=app)
            assert message.app.bus_name == app and message.get_name() == DENIED
            p['message'] = message.get_name()
            observed['initiallyVisible'] = True
            time.sleep(2.5)
            assert login.control(DENIED, ('label',), application=app).app.bus_name == app
            observed['visibleAfterPoll'] = True
        except TimeoutError:
            # Retain later recovery and cancellation observations as well.
            # validate() still rejects loss of the error or the retry action.
            observed['checkedWithoutRetry'] = login.checked(app)
        verify_permission('no')
        if observed['visibleAfterPoll']:
            login.click(RETRY, ('button',), app)
            option(app, enabled)
            observed.update(explicitRetry=True, checkedAfterRetry=login.checked(app))
        assert login.checked(app) == enabled
        assert (login.entry() if login.ENTRY.exists() else None) == entry
        assert (record.read_bytes() if record.exists() else None) == previous
        assert not record.with_name('selection.next').exists() and state() == p['initial']
        observed['preserved'] = True

    def cancel(app):
        login.click('Folders', login.TABS, app)
        login.click(str(media), login.TABS, app)

        def path():
            field = login.control('Local folder', ('entry', 'text'), application=app)
            return login.Atspi.Text.get_text(field, 0, -1)

        assert path() == str(media)
        bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties', 'Set',
                      GLib.Variant('(ssv)', ('org.gnome.Shell', 'OverviewActive', GLib.Variant('b', False))),
                      None, Gio.DBusCallFlags.NONE, 3000, None)
        login.click('Choose folder…', ('button',), app)
        wait_for(lambda: 'string "Choose watched folder"' in log.read_text(), 6, 'No OpenFile request')
        wait_for(lambda: call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'NameHasOwner',
                              '(s)', 'org.gnome.Nautilus')[0], 10, 'Nautilus did not start')
        pid, = call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'GetConnectionUnixProcessID',
                    '(s)', 'org.gnome.Nautilus')
        backend = (Path('/proc')/str(pid)/'exe').readlink().name
        assert backend == 'nautilus' and shell.poll() is None
        # Wake the private keyboard with Shift, then send Escape while the
        # real chooser is pending. Its code 1 response proves cancellation.
        remote = 'org.gnome.Mutter.RemoteDesktop'
        session, = call(remote, '/org/gnome/Mutter/RemoteDesktop', 'CreateSession', '()')

        def send(method, params=None):
            bus.call_sync(remote, session, remote+'.Session', method, params, None,
                          Gio.DBusCallFlags.NONE, 3000, None)

        def chooser_visible(require_active=False):
            ctx = GLib.MainContext.default()
            while ctx.pending():
                ctx.iteration(False)
            desktop = login.Atspi.get_desktop(0)
            desktop.clear_cache()
            queue = [node for i in range(desktop.get_child_count())
                     if (node := desktop.get_child_at_index(i)) and node.get_process_id() == pid]
            for _ in range(500):
                if not queue:
                    break
                node = queue.pop(0)
                if not node:
                    continue
                node.clear_cache()
                if node.get_name() == 'Choose watched folder' and node.get_role_name() == 'frame':
                    states = node.get_state_set()
                    if (states.contains(login.Atspi.StateType.SHOWING)
                            and (not require_active or states.contains(login.Atspi.StateType.ACTIVE))):
                        return True
                queue.extend(node.get_child_at_index(i) for i in range(min(65, node.get_child_count())))
            return False

        send('Start')
        try:
            p['chooserTitle'] = wait_for(chooser_visible, 15, 'No native Nautilus folder chooser')
            for key in (42, 1):
                if key == 1:
                    # A visible Nautilus frame can still be waiting for keyboard focus.
                    p['chooserActive'] = wait_for(lambda: chooser_visible(require_active=True), 6,
                                                   'Nautilus folder chooser did not become active')
                assert trace() == p['responses']
                for down in (True, False):
                    send('NotifyKeyboardKeycode', GLib.Variant('(ub)', (key, down)))
                    time.sleep(.10)
            time.sleep(.5)
        finally:
            send('Stop')
        response('folder', 1)
        assert path() == str(media)
        p.update(chooserCancelled=True, samePath=True, chooserBackend=backend)

    with ExitStack() as stack:
        # This temporary trace never leaves the isolated tmpfs.
        log = Path('/tmp/responses.log')
        monitor = checked_start(stack, ['stdbuf', '-oL', 'dbus-monitor', '--session',
                                "type='method_call',interface='org.freedesktop.portal.FileChooser',member='OpenFile'",
                                "type='signal',interface='org.freedesktop.portal.Request',member='Response'"], log)
        wait_for(lambda: check_alive(monitor, log) or 'NameAcquired' in log.read_text(), 5, 'No private observer')
        with login.editor('denial', profile, build) as (app, owner):
            p.update(initial=state(), initialEditor=owner['editor'], initialWorker=owner['worker'])
            permission('no')
            denied(app)
            permission('yes')
            login.set_current(app, True)
            response('background', 0)
            assert json.loads(record.read_bytes()) == [str(profile), None]
            p['enabled'] = True
            permission('no')
            denied(app, enabled=True)
            permission('yes')
            login.set_current(app, False)
            disabled_at = time.monotonic()
            response('background', 0)
            assert record.read_bytes() == b'null'
            p['disabled'] = True
            permission('no')
            denied(app, disabled_at=disabled_at)
            cancel(app)
            assert login.images(profile, build, set(), None) == owner
            p.update(sameWatcher=True, afterChooser=state())
        with login.editor('denial-restart', profile, build) as (app, owner):
            verify_permission('no')
            p.update(restartedEditor=owner['editor'], restartedWorker=owner['worker'], restart=state(),
                     uncheckedAfterRestart=not login.checked(app), entryAbsent=not login.ENTRY.exists(),
                     selectionOff=record.read_bytes() == b'null')
        assert trace() == p['responses'] and shell.poll() is None
    validate(report)

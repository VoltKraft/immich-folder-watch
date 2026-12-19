"""Activate the installed editor through a warning in the private GNOME Shell."""
from contextlib import ExitStack
from pathlib import Path
import re
import time

DIRECT = 'org.freedesktop.Notifications'
PORTAL = 'org.freedesktop.portal.Notification'
DESKTOP = 'org.freedesktop.portal.Desktop'
REJECTED = 'The desktop notification service did not accept a notification.'
ENDED = 'Desktop notification observation ended.'


def portal_request(trace, editor, body):
    """Match the frontend request from the profile's elected connection."""
    header = (r'(?m)^method call [^\n]* sender=' + re.escape(editor) + r' -> destination=' + re.escape(DESKTOP)
              + r' [^\n]*; interface=' + re.escape(PORTAL) + r'; member=AddNotification\n   string "([^"]+)"\n')
    message = re.search(header, trace)
    if not message:
        return None
    fields = re.split(r'(?m)^(?:method call|signal) ', trace[message.end():], maxsplit=1)[0]
    sent = dict(re.findall(r'string "([^"]+)"\s+variant\s+string "([^"]+)"', fields))
    action = sent.pop('default-action', '')
    if sent == {'body': body, 'title': 'Immich Folder Watch'} and re.fullmatch('ifw-open-[1-9][0-9]*', action):
        return message[1], action
    return None


def portal_action(trace, owner, identifier, action):
    # The portal can broadcast signals. A GTK action or another profile's ID
    # does not prove delivery to the application that issued this notice.
    return re.search(r'(?m)^signal [^\n]* sender=' + re.escape(owner) + r' [^\n]*; interface='
                     + re.escape(PORTAL) + r'; member=ActionInvoked\n   string "'
                     + re.escape(identifier) + r'"\n   string "' + re.escape(action) + r'"$', trace)


def click_notice(stack, bus, shell):
    """Use Mutter input on this session's virtual monitor, never an injected D-Bus action."""
    from gi.repository import Gio, GLib
    import gnome_failure_notification as warnings
    from gnome_notification_replacement import visible_labels
    from gnome_trial import OUT, RUNTIME_DIR
    from session import checked_start, check_alive, wait_for

    remote = 'org.gnome.Mutter.RemoteDesktop'
    screen = 'org.gnome.Mutter.ScreenCast'
    display = 'org.gnome.Mutter.DisplayConfig'

    def call(owner, path, interface, method, params=None):
        return bus.call_sync(owner, path, interface, method, params, None,
                             Gio.DBusCallFlags.NONE, 3000, None).unpack()

    if not (RUNTIME_DIR/'pipewire-0').is_socket():
        log = OUT/'pipewire.log'
        pw = checked_start(stack, ['pipewire'], log)
        wait_for(lambda: check_alive(pw, log) or (RUNTIME_DIR/'pipewire-0').is_socket(),
                 8, 'The private PipeWire server did not start')
        checked_start(stack, ['wireplumber'], OUT/'wireplumber.log')
    session, = call(remote, '/org/gnome/Mutter/RemoteDesktop', remote, 'CreateSession')

    def emit(method, signature=None, *values):
        return call(remote, session, remote+'.Session', method,
                    GLib.Variant(signature, values) if signature else None)

    monitor, = call(display, '/org/gnome/Mutter/DisplayConfig', display, 'GetCurrentState')[1]
    session_id, = call(remote, session, 'org.freedesktop.DBus.Properties', 'Get',
                       GLib.Variant('(ss)', (remote+'.Session', 'SessionId')))
    capture, = call(screen, '/org/gnome/Mutter/ScreenCast', screen, 'CreateSession',
                    GLib.Variant('(a{sv})', ({'remote-desktop-session-id': GLib.Variant('s', session_id)},)))
    stream, = call(screen, capture, screen+'.Session', 'RecordMonitor',
                   GLib.Variant('(sa{sv})', (monitor[0][0], {})))
    streams = []
    subscription = bus.signal_subscribe(screen, screen+'.Stream', 'PipeWireStreamAdded', stream, None,
                                       Gio.DBusSignalFlags.NONE, lambda *args: streams.append(args[5].unpack()[0]))
    stack.callback(bus.signal_unsubscribe, subscription)
    emit('Start')
    stack.callback(emit, 'Stop')

    def active_monitor():
        context = GLib.MainContext.default()
        while context.pending():
            context.iteration(False)
        return streams

    video, = wait_for(active_monitor, 8, 'The monitor did not deliver a capture node')
    screen_log = OUT/'display.log'
    renderer = checked_start(stack, ['gst-launch-1.0', '-q', 'pipewiresrc', f'path={video}', '!',
                                    'videoconvert', '!', 'pngenc', '!', 'multifilesink', 'max-files=2',
                                    'location=/tmp/frame-%07d.png'], screen_log)

    def capture_frame(label):
        def capture():
            check_alive(renderer, screen_log)
            for frame in sorted(Path('/tmp').glob('frame-*.png'), reverse=True):
                try:
                    image = frame.read_bytes()
                except FileNotFoundError:
                    continue
                if image.endswith(b'IEND\xaeB`\x82'):
                    (OUT/label).write_bytes(image)
                    return True
        wait_for(capture, 6, 'The private GNOME Shell frame was unavailable')

    def in_overview():
        return call('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties',
                    'Get', GLib.Variant('(ss)', ('org.gnome.Shell', 'OverviewActive')))[0]

    if in_overview():
        for down in (True, False):
            emit('NotifyKeyboardKeycode', '(ub)', 1, down)
            time.sleep(.1)
        wait_for(lambda: not in_overview(), 6, 'The GNOME overview still covers the notification list')
    # Establish the virtual pointer before opening the list. Its first
    # activation can otherwise dismiss the popup after AT-SPI finds it.
    emit('NotifyPointerMotionAbsolute', '(sdd)', stream, 512., 384.)
    time.sleep(.65)
    capture_frame('hidden.png')
    # Super+V, followed by a physical click at the accessible Shell actor.
    for key, down in [(0xffeb, True), (ord('v'), True), (ord('v'), False), (0xffeb, False)]:
        emit('NotifyKeyboardKeysym', '(ub)', key, down)
        time.sleep(.08)
    time.sleep(.75)
    capture_frame('list.png')
    actor = wait_for(lambda: warnings.find_shell_notice(shell.pid, warnings.BODY, OUT), 8,
                     'The installed warning was absent from the GNOME notification list')
    assert len(visible_labels(shell.pid)) == 1, 'Expected exactly one visible warning'
    emit('NotifyPointerMotionAbsolute', '(sdd)', stream, actor['x'], actor['y'])
    time.sleep(.4)
    capture_frame('notice.png')
    for down in (True, False):
        emit('NotifyPointerButton', '(ib)', 0x110, down)
        time.sleep(.10)
    time.sleep(.65)
    capture_frame('after-click.png')
    return actor


def trial(report, shell, bus):
    """Check delivery, action routing, editor identity and recovery in one installed session."""
    import gnome_failure_notification as warnings
    import missing_named_album as fixture
    from gnome_trial import APP, OUT, REF, bus_names, command, control, sha
    from login_profiles import Atspi, TABS, click, images, send, wait_quit, worker
    from session import checked_start, check_alive, wait_for
    from gi.repository import Gio, GLib

    def owner(name):
        return bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                             'GetNameOwner', GLib.Variant('(s)', (name,)), None,
                             Gio.DBusCallFlags.NONE, 3000, None).unpack()[0]

    assert Path.home() == Path('/tmp/home') and not bus_names()
    command(['gsettings', 'set', 'org.gnome.desktop.interface', 'enable-animations', 'false'])
    command(['gsettings', 'set', 'org.gnome.desktop.session', 'idle-delay', '0'])
    data = Path.home()/'.var/app'/APP/'data'
    profile, media = data/'Profile', data/'Pictures'
    media.mkdir(parents=True)
    evidence = report['notification'] = dict(openedByNotification=False)
    build = report['first']
    with ExitStack() as stack:
        peer = stack.enter_context(fixture.albums.running_peer(fixture.Peer))
        fixture.initialize(peer)
        peer.albums[fixture.REMOTE_ALBUM] = fixture.TITLE
        draft = worker(profile, 'describe')
        draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=fixture.albums.download_order.KEY,
                     allowInsecureHttp=True, batchIntervalSeconds=1,
                     sources=[dict(path=str(media), mode='sync', albumName=fixture.TITLE, extensions=['.jpg'])])
        draft['localization']['language'] = 'en'
        worker(profile, 'save', draft)
        config = profile/'active/config.yaml'
        initial = sha(config)
        # Keep transient GNOME activation tokens on the private tmpfs.
        monitor = Path('/tmp/notifications.log')
        filters = [f"interface='{name}'" for name in
                   (DIRECT, PORTAL, 'org.freedesktop.impl.portal.Notification', 'org.gtk.Notifications')]
        watch = checked_start(stack, ['stdbuf', '-oL', 'dbus-monitor', '--session', *filters], monitor)
        wait_for(lambda: check_alive(watch, monitor) or 'NameAcquired' in monitor.read_text(),
                 5, 'The notification observer was not ready')
        log = OUT/'editor.log'
        app = checked_start(stack, ['flatpak', 'run', '--user', '--log-session-bus', '--env=WAYLAND_DEBUG=client',
                                    REF, '--profile', str(profile)], log)
        process = evidence['process'] = images(profile, build, set(), None)
        assert process['name'] in bus_names()
        name = process['name']
        evidence['editorBusName'] = owner(name)
        evidence['permissions'] = command(['flatpak', '--user', 'info', '--show-permissions', REF])
        wait_for(lambda: peer.album_reads, 15, 'Initial inventory did not run')
        control('Inactive', ('label',))
        assert warnings.BODY not in monitor.read_text()
        click('Connection', TABS, None)
        click(warnings.POLICY, TABS, None)
        control('Unsaved changes', ('label',))
        send(name, 'close')

        def surface():
            events = re.findall(r'xdg_toplevel[#@]\d+\.(set_app_id|destroy)\(', log.read_text(errors='replace'))
            return events[-1] if events else None

        wait_for(lambda: surface() == 'destroy', 8, 'Initial window was not hidden')
        reads = peer.album_reads
        fixture.hide(peer)
        wait_for(lambda: peer.album_reads > reads, 45, 'Missing album was not checked')
        def sent():
            check_alive(app, log)
            records = log.read_text(errors='replace')
            return (portal_request(monitor.read_text(), evidence['editorBusName'], warnings.BODY)
                    or REJECTED in records or ENDED in records)

        wait_for(sent, 18, 'The installed editor neither posted nor reported its warning')
        trace, messages = log.read_text(errors='replace'), monitor.read_text()
        evidence.update(hiddenBeforeClick=surface() == 'destroy', albumReads=peer.album_reads-reads,
                        directCalls=messages.count('interface='+DIRECT+'; member=Notify'),
                        portalCalls=messages.count('interface='+PORTAL+'; member=AddNotification'),
                        rejectedByEditor=REJECTED in trace or ENDED in trace,
                        proxy=[s for s in trace.splitlines() if 'Notification' in s or 'DENIED' in s])
        assert evidence['hiddenBeforeClick'] and images(profile, build, set(), None) == process
        if evidence['rejectedByEditor']:
            command(['flatpak', 'run', '--user', REF, '--profile', str(profile)])
            control('Desktop notification could not be sent', ('label',))
            click('Overview', TABS, None)
            control(fixture.ENGLISH, ('label',))
            evidence['failureShownOnReopen'] = True
        else:
            assert evidence['directCalls'] == 0 and evidence['portalCalls'] == 1
            assert DIRECT not in evidence['permissions']
            evidence['id'], evidence['defaultAction'] = portal_request(messages, evidence['editorBusName'], warnings.BODY)
            evidence['portalOwner'] = owner(DESKTOP)
            if report['mode'] == 'notification-repeat':
                # Keep the first warning unread through the real five-minute interval.
                offset = monitor.stat().st_size
                def replacement():
                    check_alive(app, log)
                    time.sleep(.5)
                    return portal_request(monitor.read_bytes()[offset:].decode(), evidence['editorBusName'], warnings.BODY)

                second_id, action = wait_for(replacement, 335, 'No replacement warning after five minutes')
                assert second_id == evidence['id'] and action != evidence['defaultAction']
                assert owner(DESKTOP) == evidence['portalOwner'] and surface() == 'destroy'
                messages = monitor.read_text()
                times = re.findall(r'(?m)^method call time=([0-9.]+) .*; interface=' + re.escape(PORTAL)
                                   + r'; member=AddNotification$', messages)
                first, second = map(float, times)
                assert 299 <= second-first < 335 and 'member=ActionInvoked' not in messages
                assert 'interface='+DIRECT+'; member=Notify' not in messages
                evidence.update(portalCalls=2, firstAction=evidence['defaultAction'], defaultAction=action,
                                replacementSeconds=second-first)
                assert images(profile, build, set(), None) == process
            assert not any(token in messages for token in [str(media), fixture.albums.download_order.KEY,
                                                            fixture.TITLE, 'http://', 'https://'])
            offset = monitor.stat().st_size
            evidence['actor'] = click_notice(stack, bus, shell)
            def activated():
                events = monitor.read_bytes()[offset:].decode()
                return portal_action(events, evidence['portalOwner'], evidence['id'], evidence['defaultAction'])
            action = wait_for(activated, 8, 'The desktop did not deliver the default notification action')
            evidence['action'] = action[0]
            wait_for(lambda: surface() == 'set_app_id', 10, 'The action did not reopen the hidden window')
            control('Sync error', ('label',))
            control(fixture.ENGLISH, ('label',))
            evidence['openedByNotification'] = True
        click('Connection', TABS, None)
        control('Unsaved changes', ('label',))
        assert not control(warnings.POLICY, ('check box',)).get_state_set().contains(Atspi.StateType.CHECKED)
        evidence['draftRetained'] = True
        (OUT/'notifications.log').write_text('\n'.join(
            line for line in monitor.read_text().splitlines() if line.startswith(('method call ', 'signal ')))+'\n')
        assert images(profile, build, set(), None) == process and sha(config) == initial
        fixture.publish(peer)
        photo = media/fixture.REMOTE_NAME
        wait_for(lambda: photo.is_file() and fixture.albums.state(profile)[0], 45, 'Recovery transfer missing')
        assert photo.read_bytes() == peer.assets[fixture.REMOTE_ID]['bytes']
        assert peer.originals == [fixture.REMOTE_ID] and not peer.mutations
        evidence.update(recoveredSha256=sha(photo), unchangedConfigSha256=initial)
        click('Quit', TABS, None)
        click('Discard and quit', TABS, None)
        assert app.wait(timeout=12) == 0
        wait_quit(process)
        assert evidence['openedByNotification'], 'The installed editor could not deliver its notification'

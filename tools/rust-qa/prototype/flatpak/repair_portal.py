"""Repair one saved Documents portal source through the ordinary installed GNOME editor."""
from contextlib import ExitStack, contextmanager, nullcontext
import errno
import fcntl
import json
from pathlib import Path
import re
import time

import gi
gi.require_version('Atspi', '2.0')
from gi.repository import Atspi, Gio, GLib

from first_profile_start import state
from gnome_named_mirror import observe_transfers
from gnome_trial import APP, OUT, REF, RUNTIME_DIR, command, control, desktop, files_at, installed_worker, sha
from immich_server import Peer, PERMISSIONS, create_api_keys, png
from session import check_alive, checked_start, wait_for

CONTROL = '6db0f777fa643773e802dbdd75d512fbf24802b5'
BUTTONS = ('button', 'toggle button', 'radio button', 'check box')
MANUAL = 'Edit folder path manually'


def click(name, *, pattern=False):
    node = control(name, BUTTONS, pattern=pattern)
    assert Atspi.Action.do_action(node, 0), name


def field(name):
    return control(name, ('entry', 'text'))


def text(name):
    return Atspi.Text.get_text(field(name), 0, -1)


def type_value(name, value):
    assert Atspi.EditableText.set_text_contents(field(name), value), name
    wait_for(lambda: text(name) == value, 8, f'{name} did not retain the entered value')


@contextmanager
def wayland_input(observed):
    """Use only the disposable compositor and the mapped product surface in this run."""
    assert RUNTIME_DIR == Path('/run/user/0') and Path.home() == Path('/tmp/home')
    remote = 'org.gnome.Mutter.RemoteDesktop'
    screen = 'org.gnome.Mutter.ScreenCast'
    display = 'org.gnome.Mutter.DisplayConfig'
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    log = OUT/'edit-existing-desktop.log'

    def call(owner, path, interface, method, params=None):
        return bus.call_sync(owner, path, interface, method, params, None,
                             Gio.DBusCallFlags.NONE, 3000, None).unpack()

    with ExitStack() as stack:
        if not (RUNTIME_DIR/'pipewire-0').is_socket():
            audio_log = OUT/'undo-pipewire.log'
            pw = checked_start(stack, ['pipewire'], audio_log)
            wait_for(lambda: check_alive(pw, audio_log) or (RUNTIME_DIR/'pipewire-0').is_socket(),
                     8, 'The private PipeWire server did not start')
            checked_start(stack, ['wireplumber'], OUT/'undo-wireplumber.log')
        session, = call(remote, '/org/gnome/Mutter/RemoteDesktop', remote, 'CreateSession')

        def send(method, signature=None, *values):
            return call(remote, session, remote+'.Session', method,
                        GLib.Variant(signature, values) if signature else None)

        monitor = call(display, '/org/gnome/Mutter/DisplayConfig', display, 'GetCurrentState')[1][0][0][0]
        session_id, = call(remote, session, 'org.freedesktop.DBus.Properties', 'Get',
                           GLib.Variant('(ss)', (remote+'.Session', 'SessionId')))
        capture, = call(screen, '/org/gnome/Mutter/ScreenCast', screen, 'CreateSession',
                        GLib.Variant('(a{sv})', ({'remote-desktop-session-id': GLib.Variant('s', session_id)},)))
        stream, = call(screen, capture, screen+'.Session', 'RecordMonitor',
                       GLib.Variant('(sa{sv})', (monitor, {})))
        streams = []
        subscription = bus.signal_subscribe(screen, screen+'.Stream', 'PipeWireStreamAdded', stream, None,
                Gio.DBusSignalFlags.NONE, lambda *args: streams.append(args[5].unpack()[0]))
        stack.callback(bus.signal_unsubscribe, subscription)
        send('Start')
        stack.callback(send, 'Stop')

        def key(code, down):
            # Linux evdev codes, independent of temporary keysym mappings.
            send('NotifyKeyboardKeycode', '(ub)', code, down)
            time.sleep(.08)

        def tap(code):
            key(code, True)
            key(code, False)

        def move(x, y):
            send('NotifyPointerMotionAbsolute', '(sdd)', stream, float(x), float(y))
            time.sleep(.15)

        def button():
            for down in (True, False):
                send('NotifyPointerButton', '(ib)', 0x110, down)
                time.sleep(.10)

        tap(42)  # Shift activates the virtual keyboard.
        def leave_overview():
            for _ in range(3):
                active, = call('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties',
                               'Get', GLib.Variant('(ss)', ('org.gnome.Shell', 'OverviewActive')))
                if not active:
                    return
                tap(1)  # Escape the initial GNOME overview.
                time.sleep(.35)
            raise RuntimeError('The private GNOME overview still covers the window')

        leave_overview()
        def locate():
            leave_overview()
            def stream_node():
                context = GLib.MainContext.default()
                while context.pending():
                    context.iteration(False)
                return streams
            video, = wait_for(stream_node, 6, 'The private GNOME monitor did not deliver a capture node')
            monitor_log = OUT/'undo-capture.log'
            captured = OUT/'undo-desktop.png'
            renderer = checked_start(stack, ['gst-launch-1.0', '-q', 'pipewiresrc', f'path={video}', '!',
                        'videoconvert', '!', 'pngenc', '!', 'multifilesink', 'max-files=2',
                        'location=/tmp/undo-monitor-%07d.png'], monitor_log)
            def picture():
                check_alive(renderer, monitor_log)
                for frame in sorted(Path('/tmp').glob('undo-monitor-*.png'), reverse=True):
                    try:
                        data = frame.read_bytes()
                    except FileNotFoundError:
                        continue
                    if data.endswith(b'IEND\xaeB`\x82'):
                        captured.write_bytes(data)
                        return True
            wait_for(picture, 8, 'No frame from the private GNOME monitor')
            surface = re.search(r'get_xdg_surface\(new id xdg_surface[#@]\d+, (wl_surface[#@]\d+)\)',
                                log.read_text()).group(1)
            # Wayland does not expose a global window origin. Measure it with two
            # monitor motions and the coordinates delivered to this exact surface.
            move(500, 376)
            prefix = len(log.read_text(errors='replace'))
            move(512, 384)

            def motion():
                trace = log.read_text(errors='replace')
                entries = re.findall(r'wl_pointer[#@]\d+\.enter\(\d+, (wl_surface[#@]\d+),', trace)
                coords = re.findall(r'wl_pointer[#@]\d+\.motion\(\d+, ([\d.]+), ([\d.]+)\)', trace[prefix:])
                if entries and entries[-1] == surface and coords:
                    return tuple(map(float, coords[-1]))
            sx, sy = wait_for(motion, 5, 'The product did not receive monitor motion on its Wayland surface')
            origin = (512-sx, 384-sy)
            observed['screenInput'] = dict(monitor=monitor, surface=surface, windowOrigin=origin)

            def point(node):
                rect = Atspi.Component.get_extents(node, Atspi.CoordType.WINDOW)
                move(origin[0]+rect.x+rect.width/2, origin[1]+rect.y+rect.height/2)
                button()

            return point

        move(512, 384)
        yield locate, key, tap
        observed['waylandKeyboardEvents'] = {
            event: len(re.findall(r'wl_keyboard[#@]\d+\.' + event + r'\(', log.read_text()))
            for event in ('enter', 'leave', 'key')
        }
        assert observed['waylandKeyboardEvents']['key'] > 0


def undo_path_edit(observed, grant, toggle, keyboard):
    def focused():
        return field('Local folder').get_state_set().contains(Atspi.StateType.FOCUSED)

    locate, key, tap = keyboard
    point = locate()
    point(field('Local folder'))
    wait_for(focused, 5, 'The read-only Local folder field did not take keyboard focus')
    shown = text('Local folder')
    observed.update(displayHadKeyboardFocus=True, focusedDisplayAttempt=shown,
                    distinctHostDisplay=shown != str(grant))
    assert observed['distinctHostDisplay'], 'The native Undo comparison requires a distinct host label'
    time.sleep(1.2)
    point(control(MANUAL, ('check box',)))
    toggle()
    point(field('Local folder'))
    wait_for(focused, 5, 'The editable Local folder field did not take keyboard focus')
    time.sleep(1.2)
    log = OUT/'edit-existing-desktop.log'
    start = len(log.read_text(errors='replace'))
    tap(107)  # End
    tap(45)   # x
    wait_for(lambda: text('Local folder') == str(grant)+'x', 5, 'The native edit did not reach the raw path')
    observed['nativeTyped'] = text('Local folder')
    time.sleep(1.2)
    values = []
    for _ in range(4):
        assert focused()
        key(29, True)  # Ctrl+Z
        try:
            tap(44)
        finally:
            key(29, False)
        if not values:
            wait_for(lambda: text('Local folder') != str(grant)+'x', 5, 'Ctrl+Z did not undo the native edit')
        values.append(text('Local folder'))
    assert values == [str(grant)]*4, values
    observed['nativeUndoValues'] = values
    expected = [(107, 1), (107, 0), (45, 1), (45, 0)] + [(29, 1), (44, 1), (44, 0), (29, 0)]*4
    by_keyboard = {}
    trace = log.read_text(errors='replace')[start:]
    for keyboard_id, code, down in re.findall(r'wl_keyboard[#@](\d+)\.key\(\d+, \d+, (\d+), ([01])\)', trace):
        by_keyboard.setdefault(keyboard_id, []).append((int(code), int(down)))
    observed['verifiedWaylandKeyboards'] = [device for device, events in by_keyboard.items() if events == expected]
    assert observed['verifiedWaylandKeyboards'], 'No Wayland keyboard delivered the complete End, x and Ctrl+Z sequence'


def edit_existing(report, media, grant, baseline, config, legacy, keyboard):
    click('Folders')
    # A stock portal may return an original name or just the capability path.
    click(f'(?:{re.escape(str(media))}|{re.escape(str(grant))})', pattern=True)
    assert text('Immich album') == baseline['albumName']
    observed = report['pathEdit'] = dict(initialDisplay=text('Local folder'), initialYamlSha256=sha(config))
    assert observed['initialDisplay'] in (str(media), str(grant))
    if legacy:
        try:
            observed['directTextAction'] = bool(Atspi.EditableText.set_text_contents(field('Local folder'), str(media)))
        except GLib.Error as error:
            if not any(detail in str(error).lower() for detail in ('not supported', 'not implemented', 'unknownmethod', 'unknowninterface')):
                raise
            observed['readOnlyActionError'] = str(error)
        # Exercise Save and apply even when the display field ignored typing.
        # Editing and restoring the album makes the save action available.
        type_value('Immich album', baseline['albumName'] + ' temporary')
        type_value('Immich album', baseline['albumName'])
    else:
        observed['undoRequested'] = bool(keyboard)
        toggle = control(MANUAL, ('check box',))
        assert not toggle.get_state_set().contains(Atspi.StateType.CHECKED)

        def manual_path():
            wait_for(lambda: text('Local folder') == str(grant), 8, 'The edit field did not expose the original grant')
            assert control(MANUAL, ('check box',)).get_state_set().contains(Atspi.StateType.CHECKED)
            observed['rawBeforeTyping'] = text('Local folder')
            assert sha(config) == observed['initialYamlSha256'] and installed_worker('describe')['sources'][0] == baseline
            observed['unchangedOnToggle'] = True

        if keyboard:
            undo_path_edit(observed, grant, manual_path, keyboard)
        else:
            click(MANUAL)
            manual_path()
        type_value('Local folder', str(media))
        assert sha(config) == observed['initialYamlSha256'], 'Typing saved the draft before Save and apply'
    click('Save and apply')
    control('Connection verified and configuration applied', ('label',))


def trial(report, ip, grant, media):
    legacy = report['mode'] == 'repair-portal-control'
    assert legacy == (report['first']['revision'] == CONTROL)
    pins = json.loads((OUT/'inputs.json').read_text())
    assert pins['patchedDocuments'] is None
    data = Path.home()/'.var/app'/APP/'data'
    profile = data/'immich-folder-watch-prototype'
    active = profile/'active'
    report.update(profile=str(profile), sessions=[], documentsBinary=sha(Path('/usr/libexec/xdg-document-portal')))
    second = data/'Independent upload'
    second.mkdir(parents=True)
    neighbor = Path.home()/'Neighbor outside the selected folder'
    neighbor.mkdir()
    camera = media/'camera.png'
    independent = second/'independent.png'
    blocked = [media/'ignored.png', media/'ignored.txt', media/'excluded'/'hidden.png', neighbor/'private.png']
    (media/'excluded').mkdir()
    for path in (camera, independent, *blocked):
        path.write_bytes(png())
    with (grant/camera.name).open('rb') as original:
        try:
            fcntl.flock(original, fcntl.LOCK_SH | fcntl.LOCK_NB)
        except OSError as error:
            assert error.errno in (errno.ENOSYS, errno.EOPNOTSUPP)
            report['grantFlockErrno'] = error.errno
        else:
            raise AssertionError('The unmodified Documents portal accepted a shared lock')
    def access(path):
        return command(['flatpak', '--user', 'info', '--file-access='+str(path), REF])
    assert access(media) == access(neighbor) == 'hidden'
    api = Peer(ip)
    _, (key,) = create_api_keys(api, PERMISSIONS)
    auth = {'x-api-key':key}
    report['immichVersion'] = api.call('GET', '/server/version', headers=auth)
    album = api.call('POST', '/albums', {'albumName':'Camera to repair'}, auth)
    source = dict(path=str(grant), mode='uploadAll', albumName=album['albumName'], includeSubdirectories=True,
                  extensions=['.png'], excludeFileNames=['ignored.png'], excludeDirectories=['excluded'])
    other = dict(path=str(second), mode='uploadAll', extensions=['.png'])
    with observe_transfers(api) as (url, transfers, _):
        draft = installed_worker('describe')
        draft.update(serverUrl=url, apiKey=key, allowInsecureHttp=True, batchIntervalSeconds=1, sources=[source, other])
        installed_worker('save', draft)
        initial = installed_worker('describe')['sources']
        assert len(initial) == 2 and all(initial[0][k] == v for k,v in source.items())
        assert all(initial[1][k] == v for k,v in other.items())
        def rows():
            return state(active/'sync-state.db')[0]
        def errors():
            return [line for p in (active/'activity').glob('*.log') for line in p.read_text().splitlines()
                    if camera.name in line and '[Error]' in line and 'shared file locks' in line]
        def stock_ready():
            return [r[1] for r in rows()] == [independent.name] and errors()
        report['sessions'].append(desktop('stock-grant', report['first'], stock_ready, profile, transfers))
        prior = files_at(profile)
        report.update(originalSources=initial, stockProfile=prior, grantRefusal=errors()[-1])
        assert len(transfers) == 1 and transfers[0]['name'] == independent.name
        command(['flatpak', 'override', '--user', '--filesystem='+str(media), APP])
        def check_access():
            assert access(media) == 'read-write' and access(neighbor) == 'hidden'
            command(['flatpak','run','--user','--command=sh',REF,'-ec',
                     'test -r "$1" && ! test -e "$2"','sh',str(camera),str(neighbor)])
        check_access()
        expected = [dict(initial[0], path=str(grant if legacy else media)), initial[1]]
        names = {independent.name} if legacy else {independent.name, camera.name}
        def complete():
            return {r[1] for r in rows()} == names
        test_input = wayland_input(report.setdefault('waylandInput', {})) if pins['checkPortalUndo'] else nullcontext()
        with test_input as keyboard:
            report['sessions'].append(desktop('edit-existing', report['first'], complete, profile, transfers,
                after_map=lambda: edit_existing(report, media, grant, initial[0], active/'config.yaml', legacy, keyboard)))
        saved = installed_worker('describe')['sources']
        assert saved == expected
        after = files_at(profile)
        assert after['databaseInode'] == prior['databaseInode'] and set(prior['rowsAndClocks'][0]) <= set(after['rowsAndClocks'][0])
        before_count = len(transfers)
        report['sessions'].append(desktop('edited-folder-restart', report['first'], complete, profile, transfers))
        assert files_at(profile) == after and len(transfers) == before_count and installed_worker('describe')['sources'] == saved
        assert len(transfers) == len(names) and {t['name'] for t in transfers} == names
        for t in transfers:
            path = independent if t['name'] == independent.name else camera
            assert (t['method'],t['status'],t['result'],t['sha256']) == ('POST',201,'created',sha(path))
            assert api.call('GET','/assets/'+t['id']+'/original',headers=auth,raw=True) == path.read_bytes()
            assert [(r[2],r[3]) for r in rows() if r[1] == path.name] == [(t['id'],path.stat().st_size)]
        catalog = api.call('POST','/search/metadata',{'page':1,'size':100},auth)['assets']
        assert not catalog.get('nextPage') and {a['id'] for a in catalog['items']} == {t['id'] for t in transfers}
        members = api.call('POST','/search/metadata',{'albumIds':[album['id']], 'page':1, 'size':100},auth)['assets']
        assert not members.get('nextPage')
        album_ids = [a['id'] for a in members['items']]
        assert album_ids == [t['id'] for t in transfers if t['name'] == camera.name]
        assert all(p.exists() for p in blocked)
        check_access()
        report.update(savedSources=saved, transfers=transfers, finalProfile=after, albumId=album['id'],
                      albumAssets=album_ids, explicitlyGranted=str(media), hiddenNeighbor=str(neighbor))

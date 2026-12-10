"""Repair one saved Documents portal source through the ordinary installed GNOME editor."""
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
from gnome_trial import APP, OUT, REF, command, control, desktop, files_at, installed_worker, sha
from immich_server import Peer, PERMISSIONS, create_api_keys, png
from session import wait_for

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


def focus_path():
    Atspi.Component.grab_focus(field('Local folder'))
    try:
        wait_for(path_focused, 1.5, 'No AT-SPI focus on the path field')
    except TimeoutError:
        return False
    return True


def path_focused():
    return field('Local folder').get_state_set().contains(Atspi.StateType.FOCUSED)


def undo_path_edit(observed, grant):
    """Send real Mutter key events and prove that the marker was both typed and undone."""
    service = 'org.gnome.Mutter.RemoteDesktop'
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    def call(owner, path, interface, method, params=None):
        return bus.call_sync(owner, path, interface, method, params, None,
                             Gio.DBusCallFlags.NONE, 3000, None).unpack()
    session, = call(service, '/org/gnome/Mutter/RemoteDesktop', service, 'CreateSession')
    def send(method, params=None):
        return call(service, session, service+'.Session', method, params)
    def key(symbol, down):
        send('NotifyKeyboardKeysym', GLib.Variant('(ub)', (symbol, down)))
    def tap(symbol):
        key(symbol, True)
        key(symbol, False)
    def overview():
        return call('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties',
                    'Get', GLib.Variant('(ss)', ('org.gnome.Shell', 'OverviewActive')))[0]
    send('Start')
    try:
        tap(0xffe1)  # Introduce the virtual keyboard to the private seat.
        if overview():
            tap(0xff1b)
            wait_for(lambda: not overview(), 5, 'The overview still covers the editor')
        if not focus_path():
            # A private seat may accept the access-action without moving its
            # keyboard focus. Tab through real controls and observe the recipient.
            for _ in range(32):
                tap(0xff09)
                time.sleep(.12)
                if path_focused():
                    break
            else:
                raise AssertionError('The private keyboard did not focus the editable path')
        time.sleep(1.2)
        tap(0xff57)  # End
        tap(ord('x'))
        wait_for(lambda: text('Local folder') == str(grant)+'x', 5, 'The native edit did not reach the raw path')
        time.sleep(1.2)
        values = []
        for _ in range(4):
            assert field('Local folder').get_state_set().contains(Atspi.StateType.FOCUSED)
            key(0xffe3, True)
            try:
                tap(ord('z'))
            finally:
                key(0xffe3, False)
            if not values:
                wait_for(lambda: text('Local folder') != str(grant)+'x', 5, 'Ctrl+Z did not undo the native edit')
            time.sleep(.15)
            values.append(text('Local folder'))
        assert values == [str(grant)]*4, values
        observed['nativeUndoValues'] = values
    finally:
        send('Stop')


def edit_existing(report, media, grant, baseline, config, legacy, check_undo):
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
        observed['undoRequested'] = check_undo
        if check_undo:
            observed['displayHadKeyboardFocus'] = focus_path()
            time.sleep(1.2)
            observed['focusedDisplayAttempt'] = text('Local folder')
            observed['distinctHostDisplay'] = observed['focusedDisplayAttempt'] != str(grant)
        toggle = control(MANUAL, ('check box',))
        assert not toggle.get_state_set().contains(Atspi.StateType.CHECKED)
        click(MANUAL)
        wait_for(lambda: text('Local folder') == str(grant), 8, 'The edit field did not expose the original grant')
        observed['rawBeforeTyping'] = text('Local folder')
        assert sha(config) == observed['initialYamlSha256'] and installed_worker('describe')['sources'][0] == baseline
        observed['unchangedOnToggle'] = True
        if check_undo:
            try:
                undo_path_edit(observed, grant)
            finally:
                trace = (OUT/'edit-existing-desktop.log').read_text(errors='replace')
                observed['waylandKeyboardEvents'] = {
                    event: len(re.findall(r'wl_keyboard[#@]\d+\.' + event + r'\(', trace))
                    for event in ('enter', 'leave', 'key')
                }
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
        report['sessions'].append(desktop('edit-existing', report['first'], complete, profile, transfers,
            after_map=lambda: edit_existing(report, media, grant, initial[0], active/'config.yaml', legacy, pins['checkPortalUndo'])))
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

"""Activate the installed Flatpak from a private Shell before and after repair."""
from contextlib import ExitStack
import ctypes
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import time

from gnome_trial import (APP, HERE, OUT, PROGRAM, REF, app_process, bus_names, command, control,
                         deployment, files_at, installed_worker, sha, verify_parent, write)

UUID = 'ifw-grid@tests.invalid'
DESKTOP = APP + '.desktop'
ENTRY = 'share/applications/' + DESKTOP
USER = Path('/tmp/home/.local/share/flatpak')
EXPORTED = USER / 'exports' / ENTRY


def verify_receipt(receipt, digest, size):
    """Require the independent receipt digest even if a replacement bundle and build.json agree."""
    if hashlib.sha256(receipt).hexdigest() != digest:
        raise ValueError('The original build receipt changed')
    build = json.loads(receipt)
    if (build['bundleBytes'] != size or build['ref'] != REF or
            not re.fullmatch('[a-f0-9]{40}', build['revision']) or
            not re.fullmatch('[a-f0-9]{64}', build['commit']) or
            not re.fullmatch('[a-f0-9]{64}', build['files'][ENTRY])):
        raise ValueError('Expected the x64 desktop entry and full candidate identity')
    return dict(receiptSha256=digest, entrySha256=build['files'][ENTRY])


def watch_errno(path):
    """Test one directory watch, releasing it before Shell starts. This never selects a mode."""
    libc = ctypes.CDLL(None, use_errno=True)
    fd = libc.inotify_init1(os.O_CLOEXEC)
    if fd < 0:
        return ctypes.get_errno()
    try:
        if libc.inotify_add_watch(fd, os.fsencode(path), 0x100) < 0:  # IN_CREATE
            return ctypes.get_errno()
        return 0
    finally:
        os.close(fd)


def prepare(report, pins):
    """Install a fixed QA extension only inside the synthetic user's private tmpfs."""
    assert os.getuid() == 0 and Path.home() == Path('/tmp/home')
    assert any(line.split()[4] == str(OUT) for line in Path('/proc/self/mountinfo').read_text().splitlines())
    assert os.environ['FLATPAK_USER_DIR'] == str(USER)
    assert os.environ['XDG_DATA_DIRS'].split(':')[0] == str(USER/'exports/share')
    assert all(sha(HERE/name) == pins['helpers'][name] for name in ('menu_repair.py', 'menu_grid.js'))
    assert sha(Path('/app-0.flatpak')) == pins['bundles'][0]['sha256']
    major = re.fullmatch(r'GNOME Shell (\d+)(?:\..*)?', report['gnome']).group(1)
    if major != '51':
        raise ValueError('Review the GNOME Shell 51 app grid API before trying another version')
    extension = Path.home()/'.local/share/gnome-shell/extensions'/UUID
    extension.mkdir(parents=True)
    shutil.copyfile(HERE/'menu_grid.js', extension/'extension.js')
    write(extension/'metadata.json', {'uuid':UUID, 'name':'Private app grid observer',
                                      'description':'Check one installed Flatpak', 'shell-version':[major]})
    EXPORTED.parent.mkdir(parents=True)
    report['exportWatchErrno'] = watch_errno(EXPORTED.parent)
    command(['gsettings', 'set', 'org.gnome.shell', 'disable-user-extensions', 'false'])
    command(['gsettings', 'set', 'org.gnome.shell', 'enabled-extensions', repr([UUID])])
    report.update(visualClick=False, displayManagerLogin=False, action='GNOME Shell AppIcon.activate(1)')


def grid_matches(state, present):
    """Check the application registry, lookup and mapped app grid together."""
    if not state['gridMapped'] or not state['stopped'] or state['windows']:
        return False
    if present:
        return (state['entries'] == [str(EXPORTED)] and state['desktop'] == str(EXPORTED)
                and state['icon'] and state['mapped'])
    return not state['entries'] and state['desktop'] is None and not state['icon'] and not state['mapped']


class Grid:
    def __init__(self, bus, pid):
        from gi.repository import Gio, GLib
        from session import wait_for
        self.bus = bus
        self.pid = pid
        actual, = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                                'GetConnectionUnixProcessID', GLib.Variant('(s)', ('org.gnome.Shell',)),
                                None, Gio.DBusCallFlags.NONE, 3000, None).unpack()
        assert actual == pid

        def ready():
            try:
                self.call('Hide')
                return True
            except GLib.Error as error:
                if not any(error.matches(Gio.dbus_error_quark(), code)
                           for code in (Gio.DBusError.UNKNOWN_METHOD, Gio.DBusError.UNKNOWN_OBJECT)):
                    raise
                time.sleep(.1)
        wait_for(ready, 10, 'The private GNOME Shell grid extension did not load')
        self.wait(lambda s: not s['overview'], 'The private desktop did not leave the startup overview')

    def call(self, method):
        from gi.repository import Gio
        return self.bus.call_sync('org.gnome.Shell', '/org/example/IfwGrid', 'org.example.IfwGrid',
                                  method, None, None, Gio.DBusCallFlags.NONE, 3000, None).unpack()

    def wait(self, condition, message):
        from session import wait_for

        def observe():
            snapshot = json.loads(self.call('Inspect')[0])
            if condition(snapshot):
                return snapshot
            self.last = snapshot
            time.sleep(.1)
        try:
            return wait_for(observe, 20, message)
        except TimeoutError:
            write(OUT/'last-grid.json', self.last)
            raise

    def absent(self):
        self.call('Show')
        state = self.wait(lambda s: grid_matches(s, False), 'The uninstalled app is in the GNOME registry or grid')
        assert not os.path.lexists(EXPORTED)
        return state

    def launch(self):
        self.call('Show')
        state = self.wait(lambda s: grid_matches(s, True), 'No mapped application icon for the installed desktop file')
        self.call('Activate')
        self.wait(lambda s: not s['overview'] and s['windows'] == ['Immich Folder Watch'],
                  'The grid launch did not open the native editor')
        return state


def verify_export(build, pin):
    location = Path(build['location'])
    assert sha(location/'files'/ENTRY) == pin['entrySha256']
    assert EXPORTED.samefile(location/'export'/ENTRY)
    return dict(path=str(EXPORTED), sha256=sha(EXPORTED), originalSha256=pin['entrySha256'])


def running(build, profile):
    """Require one installed editor with its own watcher on the retained database."""
    main, worker = app_process(PROGRAM), app_process(PROGRAM+'-worker')
    if not main or not worker or b'watch' not in (worker/'cmdline').read_bytes().split(b'\0'):
        return None
    names = bus_names()
    if not names:
        return None
    name, = names
    verify_parent(main, worker)
    database = profile/'active/sync-state.db'
    for proc, exe in ((main, PROGRAM), (worker, PROGRAM+'-worker')):
        assert sha(proc/'exe') == build['images'][exe]
        metadata = (proc/'root/.flatpak-info').read_text().splitlines()
        assert 'app-commit='+build['commit'] in metadata and 'name='+APP in metadata
        assert (proc/'root'/database.relative_to('/')).samefile(database)
    return dict(busName=name, editor=main.name, worker=worker.name, images=build['images'], commit=build['commit'])


def exercise(label, grid, build, pin, profile, ready):
    from session import checked_start, check_alive, wait_for
    assert not bus_names() and not app_process(PROGRAM) and not app_process(PROGRAM+'-worker')
    exported = verify_export(build, pin)
    initial = grid.launch()
    owner = wait_for(lambda: running(build, profile), 20, 'The menu launch did not start a watcher')
    wait_for(ready, 60, 'The initial photo was not recorded')
    if label == 'repaired':
        owner['summary'] = control(r'0 uploaded\s+·\s+0 downloaded\s+·\s+1 unchanged\s+·\s+0 pending\s+·\s+0 failed',
                                   ('label',), pattern=True).get_name()

    def action(name):
        command(['gdbus', 'call', '--session', '--dest', owner['busName'],
                 '--object-path', '/io/github/voltkraft/ImmichFolderWatch/Prototype',
                 '--method', 'org.freedesktop.Application.ActivateAction', name, '[]', '{}'])

    with ExitStack() as stack:
        log = OUT/(label+'-activation.log')
        monitor = checked_start(stack, ['stdbuf', '-oL', 'dbus-monitor', '--session',
                                "type='method_call',interface='org.freedesktop.Application',member='Activate'"], log)
        wait_for(lambda: check_alive(monitor, log) or 'NameAcquired' in log.read_text(), 5, 'No bus monitor')
        action('close')
        grid.wait(lambda s: not s['windows'] and s['stopped'], 'The original editor window stayed open')
        assert bus_names() == [owner['busName']]
        second = grid.launch()
        wait_for(lambda: 'member=Activate' in log.read_text() and 'ifw-profile' in log.read_text(),
                 8, 'The second menu activation missed the original profile')
        resumed = wait_for(lambda: running(build, profile), 10, 'No watcher after the second activation')
        assert resumed == {k:v for k,v in owner.items() if k != 'summary'}
        action('quit')
        wait_for(lambda: not bus_names() and not app_process(PROGRAM) and not app_process(PROGRAM+'-worker'),
                 20, 'The installed editor or watcher stayed active after Quit')
    return dict(initial=initial, second=second, exported=exported, owner=owner, resumed=resumed)


def snapshot(profile, photo):
    """Compare file identities as well as contents and logical SQLite records."""
    identity = {}
    for path in (profile, profile/'active', profile/'active/config.yaml', profile/'active/sync-state.db', photo):
        stat = path.stat()
        identity[path.name] = [stat.st_dev, stat.st_ino]
    return dict(identity=identity, photoSha256=sha(photo), state=files_at(profile))


def verify_transfer(snapshot, photo, transfers):
    transfer, = transfers
    rows, clocks = snapshot['state']['rowsAndClocks']
    row, = rows
    assert len(clocks) == 1 and clocks[0][1]
    assert transfer['method'] == 'POST' and transfer['result'] == 'created' and transfer['status'] == 201
    assert transfer['name'] == photo.name == row[1] and row[2] == transfer['id'] and row[3] == photo.stat().st_size
    assert snapshot['photoSha256'] == transfer['sha256']
    return transfer['id']


def trial(report, ip, grid, pin):
    from first_profile_start import state
    from gnome_named_mirror import observe_transfers
    from immich_server import Peer, PERMISSIONS, create_api_keys, png
    api = Peer(ip)
    _, (key,) = create_api_keys(api, PERMISSIONS)
    auth = {'x-api-key':key}
    data = Path.home()/'.var/app'/APP/'data'
    profile = data/'immich-folder-watch-prototype'
    draft = installed_worker('describe')
    media = data/'Synthetic camera'
    media.mkdir()
    photo = media/'menu.png'
    photo.write_bytes(png())
    report.update(profile=str(profile), photo=str(photo), shellPid=grid.pid, sessions=[])
    database = profile/'active/sync-state.db'
    with observe_transfers(api) as (url, transfers, _):
        draft.update(serverUrl=url, apiKey=key, allowInsecureHttp=True, batchIntervalSeconds=1,
                     sources=[dict(path=str(media), mode='uploadAll', extensions=['.png'])])
        installed_worker('save', draft)

        def ready():
            rows, clocks = state(database)
            return len(rows) == len(clocks) == 1
        report['sessions'].append(exercise('installed', grid, report['first'], pin, profile, ready))
        before = report['beforeRepair'] = snapshot(profile, photo)
        asset = verify_transfer(before, photo, transfers)
        assert api.call('GET', '/assets/'+asset+'/original', headers=auth, raw=True) == photo.read_bytes()
        report['databaseBeforeRepair'] = sha(database)
        report['repair'] = command(['flatpak', 'repair', '--user'], stdin=subprocess.DEVNULL)
        build = report['afterRepair'] = deployment(0, None)
        assert build == report['first'] and snapshot(profile, photo) == before
        assert sha(database) == report['databaseBeforeRepair']
        report['sessions'].append(exercise('repaired', grid, build, pin, profile, ready))
        first, again = [session['owner'] for session in report['sessions']]
        assert first['editor'] != again['editor'] and first['worker'] != again['worker']
        assert snapshot(profile, photo) == before
        assert verify_transfer(before, photo, transfers) == asset
        assert api.call('GET', '/assets/'+asset+'/original', headers=auth, raw=True) == photo.read_bytes()
        report['transfers'] = transfers
        report['databaseBeforeUninstall'] = sha(database)


def removed(report, grid):
    cold = report['menuObservation'] == 'fresh-shell'
    assert (grid.pid != report['shellPid']) == cold
    assert ('beforeInstall' in report) == (not cold)
    report['afterUninstallShellPid'] = grid.pid
    report['afterUninstall'] = grid.absent()
    retained = snapshot(Path(report['profile']), Path(report['photo']))
    assert retained == report['beforeRepair']
    assert sha(Path(report['profile'])/'active/sync-state.db') == report['databaseBeforeUninstall']
    report.update(retainedOnUninstall=True, finalProfile=retained, liveMenuRefreshVerified=not cold)

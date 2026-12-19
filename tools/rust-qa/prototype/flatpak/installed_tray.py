"""Replace a session tray host during the installed editor's first upload."""
from contextlib import ExitStack, contextmanager
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import threading

from gi.repository import Gio, GLib

from gnome_trial import APP, HERE, OUT, QA, control, sha
import login_profiles as login
from session import checked_start, wait_for
from worker_flow import KEY, PHOTO, Peer

sys.path.insert(0, str(HERE/'login-guest'))
from activation import surface

WATCHER = 'org.kde.StatusNotifierWatcher'
DBUS = 'org.freedesktop.DBus'
MENU = 'com.canonical.dbusmenu'


def call(bus, name, path, interface, method, signature, *args):
    return bus.call_sync(name, path, interface, method, GLib.Variant(signature, args),
                         None, Gio.DBusCallFlags.NONE, 3000, None).unpack()


def query(bus, method, name):
    value, = call(bus, DBUS, '/org/freedesktop/DBus', DBUS, method, '(s)', name)
    return value


@contextmanager
def host(bus, label):
    assert not query(bus, 'NameHasOwner', WATCHER)
    log = OUT/(label+'.log')
    with log.open('xb') as output:
        child = subprocess.Popen([sys.executable, '-B', str(QA/'gui/watcher.py')], stdout=output)
        try:
            wait_for(lambda: 'WATCHER_READY' in log.read_text(), 5, 'Tray test peer unavailable')
            owner = query(bus, 'GetNameOwner', WATCHER)
            assert query(bus, 'GetConnectionUnixProcessID', owner) == child.pid
            yield log, owner
        finally:
            child.terminate()
            child.wait(timeout=5)
            wait_for(lambda: not query(bus, 'NameHasOwner', WATCHER), 5, 'Tray host remained')


def registration(bus, peer, process, index=1):
    log, owner = peer
    wait_for(lambda: log.read_text().count('REGISTERED ') >= index, 10, 'No installed tray registration')
    ready, *lines = log.read_text().splitlines()
    assert len(lines) == index
    line = lines[-1]
    tag, name, sender = line.split()
    assert ready == 'WATCHER_READY' and tag == 'REGISTERED'
    assert owner == query(bus, 'GetNameOwner', WATCHER)
    assert name == process['name'] and sender == query(bus, 'GetNameOwner', name)
    menu, = call(bus, sender, '/StatusNotifierItem', 'org.freedesktop.DBus.Properties',
                 'Get', '(ss)', 'org.kde.StatusNotifierItem', 'Menu')
    _, layout = call(bus, sender, menu, MENU, 'GetLayout', '(iias)', 0, 1, ['label', 'visible', 'enabled'])
    items = {item[1]['label']: item[0] for item in layout[2] if item[1]['enabled'] and item[1]['visible']}
    assert len(layout[2]) == 3 and set(items) == {'Open GUI', 'Restart', 'Quit'}
    assert len(set(items.values())) == 3
    return dict(host=owner, sender=sender, menu=menu, items=items)


def click(bus, registration, label):
    call(bus, registration['sender'], registration['menu'], MENU, 'Event', '(isvu)',
         registration['items'][label], 'clicked', GLib.Variant('s', ''), 0)


class Held(Peer):
    def accept_original(self, original):
        self.server.uploads.append(original)
        self.server.started.set()
        if not self.server.release.wait(35):
            self.server.expired.set()
            return self.respond(503, {})
        return self.respond(201, {'id': 'synthetic-photo-id'})


def trial(report, shell, bus):
    assert os.getuid() == 1000
    report['uid'] = os.getuid()
    data = Path.home()/'.var/app'/APP/'data'
    profile, media = data/'Tray profile', data/'Tray photos'
    media.mkdir(parents=True)
    photo = media/'during restart.jpg'
    build, = json.loads((OUT/'inputs.json').read_bytes())['bundles']
    with ThreadingHTTPServer(('127.0.0.1', 0), Held) as peer, ExitStack() as stack:
        peer.uploads = []
        peer.started, peer.release, peer.expired = (threading.Event() for _ in range(3))
        threading.Thread(target=peer.serve_forever, daemon=True).start()
        stack.callback(peer.shutdown)
        draft = login.worker(profile, 'describe')
        draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY, allowInsecureHttp=True,
                     batchIntervalSeconds=1, sources=[dict(path=str(media), mode='uploadAll', extensions=['.jpg'])])
        login.worker(profile, 'save', draft)
        with ExitStack() as initial:
            first_host = initial.enter_context(ExitStack())
            first = first_host.enter_context(host(bus, 'first-host'))
            app, process = initial.enter_context(login.editor('editor', profile, build))
            # Release before normal Quit even if a check fails while the POST is held.
            initial.callback(peer.release.set)
            before = registration(bus, first, process)
            assert surface(login) == app
            photo.write_bytes(PHOTO)
            assert peer.started.wait(20) and peer.uploads == [PHOTO]
            login.send(process['name'], 'close')
            wait_for(lambda: surface(login) is False, 8, 'The first tray Close did not hide the frame')
            # Leave the editor running and retire just the first host.
            first_host.close()
            second = stack.enter_context(host(bus, 'second-host'))
            after = registration(bus, second, process)
            assert before['host'] != after['host'] and before['sender'] == after['sender']
            # A watcher change after a deliberate Close must not reopen the editor.
            assert surface(login) is False
            click(bus, after, 'Open GUI')
            opened = wait_for(lambda: surface(login), 8, 'Open GUI did not return the frame')
            login.click('Overview', login.TABS, opened)
            click(bus, after, 'Restart')
            control('Waiting for the current scan to finish…', ('label',), application=opened)
            assert login.images(profile, build, set(), None) == process
            assert not peer.expired.is_set() and not login.rows(profile)
            peer.release.set()
            rows = wait_for(lambda: login.rows(profile), 12, 'Upload was not committed')
            row, = rows
            assert row[1:] == (photo.name, 'synthetic-photo-id', len(PHOTO))
            wait_for(lambda: not Path(f"/proc/{process['worker']}").exists(), 12, 'Worker did not drain')
            replacement = login.images(profile, build, set(), None)
            assert replacement['worker'] != process['worker']
            assert dict(replacement, worker=process['worker']) == process
            assert registration(bus, second, replacement) == after
        login.wait_quit(replacement)
        with ExitStack() as final_launch:
            cmd = ['flatpak', 'run', '--user', login.REF, '--profile', str(profile)]
            editor = checked_start(final_launch, cmd, OUT/'reopen.log')
            restart = login.images(profile, build, set(), None)
            app = wait_for(lambda: surface(login), 10, 'No frame after relaunch')
            assert restart['databaseInode'] == process['databaseInode']
            assert all(restart[k] != process[k] for k in ('editor', 'worker'))
            final = registration(bus, second, restart, index=2)
            login.click('Overview', login.TABS, app)
            summary = control(r'0 uploaded\s+·\s+0 downloaded\s+·\s+1 unchanged\s+·\s+0 pending\s+·\s+0 failed',
                              ('label',), pattern=True, application=app).get_name()
            assert login.rows(profile) == rows
            click(bus, final, 'Quit')
            assert editor.wait(timeout=12) == 0
            login.wait_quit(restart)
        assert shell.poll() is None and not peer.expired.is_set()
        assert peer.uploads == [PHOTO] and photo.read_bytes() == PHOTO and login.rows(profile) == rows
        report['tray'] = dict(first=before, second=after, restarted=final, editor=process, replacement=replacement,
                              reopened=restart, menuActions=['Open GUI', 'Restart', 'Quit'],
                              rows=rows, summary=summary, posts=len(peer.uploads), sha256=sha(photo))

"""Compose an album name with IBus Anthy on a private native GNOME Wayland desktop."""
import argparse
from contextlib import closing, ExitStack
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time


HERE = Path(__file__).resolve().parent
WORK = Path('/qa')
TITLE = 'Immich Folder Watch'
EDITOR = 'immich-folder-watch'
WORKER = EDITOR + '-worker'
ALBUM = 'あ'
FIELD = 'Immich album'
NAMESPACES = ('mnt', 'pid', 'net', 'user', 'ipc')
PREEDIT = re.compile(r'zwp_text_input_v3#(\d+)\.preedit_string\("あ",[^)]*\)')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def package(directory):
    revision = (directory/'REVISION.txt').read_text('ascii').strip()
    compiler = json.loads((directory/'compiler.json').read_bytes())
    files = {f: digest(directory/f) for f in (EDITOR, WORKER)}
    if (not re.fullmatch('[a-f0-9]{40}', revision) or compiler['revision'] != revision
            or compiler['target'] != 'x86_64-unknown-linux-gnu' or compiler['profile'] != 'release'
            or any(compiler['executables'][name]['sha256'] != sha for name, sha in files.items())):
        raise ValueError('Expected the paired Linux x64 package and matching release compiler receipt.')
    return dict(revision=revision, files=files)


def isolated(directory, output):
    from worker_flow import KEY
    qa = HERE.parent
    sys.path.insert(0, str(qa/'performance'))
    from linux import namespace

    inputs = package(directory)
    software = next(p for p in (Path('/usr/share/vulkan/icd.d/lvp_icd.x86_64.json'),
                                Path('/usr/share/vulkan/icd.d/lvp_icd.json')) if p.is_file())
    inputs['namespaces'] = {key: os.readlink('/proc/self/ns/'+key) for key in NAMESPACES}
    driver = [HERE/name for name in ('gnome_ime.py', 'gnome_desktop.py', 'worker_flow.py', 'sync_flow.py')]
    driver += [qa/'gui'/name for name in ('wayland.py', 'wayland_input.py', 'native.py', 'desktop_input.py')]
    inputs['drivers'] = {str(p.relative_to(qa)): digest(p) for p in [*driver, qa/'performance/linux.py',
                                                                    qa/'performance/session.py']}
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    write(output/'inputs.json', inputs)
    with tempfile.TemporaryDirectory(prefix='ifw-gnome-ime-') as name:
        work = Path(name)
        write(work/'inputs.json', inputs)
        command = namespace(work, directory, None)
        command = command[:command.index('--chdir')]
        app = command.index('/app')
        command[app-2:app+1] = ['--dir', '/app', '--dir', '/prototype', '--dir', '/gui']
        for filename in (EDITOR, WORKER):
            command += ['--ro-bind', str(directory/filename), '/app/'+filename]
        for path in driver:
            command += ['--ro-bind', str(path), '/'+str(path.relative_to(qa))]
        # The ordinary HTTP client initializes system trust even on guest loopback.
        roots = Path('/etc/ssl/certs/ca-certificates.crt')
        command += ['--ro-bind', str(roots.resolve(strict=True)), str(roots),
                    '--setenv', 'SSL_CERT_FILE', str(roots)]
        for name in ('anthy-unicode', 'anthy'):
            dictionary = Path('/usr/share')/name/'anthy.dic'
            if dictionary.is_file():
                config = work/(name+'.conf')
                config.write_text(f'prefix /usr\ndatadir /usr/share\nANTHYDIR {dictionary.parent}/\n'
                                  f'DIC_FILE {dictionary}\nZIPDICT_EUC {dictionary.parent}/zipcode.t\n')
                command += ['--ro-bind', str(config), '/etc/'+config.name]
        env = dict(XDG_RUNTIME_DIR='/tmp/runtime', XDG_CURRENT_DESKTOP='GNOME', XDG_SESSION_TYPE='wayland',
                   WAYLAND_DISPLAY='ifw-test', GSETTINGS_BACKEND='keyfile', GIO_USE_VFS='local',
                   ATSPI_DBUS_IMPLEMENTATION='dbus-daemon', LC_ALL='C.UTF-8', VK_DRIVER_FILES=str(software),
                   IBUS_ADDRESS='unix:path=/tmp/ibus-wayland', NO_PROXY='127.0.0.1')
        for key, value in env.items():
            command += ['--setenv', key, value]
        command += ['--unsetenv', 'DISPLAY', '--chdir', '/qa', '--', 'dbus-run-session', '--',
                    'python3', '-B', '/prototype/gnome_ime.py', '--session']
        try:
            with (work/'session.log').open('wb') as log:
                subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=160)
        finally:
            # Only driver receipts and isolated process diagnostics can leave this namespace.
            for path in [*work.glob('*.log'), work/'native-inputs.json', work/'result.json']:
                if path.is_file() and not path.is_symlink() and KEY.encode() not in path.read_bytes():
                    shutil.copyfile(path, output/path.name)
    result = json.loads((output/'result.json').read_bytes())
    if result['package'] != package(directory):
        raise ValueError('The desktop did not run the verified package.')
    result['scratchRemoved'] = not work.exists()
    write(output/'result.json', result)
    print(f"GNOME Anthy upload and restart passed on {result['package']['revision']}. See {output}")


def composition(trace, stages, compositor, surface, keyboards):
    offered = PREEDIT.search(stages)
    if not surface or not keyboards or not offered:
        raise ValueError('Missing the focused product surface or native Anthy preedit.')
    context = 'zwp_text_input_v3#' + offered[1]
    commit = context + '.commit_string("あ")'
    rectangles = re.findall(re.escape(context) + r'\.set_cursor_rectangle\((-?\d+), (-?\d+), (\d+), (\d+)\)', trace)
    if (f'{context}.enter(wl_surface#{surface})' not in trace or context + '.enable()' not in trace
            or not rectangles or commit not in stages[offered.end():]
            or offered[0] not in compositor or commit not in compositor.split(offered[0], 1)[1]):
        raise ValueError('The native input object and ordered client and compositor events differ.')
    return dict(preedit=offered[0], commit=commit, keyboards=keyboards, surface=surface, rectangle=rectangles[-1])


def history(profile):
    database = profile/'active/sync-state.db'
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as db:
        row, = db.execute('SELECT rowid,relative_path,asset_id,album_name,file_size,direction,status,'
                          'last_synchronized_at_utc FROM sync_entries')
        (clock,), = db.execute('SELECT last_successful_sync_utc FROM sync_account_status')
    return dict(rowId=row[0], file=row[1], asset=row[2], album=row[3], size=row[4], direction=row[5],
                status=row[6], time=row[7], accountTime=clock)


def verify_transfer(peer, original, mapping):
    if (peer.uploads != [original] or peer.albums != [dict(id='test-album-1', albumName=ALBUM)]
            or peer.assignments != ['synthetic-photo-id'] or not mapping['rowId']
            or mapping['file'] != 'composition.jpg' or mapping['asset'] != 'synthetic-photo-id'
            or mapping['album'] != ALBUM or mapping['size'] != len(original) or mapping['direction'] != 0
            or mapping['status'] != 0 or not mapping['time'] or mapping['time'] != mapping['accountTime']):
        raise ValueError('Expected one committed upload and one assignment to the composed album.')


def session():
    private = json.loads((WORK/'inputs.json').read_bytes())
    if (Path.home() != Path('/tmp/home') or os.environ['XDG_RUNTIME_DIR'] != '/tmp/runtime'
            or os.environ['IBUS_ADDRESS'] != 'unix:path=/tmp/ibus-wayland' or 'DISPLAY' in os.environ
            or any(os.readlink('/proc/self/ns/'+k) == private['namespaces'][k] for k in NAMESPACES)):
        raise RuntimeError('The private GNOME, network and process namespaces are required.')
    for name in ('HOME', 'XDG_RUNTIME_DIR'):
        Path(os.environ[name]).mkdir(mode=0o700)
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
    subprocess.run(['dbus-update-activation-environment', 'DBUS_SYSTEM_BUS_ADDRESS'], check=True)
    sys.path[:0] = ['/gui', '/driver']
    from desktop_input import Atspi, Gio, GLib, nodes, tap
    from session import checked_start, wait_for
    from wayland import WaylandObserver, protocol
    from wayland_input import app_surface, keyboard_focus, native_inputs, prepare_shell
    from gnome_desktop import DesktopPeer, desktop_worker_pids
    from worker_flow import KEY, PHOTO
    import gi
    gi.require_version('IBus', '1.0')
    from gi.repository import IBus

    exe, worker = Path('/app')/EDITOR, Path('/app')/WORKER
    if {p.name: digest(p) for p in (exe, worker)} != private['files']:
        raise RuntimeError('Unexpected product binaries in the test namespace.')
    profile, media = Path('/tmp/profile'), Path('/tmp/media')
    media.mkdir()
    with ExitStack() as stack:
        prepare_shell(stack, True, False, 'anthy')
        observer = WaylandObserver(stack, shell=True, window_title=TITLE)
        wait_for(lambda: 'GNOME Shell started at ' in observer.log.read_text(errors='replace'), 20, 'GNOME startup')
        subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.a11y.Bus', '--object-path', '/org/a11y/bus',
                        '--method', 'org.freedesktop.DBus.Properties.Set', 'org.a11y.Status', 'IsEnabled', '<true>'], check=True)
        Atspi.set_timeout(1500, 2500)
        prop = ('org.gnome.Shell', 'OverviewActive')
        def shell(method, args):
            return observer.bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties',
                                          method, args, None, observer.flags, 3000, None).unpack()
        shell('Set', GLib.Variant('(ssv)', (*prop, GLib.Variant('b', False))))
        wait_for(lambda: not shell('Get', GLib.Variant('(ss)', prop))[0], 5, 'GNOME overview remained open')
        peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), DesktopPeer))
        peer.uploads, peer.albums, peer.assignments = [], [], []
        peer.http_log, peer.vanish_after_checks = WORK/'peer.log', 0
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        stack.callback(thread.join)
        stack.callback(peer.shutdown)

        def invoke(verb, draft=None):
            call = subprocess.run([worker, '--profile', profile, verb], input=json.dumps(draft) if draft else '',
                                  capture_output=True, encoding='utf-8', check=True, timeout=15)
            return json.loads(call.stdout)

        draft = invoke('describe')
        draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY, allowInsecureHttp=True,
                     localization=dict(draft['localization'], language='en'), batchIntervalSeconds=1,
                     sources=[dict(path=str(media), mode='uploadAll', albumName='', extensions=['.jpg'])])
        saved = invoke('save', draft)

        def launch(stage):
            log = WORK/(stage+'.log')
            app = checked_start(stack, [exe, '--profile', profile], log, env=dict(os.environ, WAYLAND_DEBUG='client'))
            if not Path(f'/proc/{app.pid}/exe').samefile(exe):
                raise RuntimeError('The editor executable changed.')
            wait_for(observer.poll, 15, 'No product surface on private Mutter')
            observer.focus_for_input()
            return app, log

        def find(label, entry=False, partial=False):
            if app.poll() is not None:
                raise RuntimeError('The product exited before the observation.')
            try:
                for item in nodes(app.pid):
                    if entry and item.get_role_name() not in ('entry', 'text'):
                        continue
                    name = item.get_name()
                    if (label in name) if partial else (label == name):
                        return item
            except GLib.Error:
                return None

        def control(name, entry=False):
            return wait_for(lambda: find(name, entry), 15, f'Missing {name}')

        def click(label):
            node = control(label)
            if not Atspi.Action.do_action(node, 0):
                raise RuntimeError('Editor rejected '+label)
            time.sleep(.25)

        def album():
            item = find(FIELD, entry=True)
            return Atspi.Text.get_text(item, 0, -1) if item else None

        def watcher():
            pids = sorted(set(desktop_worker_pids(app.pid, (b'watch',))))
            return pids[0] if len(pids) == 1 else None

        def quit_editor():
            click('Quit')
            if app.wait(timeout=15) != 0:
                raise RuntimeError('The editor failed to quit normally.')
            wait_for(lambda: not observer.poll(), 6, 'The product surface remained mapped.')

        app, log = launch('first')
        try:
            first = wait_for(watcher, 30, 'Initial watcher failed to start')
        except TimeoutError:
            from gnome_desktop import child_processes
            labels = [(n.get_role_name(), n.get_name()) for n in nodes(app.pid)]
            children = [(p.name, (p/'comm').read_text().strip()) for p in child_processes(app.pid,Path('/proc'))]
            print(json.dumps(dict(labels=labels, children=children), ensure_ascii=False).replace(KEY, '[redacted]'))
            raise
        click('Folders')
        field = control(FIELD, entry=True)
        if album() != '':
            raise RuntimeError('The original album field must be empty.')
        try:
            Atspi.Component.grab_focus(field)
        except GLib.Error:
            pass  # The keyboard fallback below still has to demonstrate focus.
        def focused():
            item = find(FIELD, entry=True)
            return item and item.get_state_set().contains(Atspi.StateType.FOCUSED)
        time.sleep(.25)
        for _ in range(25):
            if focused():
                break
            tap(observer, 0xff09)
            time.sleep(.15)
        wait_for(focused, 4, 'No keyboard focus on the album name')
        ibus = IBus.Bus.new()
        def engine():
            active = ibus.get_global_engine() if ibus.is_connected() else None
            return active and active.get_name()
        wait_for(lambda: engine() == 'anthy', 12, 'Private IBus Anthy was not selected')
        context = ibus.current_input_context()
        if not context or not context.startswith('/org/freedesktop/IBus/InputContext_'):
            raise RuntimeError('No focused IBus input context.')
        write(WORK/'native-inputs.json', native_inputs(observer, app, 'anthy'))
        offset = log.stat().st_size
        server_at = observer.log.stat().st_size
        def stages():
            return protocol(log.read_bytes()[offset:].decode(errors='replace'))
        tap(observer, ord('a'))
        wait_for(lambda: PREEDIT.search(stages()), 8, 'The native Japanese preedit did not reach the editor.')
        tap(observer, 0xff0d)
        wait_for(lambda: album() == ALBUM, 8, 'The committed album name did not appear via AT-SPI.')
        wait_for(lambda: '.commit_string("あ")' in stages(), 6, 'The client did not receive an IME commit.')
        trace = protocol(log.read_text(errors='replace'))
        surface = app_surface(trace, TITLE)
        server = protocol(observer.log.read_bytes()[server_at:].decode(errors='replace'))
        evidence = composition(trace, stages(), server, surface, keyboard_focus(trace, surface))
        evidence.update(engine=engine(), inputContext=context, field=FIELD, text=album(),
                        sources=Gio.Settings.new('org.gnome.desktop.input-sources').get_value('sources').unpack())
        click('Connection')
        click('Save and apply')
        control('Connection verified and configuration applied')
        active = wait_for(lambda: watcher() if watcher() != first else None, 18, 'The new watcher did not start.')
        state = invoke('describe')
        if state['sources'][0]['albumName'] != ALBUM or state['revision'] == saved['revision']:
            raise RuntimeError('Apply did not persist the composed album name.')
        photo = media/'composition.jpg'
        photo.write_bytes(PHOTO)
        click('Overview')
        wait_for(lambda: find('1 uploaded', partial=True), 40, 'The first upload did not finish.')
        first_editor = app.pid
        quit_editor()
        original = history(profile)
        verify_transfer(peer, PHOTO, original)
        app, _ = launch('reopened')
        next_worker = wait_for(watcher, 15, 'The saved watcher did not restart.')
        wait_for(lambda: find('1 unchanged', partial=True), 30, 'The reopened desktop did not recognize the original.')
        click('Folders')
        opened = album() if control(FIELD, entry=True) else None
        quit_editor()
        second = history(profile)
        verify_transfer(peer, PHOTO, second)
        if (opened != ALBUM or original != second or invoke('describe')['revision'] != state['revision']
                or photo.read_bytes() != PHOTO or next_worker == active or first_editor == app.pid):
            raise RuntimeError('The restarted transfer history or album field changed.')
        result = dict(package=dict(revision=private['revision'], files=private['files']), composition=evidence,
                      editors=[first_editor, app.pid], watchers=[first, active, next_worker], savedRevision=state['revision'],
                      reopenedAlbum=opened, mapping=original, reopenedMapping=second, originalSha256=digest(photo),
                      uploads=len(peer.uploads), assignments=peer.assignments, albums=peer.albums, repeatedUploads=0)
    write(WORK/'result.json', result)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path, nargs='?')
    parser.add_argument('output', type=Path, nargs='?')
    parser.add_argument('--session', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    os.umask(0o077)
    if args.session:
        session()
    elif args.package and args.output:
        isolated(args.package.resolve(strict=True), args.output.resolve())
    else:
        parser.error('Supply the extracted Linux x64 package directory and a fresh output directory.')


if __name__ == '__main__':
    main()

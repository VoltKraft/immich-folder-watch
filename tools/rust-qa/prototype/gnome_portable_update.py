"""Reopen an existing GNOME profile from the XDG login entry after moving a portable update."""
import argparse
from contextlib import ExitStack, nullcontext
import hashlib
import json
import os
from pathlib import Path
import select
import shlex
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
from urllib.parse import urlsplit

from first_profile_start import state
from gnome_key_display import DONOR
from gnome_named_mirror import observe_transfers
from immich_server import PERMISSIONS, SERVER, Peer, create_api_keys, disposable_server, png

QA = Path(__file__).resolve().parents[1]
NAME = 'immich-folder-watch'
ARCHIVE_DIR = NAME + '-linux-x64'
START_AT_LOGIN = 'Start in background at login'
TABS = ('button', 'toggle button', 'radio button', 'check box')


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n')


def sha(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data, 'sha256').hexdigest()


def extract(archive, directory):
    with tarfile.open(archive, 'r:gz') as package:
        package.extractall(directory, filter='data')
    root = directory / ARCHIVE_DIR
    subprocess.run(['sha256sum', '--check', '--status', 'SHA256SUMS'], cwd=root, check=True)
    compiler = json.loads((root / 'compiler.json').read_bytes())
    revision = (root / 'REVISION.txt').read_text().strip()
    assert compiler['target'] == 'x86_64-unknown-linux-gnu' and compiler['revision'] == revision
    for name in (NAME, NAME + '-worker'):
        assert sha(root/name) == compiler['executables'][name]['sha256']
    return root / NAME, {'revision': revision, 'archiveSha256': sha(archive), 'executables': compiler['executables']}


def selected_flags(args):
    flags = ('old_running', 'separate', 'reference', 'remove_old', 'config_link')
    return ['--' + name.replace('_', '-') for name in flags if getattr(args, name)]


def import_namespace(args):
    # The donor test needs its own installation inventory and processes. Keep
    # one mount namespace across import and both GNOME sessions so the mounted
    # filesystem identities checked by the registered import remain stable.
    args.output.mkdir(parents=True, mode=0o700, exist_ok=False)
    cmd = ['bwrap', '--unshare-all', '--share-net', '--die-with-parent', '--clearenv',
           '--setenv', 'PATH', '/usr/bin:/bin', '--setenv', 'LANG', 'C.UTF-8',
           '--ro-bind', '/usr', '/usr', '--ro-bind', '/etc', '/etc', '--ro-bind', '/sys', '/sys',
           '--symlink', 'usr/bin', '/bin', '--symlink', 'usr/sbin', '/sbin',
           '--symlink', 'usr/lib', '/lib', '--symlink', 'usr/lib64', '/lib64',
           '--dev', '/dev', '--dev-bind-try', '/dev/dri', '/dev/dri', '--proc', '/proc',
           '--tmpfs', '/tmp', '--dir', '/run', '--dir', '/var', '--ro-bind', QA, '/qa',
           '--ro-bind', args.archives[0].resolve(strict=True), '/previous.tar.gz',
           '--ro-bind', args.archives[1].resolve(strict=True), '/update.tar.gz',
           '--ro-bind', args.imported_from.resolve(strict=True), '/donor',
           '--bind', args.output.resolve(), '/result', '--chdir', '/tmp', '--',
           sys.executable, '-B', '/qa/prototype/gnome_portable_update.py', '/previous.tar.gz',
           '/update.tar.gz', '--imported-from', '/donor', '--output', '/result']
    cmd.extend(selected_flags(args))
    with disposable_server(low_memory=True) as (_, api):
        subprocess.run([*cmd, '--fixture-ip', urlsplit(api.url).hostname], check=True, timeout=300)


def configure(worker, home_env, profile, media, url, key):
    def command(action, draft=None):
        output = subprocess.run([worker, '--profile', profile, action], input=json.dumps(draft) if draft else '',
                                env=home_env, text=True, capture_output=True, timeout=30)
        if output.returncode:
            raise RuntimeError(json.loads(output.stderr)['error'])
        return json.loads(output.stdout)
    draft = command('describe')
    draft.update(serverUrl=url, apiKey=key, allowInsecureHttp=True, batchIntervalSeconds=1,
                 sources=[dict(path=str(media), mode='uploadAll', extensions=['.png'])])
    command('save', draft)


def run(args):
    output = args.output.resolve()
    if args.fixture_ip:
        assert output == Path('/result') and args.imported_from == Path('/donor') and not any(output.iterdir())
    else:
        output.mkdir(parents=True, mode=0o700, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='ifw-gnome-update-') as tmp:
        work = Path(tmp)
        old, old_build = extract(args.archives[0], work/'Old portable version')
        new, new_build = extract(args.archives[1], work/'Updated portable version')
        assert args.reference == (old_build['revision'] == new_build['revision'])
        env = {k: v for k, v in os.environ.items() if not k.lower().endswith('_proxy') and k not in
               ('DISPLAY', 'WAYLAND_DISPLAY', 'DBUS_SESSION_BUS_ADDRESS', 'DBUS_SYSTEM_BUS_ADDRESS', 'LD_PRELOAD')}
        for variable in ('HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_STATE_HOME'):
            path = work / variable.lower().replace('_', ' ')
            if args.config_link and variable == 'XDG_CONFIG_HOME':
                actual_config = work/'Actual GNOME configuration'
                actual_config.mkdir(mode=0o700)
                path.symlink_to(actual_config, target_is_directory=True)
            else:
                path.mkdir(mode=0o700)
            env[variable] = str(path)
        # Keep release metadata checks on an unused loopback port and the test Immich on loopback.
        env.update(XDG_CURRENT_DESKTOP='GNOME', XDG_SESSION_TYPE='wayland', GSETTINGS_BACKEND='keyfile',
                   GIO_USE_VFS='local', ATSPI_DBUS_IMPLEMENTATION='dbus-daemon', LC_ALL='C.UTF-8',
                   HTTPS_PROXY='http://127.0.0.1:9', NO_PROXY='127.0.0.1')
        config = Path(env['XDG_CONFIG_HOME'])
        config_identity = (config.lstat().st_ino, config.stat().st_ino)
        worker = old.with_name(NAME + '-worker')
        default = Path(json.loads(subprocess.check_output([worker, 'select-profile'], env=env))['path'])
        assert default.is_relative_to(work)
        profile = work/'Separate profile' if args.separate else default
        if args.imported_from:
            home = Path(env['HOME'])
            donor = home/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
            donor.mkdir(mode=0o700, parents=True)
            (home/'.local/share').mkdir(mode=0o700, parents=True)
            for name in ('FLATPAK_USER_DIR', 'FLATPAK_SYSTEM_DIR', 'FLATPAK_CONFIG_DIR'):
                directory = work/name.lower()
                directory.mkdir(mode=0o700)
                env[name] = str(directory)
            for name, checksum in DONOR.items():
                if sha(args.imported_from/name) != checksum:
                    raise ValueError('Expected the signed cbf4e11 repeat-import test profile')
                shutil.copyfile(args.imported_from/name, donor/name)
            # A normal SQLite reader can create WAL companions beside a stopped
            # database. Inspect a copy so the named donor retains its exact family.
            copy = work/'donor-state-copy.db'
            shutil.copyfile(donor/'sync-state.db', copy)
            donor_rows, donor_clocks = state(copy)
            profile = work/'Imported Flatpak profile'
            request = subprocess.run([worker, '--profile', profile, 'import-legacy', donor],
                                     env=env, capture_output=True, timeout=30)
            if request.returncode:
                raise RuntimeError(json.loads(request.stderr)['error'])
            assert not json.loads(request.stdout)['alreadyImported']
            assert state(profile/'active/sync-state.db') == (donor_rows, donor_clocks)
        media = work/'My test photos'
        media.mkdir()
        original = media/'before update.png'
        original.write_bytes(png())
        after = media/'after login.png'
        server = nullcontext((None, Peer(args.fixture_ip))) if args.fixture_ip else disposable_server(low_memory=True)
        with server as (_, api), observe_transfers(api) as (url, transfers, _):
            _, (key,) = create_api_keys(api, PERMISSIONS)
            access = {'x-api-key': key}
            version = api.call('GET', '/server/version', headers=access)
            configure(worker, env, profile, media, url, key)
            reports = {}
            for stage in ('update', 'login'):
                runtime = work / (stage + '-runtime')
                runtime.mkdir(mode=0o700)
                env['XDG_RUNTIME_DIR'] = str(runtime)
                cmd = ['dbus-run-session', '--', sys.executable, '-B', Path(__file__).resolve(), '--session', stage,
                       '--old', old, '--new', new, '--work', work, '--profile', profile, '--output', output]
                cmd.extend(selected_flags(args))
                with (output / (stage + '-bus.log')).open('w') as log:
                    subprocess.run(cmd, check=True, timeout=120, env=env, stdout=log, stderr=subprocess.STDOUT)
                reports[stage] = json.loads((output / (stage + '.json')).read_bytes())
            expected = [original] if args.reference and args.remove_old else [original, after]
            assert [(r['name'], r['result']) for r in transfers] == [(p.name, 'created') for p in expected]
            rows, clocks = state(profile/'active/sync-state.db')
            assets = api.call('POST', '/search/metadata', {'page': 1, 'size': 100}, access)['assets']
            assert {a['id'] for a in assets['items']} == {r['id'] for r in transfers} and not assets.get('nextPage')
            for transfer in transfers:
                name, asset = transfer['name'], transfer['id']
                contents = (media/name).read_bytes()
                assert api.call('GET', '/assets/' + asset + '/original', headers=access, raw=True) == contents
                assert transfer['sha256'] == sha(media/name)
                assert [tuple(row[1:]) for row in rows if row[1] == name] == [(name, asset, len(contents))]
            if args.separate or args.imported_from:
                assert not default.exists()
            if args.imported_from:
                assert all(sha(donor/name) == checksum for name, checksum in DONOR.items())
                assert sorted(f.name for f in donor.iterdir()) == sorted(DONOR)
                assert set(donor_rows) <= set(rows) and set(donor_clocks) <= set(clocks)
        assert config.is_symlink() == args.config_link
        assert config_identity == (config.lstat().st_ino, config.stat().st_ino)
        report = dict(symlinkedConfigHome=args.config_link, configHomeInodes=config_identity,
                      gnome=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                      server=version, image=SERVER, previous=old_build, updated=new_build, stages=reports,
                      separateProfile=args.separate, oldFolderRemovedBeforeUpdate=args.remove_old, oldRunningDuringUpdate=args.old_running,
                      importedDonor=DONOR if args.imported_from else None, profile=str(profile),
                      originalRequests=transfers, mappings=rows, accountClock=clocks, unchangedReference=args.reference)
        write(output/'result.json', report)


class DesktopChild:
    """Observe and reap a child created by GDesktopAppInfo using its real PID."""
    def __init__(self, pid, entry):
        self.pid = pid
        self.args = [str(entry)]
        self.fd = os.pidfd_open(pid)
        self.exit_code = None

    def poll(self):
        if self.exit_code is None:
            exited, status = os.waitpid(self.pid, os.WNOHANG)
            if exited:
                self.exit_code = os.waitstatus_to_exitcode(status)
        return self.exit_code

    def wait(self, timeout):
        poller = select.poll()
        poller.register(self.fd, select.POLLIN)
        if not poller.poll(int(timeout * 1000)):
            raise TimeoutError('Desktop child did not exit')
        return self.poll()

    def close(self):
        try:
            if self.poll() is None:
                signal.pidfd_send_signal(self.fd, signal.SIGTERM)
                self.wait(5)
        finally:
            os.close(self.fd)


def session(args):
    sys.path[:0] = [str(QA/'prototype/shipping-handover'), str(QA/'gui'), str(QA/'performance'), str(QA/'gui/flatpak')]
    from import_desktop import Atspi, check_alive, checked_start, control_in, holds_file, nodes, start_shell, wait_for, watcher_pid
    from gi.repository import Gio, GioUnix, GLib

    old, new, work, profile, output = args.old, args.new, args.work, args.profile, args.output
    explicit = ['--profile', str(profile)] if args.separate else []
    entry = Path(os.environ['XDG_CONFIG_HOME'])/'autostart/immich-folder-watch-prototype.desktop'
    database = profile/'active/sync-state.db'

    def command():
        keyfile = GLib.KeyFile()
        keyfile.load_from_file(str(entry), GLib.KeyFileFlags.NONE)
        parsed, argv = GLib.shell_parse_argv(keyfile.get_string('Desktop Entry', 'Exec'))
        assert parsed
        return argv

    def button(app, log, label, roles='button'):
        assert Atspi.Action.do_action(control_in(app, log, label, roles), 0)

    def verify(app, log, exe):
        proc_exe = Path('/proc', str(app.pid), 'exe')
        # Gio can return the child's PID before it has executed the desktop.
        watcher = wait_for(lambda: watcher_pid(app, exe.with_name(NAME+'-worker')), 15, 'No sibling watcher')
        assert proc_exe.samefile(exe), f'Expected {exe}, running {proc_exe.readlink()}'
        wait_for(lambda: holds_file(watcher, database), 8, 'Watcher did not open the saved database')
        return dict(editorPid=app.pid, editor=str(proc_exe.readlink()), workerPid=watcher,
                    worker=str(Path('/proc', str(watcher), 'exe').readlink()), databaseInode=database.stat().st_ino)

    def launch_entry():
        pids = []
        app = GioUnix.DesktopAppInfo.new_from_filename(str(entry))
        assert app.launch_uris_as_manager([], None, GLib.SpawnFlags.DO_NOT_REAP_CHILD, None, None,
                                          lambda _, pid, data: pids.append(pid), None)
        pid, = pids
        handle = DesktopChild(pid, entry)
        stack.callback(handle.close)
        return handle

    def registered(app):
        for line in tray_log.read_text().splitlines():
            if not line.startswith('REGISTERED io.github.voltkraft.ImmichFolderWatch.Prototype.'):
                continue
            owner = line.split()[2]
            try:
                owner_pid, = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                    'GetConnectionUnixProcessID', GLib.Variant('(s)', (owner,)), None,
                    Gio.DBusCallFlags.NONE, 1500, None).unpack()
                if owner_pid == app.pid:
                    return owner
            except GLib.Error:
                continue

    def quit_app(app, log):
        button(app, log, 'Quit')
        assert app.wait(timeout=12) == 0

    with ExitStack() as stack:
        start_shell(stack, output, args.session + '-shell')
        tray_log = output / (args.session + '-tray.log')
        tray = checked_start(stack, [sys.executable, '-B', str(QA/'gui/watcher.py')], tray_log)
        wait_for(lambda: check_alive(tray, tray_log) or 'WATCHER_READY' in tray_log.read_text(), 8, 'No tray watcher')
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        bus_id, = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'GetId',
                                None, None, Gio.DBusCallFlags.NONE, 3000, None).unpack()
        if args.session == 'update':
            baseline = output / 'old-editor.log'
            previous = checked_start(stack, [old, *explicit], baseline)
            initial = verify(previous, baseline, old)
            def first_mapping():
                result = state(database)
                return result if any(row[1] == 'before update.png' for row in result[0]) else None
            before, clock = wait_for(first_mapping, 18, 'First transfer')
            assert clock
            button(previous, baseline, 'Settings', TABS)
            initial_check = control_in(previous, baseline, START_AT_LOGIN, 'check box')
            assert not entry.exists() and not initial_check.get_state_set().contains(Atspi.StateType.CHECKED)
            assert Atspi.Action.do_action(initial_check, 0)
            wait_for(entry.is_file, 10, 'Missing old login entry')
            old_argv = command()
            selected = json.loads(subprocess.check_output([old.with_name(NAME+'-worker'), *explicit, 'select-profile']))
            assert selected['path'] == str(profile)
            token = selected['selection']
            binding = ['--expect-profile', token] if token not in (None, 'default') else []
            assert old_argv == [str(old), '--background', '--profile', str(profile), *binding]
            quit_app(previous, baseline)
            initial_config = sha(profile/'active/config.yaml')
            expected = [str(new), *old_argv[1:]]
            def require_updated():
                try:
                    wait_for(lambda: command() == expected, 18, 'The login entry kept its previous executable')
                except TimeoutError:
                    config = Path(os.environ['XDG_CONFIG_HOME'])
                    write(output/'refused-update.json', dict(oldArgv=old_argv, expected=expected, observed=command(),
                                                            configHomeIsSymlink=config.is_symlink(),
                                                            oldExecutablePresent=old.is_file(), updatedExecutablePresent=new.is_file()))
                    raise
            running = None
            if args.old_running:
                active = launch_entry()
                running = verify(active, baseline, old)
                running['trayOwner'] = wait_for(lambda: registered(active), 10, 'Previous background tray')
                subprocess.run([new, '--background', *explicit], check=True, timeout=15, capture_output=True)
                assert command() == old_argv and active.poll() is None
                other_log = output/'separate-editor.log'
                other = checked_start(stack, [new, '--profile', work/'Independent test profile'], other_log)
                control_in(other, other_log, 'Profile opened', 'label')
                quit_app(other, other_log)
                assert command() == old_argv
                running.update(backgroundDidNotRetarget=True, independentProfileDidNotRetarget=True)
                subprocess.run([new, *explicit], check=True, timeout=15, capture_output=True)
                button(active, baseline, 'Settings', TABS)
                if args.reference:
                    control_in(active, baseline, START_AT_LOGIN, 'check box')
                    assert command() == old_argv
                else:
                    require_updated()
                    control_in(active, baseline, 'Check login startup again', 'button')
                    button(active, baseline, 'Check login startup again')
                    control_in(active, baseline, 'Check login startup again', 'button')
                    assert command() == expected
                assert watcher_pid(active, old.with_name(NAME+'-worker')) == running['workerPid']
                quit_app(active, baseline)
            if args.remove_old:
                old.parent.rename(work/'Old folder archived')
            current = None
            if args.old_running:
                # The foreground invocation that activated A is the only time B
                # is opened before the next login. Quitting A cannot undo it.
                assert command() == (old_argv if args.reference else expected)
                scan = None
            else:
                updated_log = output/'updated-editor.log'
                updated = checked_start(stack, [new, *explicit], updated_log)
                current = verify(updated, updated_log, new)
                scan = control_in(updated, updated_log, '0 uploaded  ·  0 downloaded  ·  1 unchanged', 'label').get_name()
                if args.reference:
                    button(updated, updated_log, 'Settings', TABS)
                    control_in(updated, updated_log, 'Check login startup again', 'button')
                    assert command() == old_argv
                else:
                    require_updated()
                    button(updated, updated_log, 'Settings', TABS)
                    check = control_in(updated, updated_log, START_AT_LOGIN, 'check box')
                    assert check.get_state_set().contains(Atspi.StateType.CHECKED)
                quit_app(updated, updated_log)
            new_argv = command()
            assert state(database) == (before, clock) and initial_config == sha(profile/'active/config.yaml')
            write(output/'update.json', dict(bus=bus_id, first=initial, foregroundActivationWhileOldRunning=running,
                                            updated=current, scan=scan, originalArgv=old_argv,
                                            updatedArgv=new_argv, previousRows=before, clock=clock, configSha256=initial_config))
        else:
            update = json.loads((output/'update.json').read_bytes())
            assert bus_id != update['bus'] and command() == update['updatedArgv']
            # Keep the new directory as the only available executable copy at its registered location.
            if old.parent.exists() and not args.reference:
                old.parent.rename(work/'Old folder archived')
            generated = work/'generated'
            generated.mkdir()
            generator = '/usr/lib/systemd/user-generators/systemd-xdg-autostart-generator'
            subprocess.run([generator, generated, generated, generated], check=True,
                           env={**os.environ, 'XDG_CONFIG_DIRS': str(work/'empty-config-dirs')})
            units = list((generated/'xdg-desktop-autostart.target.wants').glob('*immich*.service'))
            if args.reference and args.remove_old:
                assert not old.exists() and not units
                write(output/'login.json', dict(bus=bus_id, staleEntry=str(entry), argv=command(),
                                                missingExecutable=str(old), generatedUnits=[]))
                return
            unit, = units
            body = unit.read_text()
            exec_start, = [line.removeprefix('ExecStart=:') for line in body.splitlines() if line.startswith('ExecStart=:')]
            assert shlex.split(exec_start) == command() and f'SourcePath={entry}' in body
            (output/'generated-autostart.service').write_text(body)
            def starts():
                return [line for file in (profile/'active/activity').glob('immich-folder-watch-*.log')
                        for line in file.read_text().splitlines() if
                        'Folder monitoring started.' in line]
            prior_starts = set(starts())
            handle = launch_entry()
            pid = handle.pid
            log = output/'login-bus.log'
            target = old if args.reference else new
            launched = verify(handle, log, target)
            argv = Path('/proc', str(pid), 'cmdline').read_bytes().rstrip(b'\0').split(b'\0')
            assert [os.fsdecode(a) for a in argv] == command()
            assert update['first']['databaseInode'] == launched['databaseInode']
            if update['updated']:
                assert update['updated']['databaseInode'] == launched['databaseInode']
            launched['trayOwner'] = wait_for(lambda: registered(handle), 10, 'No tray item after the login launch')
            started, *_ = wait_for(lambda: [line for line in starts() if line not in prior_starts],
                                   16, 'No new monitoring session in the saved activity log')
            assert not any(node.get_role_name() == 'frame' for node in nodes(pid))
            reopened_rows, reopen_clock = state(database)
            assert [list(row) for row in reopened_rows] == update['previousRows']
            assert [list(row) for row in reopen_clock] == update['clock']
            assert sha(profile/'active/config.yaml') == update['configSha256']
            (work/'My test photos/after login.png').write_bytes(png())
            wait_for(lambda: len(state(database)[0]) == len(reopened_rows) + 1, 18, 'New arrival after background login')
            assert not any(node.get_role_name() == 'frame' for node in nodes(pid))
            subprocess.run([new, *explicit], check=True, timeout=15, capture_output=True)
            control_in(handle, log, 'Stop watching', 'button')
            assert watcher_pid(handle, target.with_name(NAME+'-worker')) == launched['workerPid']
            quit_app(handle, log)
            write(output/'login.json', dict(bus=bus_id, generatedUnit=unit.name, desktopEntry=str(entry),
                 desktopEntrySha256=sha(entry), argv=command(), launched=launched, watchStarted=started,
                 reopenedRows=reopened_rows, reopenedClock=reopen_clock,
                 transferredWhileHidden=True, exit=0))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path, nargs='*', metavar='ARCHIVE')
    parser.add_argument('--output', type=Path, required=True)
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument('--imported-from', type=Path, help='retired synthetic Flatpak profile from the signed cbf4e11 trial')
    profiles.add_argument('--separate', action='store_true', help='use a named explicit profile instead of the default profile')
    parser.add_argument('--config-link', action='store_true', help='use a symlink to the private GNOME configuration directory')
    parser.add_argument('--old-running', action='store_true', help='also open the new executable while the previous watcher runs at login')
    parser.add_argument('--remove-old', action='store_true', help='remove the old directory before opening the update')
    parser.add_argument('--reference', action='store_true', help='verify the previous behavior with the same archive twice')
    parser.add_argument('--session', choices=['update', 'login'], help=argparse.SUPPRESS)
    parser.add_argument('--fixture-ip', help=argparse.SUPPRESS)
    for option in ('old', 'new', 'work', 'profile'):
        parser.add_argument('--' + option, type=Path, help=argparse.SUPPRESS)
    arguments = parser.parse_args()
    if arguments.session:
        session(arguments)
    elif len(arguments.archives) == 2 and arguments.imported_from and not arguments.fixture_ip:
        import_namespace(arguments)
    elif len(arguments.archives) == 2:
        run(arguments)
    else:
        parser.error('Pass the previous and updated Linux x64 package archives.')

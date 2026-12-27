"""Reopen an existing GNOME profile from the XDG login entry after moving a portable update."""
import argparse
from contextlib import ExitStack, contextmanager, nullcontext
import gzip
import hashlib
import json
import os
from pathlib import Path
import select
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
from types import SimpleNamespace
from urllib.parse import urlsplit

from first_profile_start import state
from gnome_key_display import DONOR
from gnome_named_mirror import observe_transfers, publish
from immich_server import PERMISSIONS, SERVER, Peer, create_api_keys, disposable_server, png

QA = Path(__file__).resolve().parents[1]
NAME = 'immich-folder-watch'
ARCHIVE_DIR = NAME + '-linux-x64'
START_AT_LOGIN = 'Start in background at login'
UNSUPPORTED_PATH = 'GNOME login startup cannot use a backslash, dollar sign or backtick in the application or profile path.'
TABS = ('button', 'toggle button', 'radio button', 'check box')
REMOTE_NAME = 'published while logged out.png'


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
    flags = ('old_running', 'separate', 'reference', 'remove_old', 'config_link', 'special_paths',
             'literal_paths', 'literal_program', 'check_refused_path', 'check_launch_aliases', 'english_import',
             'session_manager', 'compressed_inventory')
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


def configure(worker, home_env, profile, media, url, key, album=None):
    def command(action, draft=None):
        output = subprocess.run([worker, '--profile', profile, action], input=json.dumps(draft) if draft else '',
                                env=home_env, text=True, capture_output=True, timeout=30)
        if output.returncode:
            raise RuntimeError(json.loads(output.stderr)['error'])
        return json.loads(output.stdout)
    draft = command('describe')
    source = dict(path=str(media), mode='uploadAll', extensions=['.png'])
    if album:
        source.update(mode='sync', albumName=album)
    draft.update(serverUrl=url, apiKey=key, allowInsecureHttp=True, batchIntervalSeconds=1, sources=[source])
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
        new_folder = 'Aktualisiert "50%=Größe"' if args.special_paths or args.literal_program else 'Updated portable version'
        if args.literal_paths or args.literal_program:
            new_folder += r' \x61 $HOME `Fotos`'
        new, new_build = extract(args.archives[1], work/new_folder)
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
        profile_folder = 'Bilder "25%=Größe"' if args.special_paths else 'Separate profile'
        if args.literal_paths:
            profile_folder += r' \x62 `Archiv` ${USER}'
        profile = work/profile_folder if args.separate else default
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
            donor_hashes = dict(DONOR)
            if args.english_import:
                # Vary just the saved .NET preference on the disposable donor.
                yaml = donor / 'config.yaml'
                original_yaml = yaml.read_bytes()
                old_language = b"  language: 'auto'"
                assert original_yaml.count(old_language) == 1
                yaml.write_bytes(original_yaml.replace(old_language, b"  language: 'EN'"))
                donor_hashes['config.yaml'] = sha(yaml)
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
            assert sha(profile/'active/config.yaml') == donor_hashes['config.yaml']
            assert state(profile/'active/sync-state.db') == (donor_rows, donor_clocks)
        media = work/'My test photos'
        media.mkdir()
        original = media/'before update.png'
        original.write_bytes(png())
        after = media/'after login.png'
        server = nullcontext((None, Peer(args.fixture_ip))) if args.fixture_ip else disposable_server(low_memory=True)
        coding_records = []
        stage = 'setup'
        def encode_inventory(path, accepted, data):
            if stage != 'login':
                return data, None
            wire = gzip.compress(data, mtime=0)
            parsed = json.loads(data)
            entries = parsed if path == '/api/albums' else parsed['assets']['items']
            coding_records.append(dict(path=path, accepted=accepted, ids=[item['id'] for item in entries],
                                       originalGetsBeforeReply=[r['id'] for r in transfers if r['method'] == 'GET'],
                                       sha256=hashlib.sha256(data).hexdigest(),
                                       wireSha256=hashlib.sha256(wire).hexdigest()))
            return wire, 'gzip'
        with server as (_, api), observe_transfers(api, encode_inventory=encode_inventory if args.compressed_inventory else None) as (url, transfers, _):
            token, (key,) = create_api_keys(api, PERMISSIONS)
            access = {'x-api-key': key}
            version = api.call('GET', '/server/version', headers=access)
            album = api.call('POST', '/albums', {'albumName':'GNOME login inventory'}, access) if args.compressed_inventory else None
            configure(worker, env, profile, media, url, key, album['albumName'] if album else None)
            reports = {}
            stages = ['update', 'login']
            if args.check_refused_path:
                stages.append('refusal')
            for stage in stages:
                if album and stage == 'login':
                    donor = work/REMOTE_NAME
                    donor.write_bytes(png())
                    remote_id = publish(api, token, album['id'], donor)
                    assert not (media/REMOTE_NAME).exists()
                runtime = work / (stage + '-runtime')
                runtime.mkdir(mode=0o700)
                env['XDG_RUNTIME_DIR'] = str(runtime)
                cmd = ['dbus-run-session', '--', sys.executable, '-B', Path(__file__).resolve(), '--session', stage,
                       '--old', old, '--new', new, '--work', work, '--profile', profile, '--output', output]
                cmd.extend(selected_flags(args))
                with (output / (stage + '-bus.log')).open('w') as log:
                    session_env = dict(env, LC_ALL='de_DE.UTF-8') if args.english_import and stage == 'login' else env
                    subprocess.run(cmd, check=True, timeout=120, env=session_env, stdout=log, stderr=subprocess.STDOUT)
                reports[stage] = json.loads((output / (stage + '.json')).read_bytes())
            expected = [original] if args.reference and args.remove_old else [original, after]
            if args.special_paths and not args.session_manager and not (args.reference and args.remove_old):
                expected.append(media/'after systemd login.png')
            if args.check_refused_path:
                expected.append(media/'after refused relocation.png')
            uploads = [r for r in transfers if r['method'] == 'POST']
            downloads = [r for r in transfers if r['method'] == 'GET']
            assert [(r['name'], r['result']) for r in uploads] == [(p.name, 'created') for p in expected]
            rows, clocks = state(profile/'active/sync-state.db')
            assets = api.call('POST', '/search/metadata', {'page': 1, 'size': 100}, access)['assets']
            assert {a['id'] for a in assets['items']} == {r['id'] for r in transfers} and not assets.get('nextPage')
            if album:
                downloaded, = downloads
                assert downloaded == dict(method='GET', id=remote_id, sha256=sha(donor), status=200)
                assert (media/REMOTE_NAME).read_bytes() == donor.read_bytes()
                assert [tuple(row[1:]) for row in rows if row[2] == remote_id] == [(REMOTE_NAME, remote_id, donor.stat().st_size)]
                assert all('gzip' in (record['accepted'] or '').split(', ') for record in coding_records)
                for path, match in [('/api/albums', album['id']), ('/api/search/metadata', remote_id)]:
                    assert any(record['path'] == path and match in record['ids']
                               and remote_id not in record['originalGetsBeforeReply'] for record in coding_records)
                album_assets = api.call('POST', '/search/metadata', {'albumIds':[album['id']], 'page':1, 'size':100}, access)['assets']
                assert {r['id'] for r in album_assets['items']} == {r['id'] for r in transfers} and not album_assets.get('nextPage')
            else:
                assert not downloads
            for transfer in uploads:
                name, asset = transfer['name'], transfer['id']
                contents = (media/name).read_bytes()
                assert api.call('GET', '/assets/' + asset + '/original', headers=access, raw=True) == contents
                assert transfer['sha256'] == sha(media/name)
                assert [tuple(row[1:]) for row in rows if row[1] == name] == [(name, asset, len(contents))]
            if args.separate or args.imported_from:
                assert not default.exists()
            if args.imported_from:
                assert all(sha(donor/name) == checksum for name, checksum in donor_hashes.items())
                assert all(sha(args.imported_from/name) == checksum for name, checksum in DONOR.items())
                assert sorted(f.name for f in donor.iterdir()) == sorted(DONOR)
                assert set(donor_rows) <= set(rows) and set(donor_clocks) <= set(clocks)
        assert config.is_symlink() == args.config_link
        assert config_identity == (config.lstat().st_ino, config.stat().st_ino)
        report = dict(specialPaths=args.special_paths, literalPaths=args.literal_paths,
                      literalProgram=args.literal_program,
                      symlinkedConfigHome=args.config_link, configHomeInodes=config_identity,
                      gnome=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                      server=version, image=SERVER, previous=old_build, updated=new_build, stages=reports,
                      separateProfile=args.separate, oldFolderRemovedBeforeUpdate=args.remove_old, oldRunningDuringUpdate=args.old_running,
                      importedDonor=donor_hashes if args.imported_from else None, profile=str(profile),
                      originalRequests=transfers, mappings=rows, accountClock=clocks, unchangedReference=args.reference)
        if args.compressed_inventory:
            report['compressedInventory'] = dict(coding='gzip', albumId=album['id'], remoteId=remote_id, replies=coding_records)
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


@contextmanager
def generated_service(unit, work, executable, wait_for):
    """Run the generated service once with the private GNOME bus and profile."""
    host_runtime = Path('/run/user') / str(os.getuid())
    manager_env = dict(os.environ, XDG_RUNTIME_DIR=str(host_runtime),
                       DBUS_SESSION_BUS_ADDRESS=f'unix:path={host_runtime}/bus')
    unit_dir = host_runtime/'systemd/user'
    try:
        unit_dir.mkdir()
        created_dir = True
    except FileExistsError:
        created_dir = False
    try:
        with ExitStack() as stack:
            # Give this unit a unique name. It is never enabled in the host session.
            copy = stack.enter_context(tempfile.NamedTemporaryFile(dir=unit_dir, prefix='ifw-qa-login-', suffix='.service'))
            service = Path(copy.name)
            copy.write(unit.read_bytes())
            copy.flush()
            changes = service.with_name(service.name + '.d')
            changes.mkdir(mode=0o700)
            stack.callback(changes.rmdir)
            private_env = work/'systemd-login.env'
            keys = ('HOME', 'XDG_RUNTIME_DIR', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME',
                    'XDG_STATE_HOME', 'XDG_SESSION_TYPE', 'XDG_CURRENT_DESKTOP', 'DBUS_SESSION_BUS_ADDRESS',
                    'DBUS_SYSTEM_BUS_ADDRESS', 'WAYLAND_DISPLAY', 'GIO_USE_VFS', 'GSETTINGS_BACKEND',
                    'ATSPI_DBUS_IMPLEMENTATION', 'LC_ALL', 'HTTPS_PROXY', 'NO_PROXY')
            # These values are selected by this fixture and contain no shell escapes.
            with private_env.open('x') as out:
                for key in keys:
                    value = os.environ[key]
                    assert not any(c in value for c in ('"', '\\', '\n', '\r'))
                    out.write(f'{key}="{value}"\n')
            settings = changes/'private-session.conf'
            stack.callback(settings.unlink)
            runtime = os.environ['XDG_RUNTIME_DIR'].replace('%', '%%')
            settings.write_text(f'[Service]\nEnvironmentFile={str(private_env).replace("%", "%%")}\n'
                                f'ExecCondition=/usr/bin/test "${{XDG_RUNTIME_DIR}}" = "{runtime}"\n'
                                'UnsetEnvironment=DISPLAY XAUTHORITY AT_SPI_BUS_ADDRESS\n')
            systemctl = ['systemctl', '--user']
            with subprocess.Popen([*systemctl, 'start', '--wait', service.name], env=manager_env) as starter:
                try:
                    def main_pid():
                        if starter.poll() is not None:
                            raise RuntimeError(f'{service.name} exited before the desktop started ({starter.returncode})')
                        result = subprocess.run([*systemctl, 'show', '-p', 'MainPID', '--value', service.name],
                                                env=manager_env, capture_output=True, text=True, timeout=5)
                        pid = int(result.stdout.strip() or '0') if result.returncode == 0 else 0
                        if not pid:
                            return None
                        # systemd can report the launcher's PID during execve. Read its
                        # environment only once that same PID is the packaged editor.
                        try:
                            return pid if executable.samefile(Path('/proc', str(pid), 'exe')) else None
                        except (FileNotFoundError, PermissionError, ProcessLookupError):
                            return None
                    pid = wait_for(main_pid, 12, 'systemd did not start the generated login service')
                    values = Path('/proc', str(pid), 'environ').read_bytes().split(b'\0')
                    for name in ('HOME', 'XDG_RUNTIME_DIR', 'DBUS_SESSION_BUS_ADDRESS'):
                        assert os.fsencode(f'{name}={os.environ[name]}') in values
                    yield SimpleNamespace(pid=pid, args=[service.name], poll=starter.poll, wait=starter.wait,
                                          returncode=None), service.name
                finally:
                    state = subprocess.check_output(
                        [*systemctl, 'show', '-p', 'ActiveState', '--value', service.name],
                        env=manager_env, text=True, timeout=12).strip()
                    if starter.poll() is None or state not in ('inactive', 'failed'):
                        subprocess.run([*systemctl, 'stop', service.name], env=manager_env,
                                       capture_output=True, timeout=12, check=True)
                    failed = subprocess.run([*systemctl, 'is-failed', '--quiet', service.name],
                                            env=manager_env, timeout=12)
                    if failed.returncode == 0:
                        subprocess.run([*systemctl, 'reset-failed', service.name], env=manager_env,
                                       capture_output=True, timeout=12, check=True)
    finally:
        if created_dir and not any(unit_dir.iterdir()):
            unit_dir.rmdir()


def disable_login_once(app, log, entry):
    """Wait for the old editor to confirm each asynchronous login change."""
    from import_desktop import Atspi, GLib, check_alive, nodes, wait_for

    pid = app.pid

    def ready(checked):
        check_alive(app, log)
        assert app.pid == pid
        if (checked and not entry.is_file()) or (not checked and entry.exists()):
            return None
        try:
            matches = [node for node in nodes(pid) if node.get_role_name() == 'check box'
                       and node.get_name() == START_AT_LOGIN and node.get_process_id() == pid]
            if len(matches) != 1:
                return None
            box, = matches
            state = box.get_state_set()
            if (state.contains(Atspi.StateType.CHECKED) == checked
                    and state.contains(Atspi.StateType.ENABLED)
                    and Atspi.Action.get_n_actions(box) == 1
                    and Atspi.Action.get_action_name(box, 0) == 'click'):
                return box
        except GLib.Error:
            # AccessKit removes Click while the old editor is still writing.
            return None

    box = wait_for(lambda: ready(True), 10, 'Old editor did not confirm enabling login startup')
    check_alive(app, log)
    assert app.pid == pid and entry.is_file()
    # A failed reply can follow an accepted click. Never retry the action.
    assert Atspi.Action.do_action(box, 0)
    wait_for(lambda: ready(False), 10, 'Old editor did not confirm disabling login startup')
    check_alive(app, log)
    assert app.pid == pid and not entry.exists()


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
        # A registered product command has only literal percent signs. GIO
        # expands desktop field codes after tokenizing the command.
        argv = [arg.replace('%%', '%') for arg in argv]
        if argv[:2] == ['/usr/bin/env', '-C']:
            directory, program = argv[2:4]
            assert os.path.isabs(directory) and program == './' + NAME
            argv = [str(Path(directory)/program), *argv[4:]]
        elif argv[:2] == ['/bin/sh', '-c']:
            # Inspect the registered data without running the script. The real
            # GIO and systemd processes must independently confirm this selection.
            program, profile = (os.fsdecode(bytes.fromhex(value)) for value in argv[3:5])
            assert os.path.isabs(program) and os.path.isabs(profile)
            argv = [program, '--background', '--profile', profile, *argv[5:]]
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
        if args.session == 'refusal':
            # The normal login entry already started the product from the updated directory.
            safe_entry = entry.read_bytes()
            safe_hash = sha(entry)
            assert command()[0] == str(new)
            refused = work/r'Another version \x61'/NAME
            shutil.copytree(new.parent, refused.parent)
            log = output/'refused-editor.log'
            app = checked_start(stack, [refused, *explicit], log)
            launched = verify(app, log, refused)
            login = json.loads((output/'login.json').read_bytes())['launched']
            assert launched['databaseInode'] == login['databaseInode']
            before, _ = state(database)
            assert entry.read_bytes() == safe_entry
            dialog_log = output/'refused-dialog.log'
            dialog = checked_start(stack, [refused, *explicit], dialog_log)
            reason = control_in(dialog, dialog_log, UNSUPPORTED_PATH, 'label').get_name()
            quit_app(dialog, dialog_log)
            (work/'My test photos/after refused relocation.png').write_bytes(png())
            wait_for(lambda: len(state(database)[0]) == len(before) + 1, 18, 'Foreground upload after refused relocation')
            quit_app(app, log)
            assert entry.read_bytes() == safe_entry and set(before) <= set(state(database)[0])

            # Register this exact path with the previous package in a second private XDG home.
            # Then replace its executables in place so the current editor sees the real old entry.
            current = work/'Refused version saved'
            refused.parent.rename(current)
            shutil.copytree(work/'Old folder archived', refused.parent)
            other_config = work/'Separate autostart home'
            other_config.mkdir(mode=0o700)
            legacy_env = dict(os.environ, XDG_CONFIG_HOME=str(other_config))
            legacy_entry = other_config/'autostart'/entry.name
            # Keep all launches on the same configured profile, including when it is the default.
            legacy_args = [refused, '--profile', profile]
            old_app = checked_start(stack, legacy_args, log, env=legacy_env)
            button(old_app, log, 'Settings', TABS)
            button(old_app, log, START_AT_LOGIN, 'check box')
            wait_for(legacy_entry.is_file, 10, 'Previous version did not register its literal path')
            old_hash = sha(legacy_entry)
            old_entry = legacy_entry.read_text()
            quit_app(old_app, log)
            refused.parent.rename(work/'Previous version saved')
            current.rename(refused.parent)
            replacement = checked_start(stack, legacy_args, log, env=legacy_env)
            button(replacement, log, 'Settings', TABS)
            checkbox = control_in(replacement, log, START_AT_LOGIN, 'check box')
            assert checkbox.get_state_set().contains(Atspi.StateType.CHECKED) and sha(legacy_entry) == old_hash
            assert Atspi.Action.do_action(checkbox, 0)
            wait_for(lambda: not legacy_entry.exists(), 10, 'Explicit disable kept the old entry')
            def unchecked():
                check = control_in(replacement, log, START_AT_LOGIN, 'check box')
                return check if not check.get_state_set().contains(Atspi.StateType.CHECKED) else None
            checkbox = wait_for(unchecked, 10, 'Login setting did not become unchecked')
            assert Atspi.Action.do_action(checkbox, 0)
            enable_reason = control_in(replacement, log, 'Login startup: ' + UNSUPPORTED_PATH, 'label').get_name()
            quit_app(replacement, log)
            assert not legacy_entry.exists() and entry.read_bytes() == safe_entry
            write(output/'refusal.json', dict(bus=bus_id, refusedExecutable=str(refused), previousLogin=command(),
                workingEntrySha256Before=safe_hash, workingEntrySha256After=sha(entry), foreground=launched,
                visibleRefusal=reason, legacyEntry=old_entry, legacyEntrySha256=old_hash, legacyExplicitlyDisabled=True,
                visibleEnableRefusal=enable_reason))
        elif args.session == 'update':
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
            if args.old_running:
                # Opt out in the old editor, then open the update with the same profile.
                disable_login_once(previous, baseline, entry)
                subprocess.run([new, *explicit], check=True, timeout=15, capture_output=True)
                assert previous.poll() is None and watcher_pid(previous, old.with_name(NAME+'-worker')) == initial['workerPid']
                check = control_in(previous, baseline, START_AT_LOGIN, 'check box')
                assert not entry.exists() and not check.get_state_set().contains(Atspi.StateType.CHECKED)
                initial['disabledAfterOpeningUpdate'] = True
                assert Atspi.Action.do_action(check, 0)
                wait_for(entry.is_file, 10, 'Missing entry after enabling login startup again')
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
            if args.literal_program:
                assert entry.read_text().split('\nExec=', 1)[1].startswith('/bin/sh -c ')
                assert binding and new_argv[-2:] == binding
            assert state(database) == (before, clock) and initial_config == sha(profile/'active/config.yaml')
            write(output/'update.json', dict(bus=bus_id, first=initial, foregroundActivationWhileOldRunning=running,
                                            updated=current, scan=scan, originalArgv=old_argv,
                                            updatedArgv=new_argv, desktopEntry=entry.read_text(),
                                            previousRows=before, clock=clock, configSha256=initial_config))
        else:
            update = json.loads((output/'update.json').read_bytes())
            assert bus_id != update['bus'] and command() == update['updatedArgv']
            # Keep the new directory as the only available executable copy at its registered location.
            if old.parent.exists() and not args.reference:
                old.parent.rename(work/'Old folder archived')
            unit = None
            versions = dict(glib=f'{GLib.MAJOR_VERSION}.{GLib.MINOR_VERSION}.{GLib.MICRO_VERSION}',
                            systemd=subprocess.check_output(['systemctl', '--version'], text=True).splitlines()[0])
            if not args.session_manager:
                generated = work/'generated'
                generated.mkdir()
                generator = '/usr/lib/systemd/user-generators/systemd-xdg-autostart-generator'
                run_generator = subprocess.run([generator, generated, generated, generated], check=True,
                    env={**os.environ, 'XDG_CONFIG_DIRS': str(work/'empty-config-dirs')}, text=True, capture_output=True)
                units = list((generated/'xdg-desktop-autostart.target.wants').glob('*immich*.service'))
                if args.reference and args.remove_old:
                    assert not old.exists() and not units
                    write(output/'login.json', dict(bus=bus_id, staleEntry=str(entry), argv=command(),
                                                    missingExecutable=str(old), generatedUnits=[]))
                    return
                if not units:
                    try:
                        GioUnix.DesktopAppInfo.new_from_filename(str(entry))
                        lookup = 'found'
                    except (GLib.Error, TypeError) as error:
                        lookup = str(error)
                    write(output/'refused-login.json', dict(entry=entry.read_text(), expected=command(),
                          gioLookup=lookup, generatedUnits=[], generatorMessage=run_generator.stderr, versions=versions))
                    raise AssertionError('No generated autostart unit: ' + run_generator.stderr)
                unit, = units
                body = unit.read_text()
                exec_start, = [line for line in body.splitlines() if line.startswith('ExecStart=:')]
                assert f'SourcePath={entry}' in body
                if not args.special_paths and not args.literal_program:
                    # The ordinary fixture paths need only space quoting in the generated unit.
                    assert exec_start == 'ExecStart=:' + ' '.join(f'"{arg}"' if ' ' in arg else arg for arg in command())
                (output/'generated-autostart.service').write_text(body)
            def starts():
                return [line for file in (profile/'active/activity').glob('immich-folder-watch-*.log')
                        for line in file.read_text().splitlines() if
                        'Folder monitoring started.' in line]
            log = output/'login-bus.log'
            target = old if args.reference else new
            def observe_login(handle):
                launched = verify(handle, log, target)
                proc = Path('/proc', str(handle.pid))
                argv = [os.fsdecode(a) for a in (proc/'cmdline').read_bytes().rstrip(b'\0').split(b'\0')]
                expected = [str(target), *update['originalArgv'][1:]]
                assert (proc/'cwd'/argv[0]).samefile(expected[0]) and argv[1:] == expected[1:]
                launched['argv'] = argv
                assert update['first']['databaseInode'] == launched['databaseInode']
                if update['updated']:
                    assert update['updated']['databaseInode'] == launched['databaseInode']
                launched['trayOwner'] = wait_for(lambda: registered(handle), 10, 'No tray item after the login launch')
                assert not any(node.get_role_name() == 'frame' for node in nodes(handle.pid))
                return launched
            prior_starts = set(starts())
            before_login = state(database)
            assert [list(row) for row in before_login[0]] == update['previousRows']
            assert [list(row) for row in before_login[1]] == update['clock']
            opening = None
            if args.session_manager:
                from gnome_login_session import launch_at_session_open
                pid, opening = launch_at_session_open(stack, work, output, entry, bus)
                handle = DesktopChild(pid, entry)
                stack.callback(handle.close)
            else:
                handle = launch_entry()
            pid = handle.pid
            launched = observe_login(handle)
            started, *_ = wait_for(lambda: [line for line in starts() if line not in prior_starts],
                                   16, 'No new monitoring session in the saved activity log')
            assert not any(node.get_role_name() == 'frame' for node in nodes(pid))
            if args.compressed_inventory:
                # The remote photo was published after the previous session quit.
                # Startup can finish its download before its tray appears.
                wait_for(lambda: any(r[1] == REMOTE_NAME for r in state(database)[0]),
                         25, 'No remote original on opening the compressed album')
            reopened_rows, reopen_clock = state(database)
            if args.compressed_inventory:
                existing = [list(row) for row in reopened_rows if row[1] != REMOTE_NAME]
                assert existing == update['previousRows'] and len(reopened_rows) == len(existing) + 1
            else:
                assert (reopened_rows, reopen_clock) == before_login
            assert sha(profile/'active/config.yaml') == update['configSha256']
            (work/'My test photos/after login.png').write_bytes(png())
            wait_for(lambda: len(state(database)[0]) == len(reopened_rows) + 1, 18, 'New arrival after background login')
            assert not any(node.get_role_name() == 'frame' for node in nodes(pid))
            subprocess.run([new, *explicit], check=True, timeout=15, capture_output=True)
            control_in(handle, log, 'Stop watching', 'button')
            if args.english_import:
                worker = target.with_name(NAME + '-worker')
                draft = json.loads(subprocess.check_output([worker, '--profile', str(profile), 'describe']))
                assert draft['localization']['language'] == 'EN'
                revision = (target.parent/'REVISION.txt').read_text('ascii').strip()
                header = control_in(handle, log, f'Rust prototype version: 0.0.0 ({revision[:12]})', 'label').get_name()
                launched['importedLanguage'] = dict(saved='EN', systemLocale=os.environ['LC_ALL'], header=header)
            assert watcher_pid(handle, target.with_name(NAME+'-worker')) == launched['workerPid']
            quit_app(handle, log)
            service_launch = None
            if args.special_paths and unit:
                before_systemd = state(database)
                with generated_service(unit, work, target, wait_for) as (app, runtime_unit):
                    service_launch = observe_login(app)
                    assert state(database) == before_systemd
                    (work/'My test photos/after systemd login.png').write_bytes(png())
                    wait_for(lambda: len(state(database)[0]) == len(before_systemd[0]) + 1,
                             18, 'New arrival after systemd login')
                    assert not any(node.get_role_name() == 'frame' for node in nodes(app.pid))
                    subprocess.run([new, *explicit], check=True, timeout=15, capture_output=True)
                    control_in(app, log, 'Stop watching', 'button')
                    assert watcher_pid(app, target.with_name(NAME+'-worker')) == service_launch['workerPid']
                    quit_app(app, log)
                    service_launch.update(runtimeUnit=runtime_unit, generatedUnitSha256=sha(unit), privateSession=True,
                                          transferredWhileHidden=True, exit=0)
            aliases = []
            if args.check_launch_aliases:
                for alias, options in [
                    ('--BaCkGrOuNd', ['--BaCkGrOuNd', '--profile', str(profile)]),
                    ('--AUTOSTART', ['--profile', str(profile), '--AUTOSTART']),
                ]:
                    prior = set(starts())
                    rows = state(database)
                    alias_log = output/(alias[2:] + '.log')
                    hidden = checked_start(stack, [target, *options], alias_log)
                    session = verify(hidden, alias_log, target)
                    wait_for(lambda: set(starts()) - prior, 15, 'Watcher did not start for ' + alias)
                    wait_for(lambda: registered(hidden), 10, 'Tray did not appear for ' + alias)
                    assert not any(node.get_role_name() == 'frame' for node in nodes(hidden.pid))
                    assert session['databaseInode'] == launched['databaseInode'] and state(database) == rows
                    subprocess.run([target, '--profile', str(profile)], check=True, timeout=15, capture_output=True)
                    control_in(hidden, alias_log, 'Stop watching', 'button')
                    assert watcher_pid(hidden, target.with_name(NAME+'-worker')) == session['workerPid']
                    quit_app(hidden, alias_log)
                    aliases.append(dict(arguments=options, session=session, hidden=True, activated=True))
            write(output/'login.json', dict(bus=bus_id, generatedUnit=unit.name if unit else None, desktopEntry=str(entry),
                 desktopEntrySha256=sha(entry), argv=command(), launched=launched, watchStarted=started,
                 reopenedRows=reopened_rows, reopenedClock=reopen_clock, systemdLaunch=service_launch, versions=versions,
                 transferredWhileHidden=True, exit=0, **({'sessionOpening': opening} if opening else {}),
                 **({'launchAliases': aliases} if aliases else {})))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archives', type=Path, nargs='*', metavar='ARCHIVE')
    parser.add_argument('--output', type=Path, required=True)
    profiles = parser.add_mutually_exclusive_group()
    profiles.add_argument('--imported-from', type=Path, help='retired synthetic Flatpak profile from the signed cbf4e11 trial')
    profiles.add_argument('--separate', action='store_true', help='use a named explicit profile instead of the default profile')
    parser.add_argument('--english-import', action='store_true', help='import an uppercase English preference, then sign in on a German GNOME session')
    parser.add_argument('--session-manager', action='store_true', help='observe the installed GNOME session manager starting the updated entry as its application phase opens')
    parser.add_argument('--compressed-inventory', action='store_true', help='publish a photo while logged out and serve the real Immich album inventory with gzip at login')
    parser.add_argument('--config-link', action='store_true', help='use a symlink to the private GNOME configuration directory')
    parser.add_argument('--special-paths', action='store_true', help='move into a directory containing a percent sign, quotes, equals and non-ASCII text, with an explicit profile containing the same characters')
    parser.add_argument('--literal-paths', action='store_true', help='also include literal backslashes, dollar signs and backticks in the program and profile directories')
    parser.add_argument('--literal-program', action='store_true', help='use a program directory with literal path characters for the bound Flatpak import and launch its entry through GIO')
    parser.add_argument('--check-refused-path', action='store_true', help='also open the update from a directory with a literal backslash, then remove and try to enable a legacy entry there')
    parser.add_argument('--old-running', action='store_true', help='also open the new executable while the previous watcher runs at login')
    parser.add_argument('--check-launch-aliases', action='store_true', help='open the packaged editor hidden with both mixed-case startup flags and activate the same profile')
    parser.add_argument('--remove-old', action='store_true', help='remove the old directory before opening the update')
    parser.add_argument('--reference', action='store_true', help='verify the previous behavior with the same archive twice')
    parser.add_argument('--session', choices=['update', 'login', 'refusal'], help=argparse.SUPPRESS)
    parser.add_argument('--fixture-ip', help=argparse.SUPPRESS)
    for option in ('old', 'new', 'work', 'profile'):
        parser.add_argument('--' + option, type=Path, help=argparse.SUPPRESS)
    arguments = parser.parse_args()
    if arguments.compressed_inventory and (not arguments.session_manager or not arguments.old_running or arguments.reference):
        parser.error('--compressed-inventory checks a running old package and its updated GNOME login using --old-running --session-manager')
    if arguments.session_manager and arguments.reference and arguments.remove_old:
        parser.error('A removed reference executable cannot supply a session-manager launch signal')
    if arguments.english_import and not (arguments.imported_from or arguments.session):
        parser.error('--english-import uses a disposable copy of --imported-from')
    if arguments.check_refused_path and arguments.reference:
        parser.error('--check-refused-path requires a newer package')
    if arguments.literal_paths:
        if arguments.check_refused_path or arguments.reference:
            parser.error('--literal-paths checks two successful launches of the updated package')
        arguments.special_paths = True
    if arguments.literal_program and not arguments.session and not arguments.imported_from:
        parser.error('--literal-program exercises a bound imported profile')
    if arguments.special_paths:
        if arguments.imported_from:
            parser.error('--special-paths exercises an explicit profile')
        arguments.separate = True
    if arguments.session:
        session(arguments)
    elif len(arguments.archives) == 2 and arguments.imported_from and not arguments.fixture_ip:
        import_namespace(arguments)
    elif len(arguments.archives) == 2:
        run(arguments)
    else:
        parser.error('Pass the previous and updated Linux x64 package archives.')

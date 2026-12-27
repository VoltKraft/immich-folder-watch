"""Install a local Rust Flatpak in a disposable GNOME session; observe its update and retained profile."""
import argparse
from contextlib import ExitStack, nullcontext
import errno
import fcntl
import hashlib
import importlib
import json
import os
from pathlib import Path
import platform
import re
import socket
import subprocess
import sys
from urllib.parse import urlsplit

HERE = Path(__file__).resolve().parent
PROTO = HERE.parent
QA = PROTO.parent
APP = 'io.github.voltkraft.immich-folder-watch'
REF = f'app/{APP}/x86_64/master'
PROGRAM = 'immich-folder-watch'
# The first installable control still advertised the portable Wayland ID.
LEGACY_WAYLAND_ID_REVISION = '27f96a54c0222b759cbec006cf3e40484fe62020'
REPAIR_MODES = ('repair-portal-control', 'repair-portal')
WRITER_MODES = ('writer-portal', 'writer-cleanup')
# Each trial uses the installed bundle and a private loopback-only desktop.
# Keep these out of TRANSFER_MODES, which connects to a Docker fixture.
INSTALLED = {
    'notification': 'installed_notification.py',
    'notification-repeat': 'installed_notification.py',
    'installed-portal': 'installed_portal.py',
    'installed-tray': 'installed_tray.py',
    'installed-logs': 'installed-logs/installed_logs.py',
}
TRANSFER_MODES = ('update', 'single-folder', 'menu-repair', 'login-control', 'login-profiles', *REPAIR_MODES)
OUT = Path('/qa')
RUNTIME_DIR = Path('/run/user') / str(os.getuid()) if '--inside' in sys.argv else Path('/run/user/0')
SYSTEM = Path('/tmp/private-flatpak-system')
sys.path[:0] = [str(PROTO), str(QA/'performance'), str(QA/'portal-dialog')]


def sha(path):
    with path.open('rb') as src:
        return hashlib.file_digest(src, 'sha256').hexdigest()


def write(path, value):
    path.write_text(json.dumps(value, indent=2) + '\n')


def command(args, **opts):
    return subprocess.check_output(args, text=True, timeout=30, **opts).strip()


def local_runtime(name):
    ref = f'runtime/{name}/x86_64/26.08'
    path = Path(command(['flatpak', '--system', 'info', '--show-location', ref]))
    assert re.fullmatch('[a-f0-9]{64}', path.name) and path == Path('/var/lib/flatpak') / ref / path.name
    assert path.resolve(strict=True) == path
    return path, dict(ref=ref, commit=path.name, metadata=sha(path/'metadata'))


def desktop_uid(mode):
    # Nautilus refuses to run as root. This is the mapped uid in a new user namespace.
    return 1000 if mode in INSTALLED else 0


def run(args):
    from flatpak_fixture import SYS_DIRS
    from linux import namespace
    from immich_server import disposable_server
    if platform.machine() != 'x86_64':
        raise ValueError('The installed desktop trial requires a native Linux x64 host')
    output = args.output.resolve()
    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    pins = {}
    cmd = namespace(output, QA, None)
    uid = str(desktop_uid(args.mode))
    runtime = '/run/user/'+uid
    caps = ['--cap-add', 'CAP_SYS_ADMIN', '--cap-add', 'CAP_SETFCAP', '--cap-add', 'CAP_NET_ADMIN'] if uid == '0' else []
    cmd[cmd.index('--chdir'):] = ['--uid', uid, '--gid', uid, *caps,
                                  '--dev-bind', '/dev/fuse', '/dev/fuse', '--tmpfs', '/sys', '--dir', '/var/tmp',
                                  *(part for path in SYS_DIRS for part in ('--dir', path))]
    for name in ('org.freedesktop.Platform', 'org.freedesktop.Platform.GL.default'):
        path, pin = local_runtime(name)
        pins[name] = pin
        cmd.extend(['--ro-bind', str(path), str(SYSTEM/pin['ref']/path.name)])
    user = 'root' if uid == '0' else 'synthetic'
    (output/'etc/passwd').write_text(f'{user}:x:{uid}:{uid}:Synthetic user:/tmp/home:/bin/false\n')
    (output/'etc/group').write_text(f'{user}:x:{uid}:\n')
    if args.mode == 'installed-logs':
        import uuid
        (output/'etc/machine-id').write_text(uuid.uuid4().hex+'\n')
        (output/'etc/group').write_text(f'{user}:x:{uid}:\nsystemd-journal:x:190:\n')
        # Limit the private journal to the invoking scope's read-only cgroup.
        for line in Path('/proc/self/cgroup').read_text().splitlines():
            member = Path(line[3:])
            if line.startswith('0::') and member.is_absolute() and member != Path('/') and '..' not in member.parts:
                group = Path('/sys/fs/cgroup') / member.relative_to('/')
                if (group/'cgroup.controllers').is_file():
                    cmd += ['--ro-bind', str(group), '/sys/fs/cgroup']
    portal = None
    if args.patched_documents:
        from gnome_desktop import PATCHED_DOCUMENTS_SHA256
        program = args.patched_documents.resolve(strict=True)
        portal = sha(program)
        if portal != PATCHED_DOCUMENTS_SHA256:
            raise ValueError('Select the reviewed private Documents portal')
        cmd += ['--ro-bind', str(program), '/usr/libexec/xdg-document-portal']
    bundles = []
    for index, src in enumerate(args.bundles):
        src = src.resolve(strict=True)
        cmd += ['--ro-bind', str(src), f'/app-{index}.flatpak']
        receipt = src.with_name('build.json').read_bytes()
        expected = json.loads(receipt)
        digest = sha(src)
        if expected['ref'] != REF or expected['bundleSha256'] != digest:
            raise ValueError(f'The package and its checked build receipt disagree at {src}')
        images = {name:expected['files']['bin/'+name] for name in (PROGRAM, PROGRAM+'-worker')}
        bundles.append(dict(sha256=digest, name=src.name, revision=expected['revision'], commit=expected['commit'], images=images))
        if args.mode == 'menu-repair':
            from menu_repair import verify_receipt
            bundles[-1].update(verify_receipt(receipt, args.receipt_sha256, src.stat().st_size))
            bundles[-1]['coldMenu'] = args.cold_menu
    observer = output/'observer.py'
    observer.write_bytes(Path(__file__).read_bytes())
    # Freeze this observation even if other QA work continues in the checkout.
    cmd.extend(['--ro-bind', str(observer), '/app/prototype/flatpak/gnome_trial.py'])
    sources = {}
    if args.mode in INSTALLED:
        cmd += ['--setenv', 'XDG_DATA_DIRS', '/tmp/home/.local/share/flatpak/exports/share:/usr/local/share:/usr/share']
        files = [HERE/INSTALLED[args.mode], HERE/'login_profiles.py', PROTO/'worker_flow.py']
        if args.mode == 'installed-tray':
            files += [QA/'gui/watcher.py', HERE/'login-guest/activation.py']
        if args.mode == 'installed-logs':
            files += [PROTO/'gnome_log_target.py', PROTO/'gnome_logs.py']
        if args.mode in ('notification', 'notification-repeat'):
            files += [PROTO/'gnome_failure_notification.py', PROTO/'gnome_notification_replacement.py',
                      PROTO/'missing_named_album.py', PROTO/'duplicate_album_titles.py']
        for source in files:
            helper = output/source.name
            helper.write_bytes(source.read_bytes())
            sources[source.name] = sha(helper)
            cmd += ['--ro-bind', str(helper), '/app/'+str(source.relative_to(QA))]
    if args.mode.startswith('login-') or args.mode in (*REPAIR_MODES, *WRITER_MODES, 'menu-repair'):
        if args.mode == 'menu-repair':
            names = ['menu_repair.py', 'menu_grid.js']
            cmd.extend(['--setenv', 'XDG_DATA_DIRS', '/tmp/home/.local/share/flatpak/exports/share:/usr/local/share:/usr/share'])
        else:
            names = ['login_profiles.py'] if args.mode.startswith('login-') else ['portal_writer.py']
        if args.mode in REPAIR_MODES:
            names.append('repair_portal.py')
        if args.check_portal_history:
            names.append('mapped_portal.py')
        for name in names:
            helper = output/name
            helper.write_bytes((HERE/name).read_bytes())
            sources[name] = sha(helper)
            cmd.extend(['--ro-bind',str(helper),'/app/prototype/flatpak/'+name])
    development = None
    if args.development_worker:
        worker = args.development_worker.resolve(strict=True)
        development = sha(worker)
        cmd += ['--ro-bind', str(worker), '/development-worker']
    if args.mode == 'writer-cleanup':
        for name in ('accepted_clock.py', 'upload_new_stop.py', 'worker_flow.py'):
            helper = output/name
            helper.write_bytes((PROTO/name).read_bytes())
            sources[name] = sha(helper)
            cmd.extend(['--ro-bind',str(helper),'/app/prototype/'+name])
    inputs = dict(runtime=pins, bundles=bundles, mode=args.mode, patchedDocuments=portal,
                  developmentWorker=development, expectStaleEdit=args.expect_stale_edit,
                  observer=sha(observer), helpers=sources, checkPortalUndo=args.check_portal_undo,
                  checkPortalHistory=args.check_portal_history, checkRollback=args.check_rollback,
                  interruptPortalSave=args.interrupt_portal_save, checkTrashRollback=args.check_trash_rollback)
    if args.logs_delay is not None:
        inputs['logsDelaySeconds'] = args.logs_delay
    write(output/'inputs.json', inputs)
    cmd += ['--unsetenv', 'DISPLAY', '--unsetenv', 'DBUS_SESSION_BUS_ADDRESS', '--dir', runtime,
            '--setenv', 'XDG_RUNTIME_DIR', runtime, '--setenv', 'FLATPAK_SYSTEM_DIR', str(SYSTEM),
            '--setenv', 'FLATPAK_USER_DIR', '/tmp/home/.local/share/flatpak',
            '--setenv', 'XDG_CURRENT_DESKTOP', 'GNOME', '--setenv', 'XDG_SESSION_TYPE', 'wayland',
            '--setenv', 'GSETTINGS_BACKEND', 'keyfile', '--setenv', 'HTTPS_PROXY', 'http://127.0.0.1:9',
            '--setenv', 'NO_PROXY', '127.0.0.1,localhost', '--chdir', '/tmp', '--', 'dbus-run-session', '--',
            '/usr/bin/python3', '-B', '/app/prototype/flatpak/gnome_trial.py', '--inside']
    server = nullcontext((None, None))
    if args.mode in TRANSFER_MODES:
        # The isolated server uses its own Docker network. Share network only for this case.
        cmd.insert(cmd.index('--die-with-parent'), '--share-net')
        server = disposable_server(low_memory=True)
    with server as (_, api), (output/'session.log').open('w') as log:
        if api:
            cmd.extend([urlsplit(api.url).hostname])
        timeout = 450 if args.check_rollback or args.mode == 'notification-repeat' else 260
        subprocess.run(cmd, check=True, timeout=timeout, stdout=log, stderr=subprocess.STDOUT)
    print(output/'result.json')


def install(index, previous=None):
    cmd = ['flatpak', '--user']
    if previous is None:
        command(['ostree', '--repo=/tmp/refs', 'init', '--mode=archive-z2'])
    command(['flatpak', 'build-import-bundle', '/tmp/refs', f'/app-{index}.flatpak'])
    if previous is None:
        command([*cmd, 'remote-add', '--no-gpg-verify', 'fixture', 'file:///tmp/refs'])
        command([*cmd, 'install', '--noninteractive', '--no-related', '--no-deps', 'fixture', REF])
    else:
        command([*cmd, 'update', '--noninteractive', '--no-related', '--no-deps', REF])
    return deployment(index, previous)


def deployment(index, previous):
    cmd = ['flatpak', '--user']
    commit = command([*cmd, 'info', '--show-commit', REF])
    assert re.fullmatch('[a-f0-9]{64}', commit) and commit != previous
    location = Path(command([*cmd, 'info', '--show-location', REF]))
    assert location == Path(os.environ['FLATPAK_USER_DIR'])/REF/commit
    images = {name:sha(location/'files/bin'/name) for name in (PROGRAM, PROGRAM+'-worker')}
    expected = json.loads((OUT/'inputs.json').read_bytes())['bundles'][index]
    assert commit == expected['commit'] and images == expected['images']
    return dict(commit=commit, revision=expected['revision'], images=images, location=str(location))


def grant_directory(media):
    from gi.repository import Gio, GLib
    interface = 'org.freedesktop.portal.Documents'
    obj = '/org/freedesktop/portal/documents'
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    def call(method, args=None):
        return bus.call_sync(interface, obj, interface, method, args, None, Gio.DBusCallFlags.NONE, 8000, None).unpack()
    raw, = call('GetMountPoint')
    mount = Path(os.fsdecode(bytes(raw).rstrip(b'\0')))
    assert mount == RUNTIME_DIR/'doc'
    handle = os.open(media, os.O_DIRECTORY|os.O_PATH|os.O_CLOEXEC)
    try:
        fds = Gio.UnixFDList.new()
        idx = fds.append(handle)
    finally:
        os.close(handle)
    reply, _ = bus.call_with_unix_fd_list_sync(interface, obj, interface, 'AddFull',
               GLib.Variant('(ahusas)', ([idx], 8, APP, ['read', 'write'])), None, Gio.DBusCallFlags.NONE, 8000, fds, None)
    (token,), _ = reply.unpack()
    path, apps = call('Info', GLib.Variant('(s)', (token,)))
    assert bytes(path).rstrip(b'\0') == os.fsencode(media) and set(apps[APP]) == {'read','write'}
    return mount/token/media.name


def files_at(portable):
    from first_profile_start import state
    active = portable/'active'
    return dict(yaml=sha(active/'config.yaml'), databaseInode=(active/'sync-state.db').stat().st_ino,
                rowsAndClocks=state(active/'sync-state.db'))


def verify_history(report):
    """Count original GETs as well as uploads even if the worker reuses the same row."""
    phases = report['phases']
    first = phases['initial-grant']
    requests = report['transfers']
    prior = first
    for phase, name in [('same-grant-control', 'before-edit.png'), ('changed-to-direct', 'after-edit.png'),
                        ('direct-reopened', 'after-reopen.png')]:
        current = phases[phase]
        extra = requests[prior['transferCount']:current['transferCount']]
        if len(extra) != 1 or extra[0]['method'] != 'POST' or extra[0]['name'] != name:
            raise AssertionError('Expected only the new photo during '+phase)
        row, = [r for r in current['rows'] if r['relative_path'] == name]
        if (extra[0]['id'] != row['asset_id'] or extra[0]['status'] != 201
                or extra[0]['sha256'] != current['files'][name]['sha256']):
            raise AssertionError('Unexpected new asset during '+phase)
        expected = [dict(r, source_path=row['source_path']) for r in prior['rows']]
        if current['rows'] != expected + [row]:
            raise AssertionError('An existing transfer changed during '+phase)
        prior = current
    if prior['transferCount'] != len(requests):
        raise AssertionError('Unexpected original request after restart')


def installed_worker(verb, draft=None):
    cmd = ['flatpak', 'run', '--user', '--command='+PROGRAM+'-worker', REF, verb]
    result = subprocess.run(cmd, input=json.dumps(draft) if draft is not None else '', text=True,
                            capture_output=True, timeout=30)
    if result.returncode:
        # The worker may handle a synthetic API credential during Save. Retain
        # only its public error, never its settings, stdout or request input.
        raise RuntimeError(f'{verb}: {result.stderr[-600:]}')
    return json.loads(result.stdout)


def app_process(name):
    for proc in Path('/proc').glob('[0-9]*'):
        try:
            if os.readlink(proc/'exe') == '/app/bin/'+name:
                return proc
        except (FileNotFoundError, PermissionError, ProcessLookupError):
            continue
    return None


def verify_parent(main, worker):
    # Reading every task's children races unrelated editor threads exiting.
    # Read the worker's own parent in the observer's PID namespace.
    parents = re.findall(rb'^PPid:[ \t]+([0-9]+)$', (worker/'status').read_bytes(), re.MULTILINE)
    if parents != [main.name.encode('ascii')]:
        raise RuntimeError('The installed editor does not own the watcher')


def bus_names():
    from gi.repository import Gio
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    names, = bus.call_sync('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus', 'ListNames',
                          None, None, Gio.DBusCallFlags.NONE, 3000, None).unpack()
    return [n for n in names if n.startswith(APP+'.Prototype.p')]


def control(name, roles, *, pattern=False, application=None):
    import gi
    from gnome_desktop import role_matches
    gi.require_version('Atspi', '2.0')
    from gi.repository import Atspi, GLib
    from session import wait_for
    def lookup():
        ctx = GLib.MainContext.default()
        while ctx.pending():
            ctx.iteration(False)
        queue = [Atspi.get_desktop(0)]
        try:
            for _ in range(600):
                if not queue:
                    break
                node = queue.pop(0)
                if node is None:
                    continue
                node.clear_cache()
                if application and node.get_role() == Atspi.Role.APPLICATION and node.app.bus_name != application:
                    continue
                matched = re.fullmatch(name, node.get_name() or '') if pattern else node.get_name() == name
                if matched and role_matches(node.get_role_name(), roles):
                    return node
                queue.extend(node.get_child_at_index(i) for i in range(min(70,node.get_child_count())))
        except GLib.Error:
            return None
    return wait_for(lookup, 15, f'Missing installed editor control {name}')

def desktop(start, build, wanted, profile, transfers, *, after_map=None):
    from session import checked_start, check_alive, wait_for
    log = OUT / (start+'-desktop.log')
    with ExitStack() as stack:
        child = checked_start(stack, ['flatpak', 'run', '--user', '--env=WAYLAND_DEBUG=client', REF], log)

        def ready():
            check_alive(child, log)
            main, worker = app_process(PROGRAM), app_process(PROGRAM+'-worker')
            if not main or not worker or b'watch' not in (worker/'cmdline').read_bytes().split(b'\0'):
                return None
            if 'xdg_toplevel' not in log.read_text(errors='replace'):
                return None
            return main, worker

        main, worker = wait_for(ready, 25, 'Installed editor and its watch process did not start')
        ids = [proc.name for proc in (main, worker)]
        refs = {n:sha(proc/'exe') for n, proc in zip((PROGRAM, PROGRAM+'-worker'), (main, worker))}
        assert refs == build['images']
        verify_parent(main, worker)
        metadata = (main/'root/.flatpak-info').read_text()
        assert 'app-commit='+build['commit'] in metadata and 'name='+APP in metadata
        assert (main/'root'/str(profile/'active/sync-state.db').lstrip('/')).samefile(profile/'active/sync-state.db')
        registered, = wait_for(bus_names, 8, 'The same-profile D-Bus service was not registered')
        if after_map is not None:
            after_map()
        wait_for(lambda: check_alive(child, log) or wanted(), 65, 'Expected committed state or transfer was not observed')
        if after_map is not None:
            _, current = wait_for(ready, 12, 'Missing watcher after the applied transfer')
            verify_parent(main, current)
            assert sha(current/'exe') == refs[PROGRAM+'-worker']
            ids[1] = current.name
        reopened_summary = None
        if start.endswith('restart'):
            reopened_summary = control(r'0 uploaded\s+·\s+0 downloaded\s+·\s+[1-9]\d* unchanged\s+·\s+0 pending\s+·\s+\d+ failed',
                                       ('label',), pattern=True).get_name()
        wait_for(lambda: re.search(r'xdg_toplevel[#@]\d+\.set_app_id\("([^"]+)"\)', log.read_text(errors='replace')),
                 8, 'The client did not set a Wayland app ID')
        labels = sorted(set(re.findall(r'xdg_toplevel[#@]\d+\.set_app_id\("([^"]+)"\)', log.read_text(errors='replace'))))
        expected_id = PROGRAM+'-prototype' if build['revision'] == LEGACY_WAYLAND_ID_REVISION else APP
        assert labels == [expected_id], labels
        monitor_log = OUT / (start+'-activation.log')
        monitor = checked_start(stack, ['stdbuf','-oL','dbus-monitor','--session',
                                "type='method_call',interface='org.freedesktop.Application',member='Activate'"], monitor_log)
        wait_for(lambda: check_alive(monitor, monitor_log) or 'NameAcquired' in monitor_log.read_text(), 5,
                 'The test bus monitor was not ready')
        previous_maps = log.read_text(errors='replace').count('set_app_id(')
        def action(name):
            return command(['gdbus','call','--session','--dest',registered,'--object-path','/io/github/voltkraft/ImmichFolderWatch/Prototype',
                            '--method','org.freedesktop.Application.ActivateAction',name,'[]','{}'])
        action('close')
        wait_for(lambda: re.search(r'xdg_toplevel[#@]\d+\.destroy\(', log.read_text(errors='replace')), 10,
                 'The original editor did not retire its native window')
        second = subprocess.run(['flatpak','run','--user',REF], capture_output=True, text=True, timeout=18)
        assert not second.returncode, second.stderr
        wait_for(lambda: 'member=Activate' in monitor_log.read_text() and 'ifw-profile' in monitor_log.read_text(),
                 8, 'The second ordinary start did not send Activate for the profile')
        assert [app_process(n).name for n in (PROGRAM, PROGRAM+'-worker')] == ids
        assert bus_names() == [registered]
        wait_for(lambda: log.read_text(errors='replace').count('set_app_id(') > previous_maps, 12,
                 'The second start did not reopen the hidden native editor')
        # Quit uses the public action exposed by the same editor to its tray.
        action('quit')
        assert child.wait(timeout=20) == 0
        wait_for(lambda: not bus_names() and not app_process(PROGRAM+'-worker'), 8, 'The editor did not retire')
        important = [line for line in log.read_text(errors='replace').splitlines()
                     if 'set_app_id(' in line or 'set_title(' in line or ('xdg_surface' in line and 'ack_configure(' in line)]
        assert any('set_title("Immich Folder Watch")' in line for line in important) and any('ack_configure(' in line for line in important)
        return dict(guiPid=ids[0], workerPid=ids[1], commit=build['commit'], images=refs, waylandAppId=labels,
                    windowProtocol=important[:18], secondLaunchExit=second.returncode, activatedExistingProfile=True,
                    busName=registered, exit=child.returncode, transfers=len(transfers), reopenedSummary=reopened_summary)


def media_identity(paths):
    return {path.name: (path.stat().st_ino, sha(path)) for path in paths}


def check_switch(report, index, profile, expected, originals, ready, transfers, *, prefix=''):
    target, previous = (report['first'], report['second']) if index == 0 else (report['second'], report['first'])
    phase = prefix + ('rollback' if index == 0 else 'reapply')
    count = len(transfers)
    files = media_identity(originals)
    # Only the backward step selects a commit explicitly. The ordinary update
    # must still resolve to the original candidate at the tip of the local remote.
    options = ['--commit='+target['commit']] if index == 0 else []
    command(['flatpak', '--user', 'update', '--noninteractive', '--no-deps', '--no-related', *options, REF])
    actual = deployment(index, previous['commit'])
    assert actual == target, f'Unexpected deployment after {phase}'
    assert files_at(profile) == expected and media_identity(originals) == files
    session = desktop(phase+'-restart', actual, ready, profile, transfers)
    report['sessions'].append(session)
    assert files_at(profile) == expected and media_identity(originals) == files
    assert len(transfers) == count, f'Repeated transfer after {phase}'
    report[phase] = dict(commit=actual['commit'], retained=expected, originals=files)


def mapping_status(profile):
    from contextlib import closing
    import sqlite3
    database = profile/'active/sync-state.db'
    with closing(sqlite3.connect(database.as_uri()+'?mode=ro', uri=True)) as db:
        return db.execute('SELECT rowid, relative_path, asset_id, status, tombstone_expires_at_utc '
                          'FROM sync_entries ORDER BY rowid').fetchall()


def check_tombstone(before, after, target):
    assert [r[:3] for r in after] == [r[:3] for r in before]
    changes = [(old, new) for old, new in zip(before, after) if old != new]
    assert len(changes) == 1
    old, new = changes[0]
    assert old[2] == target and old[3:] == (0, None)
    assert new[3] == 1 and new[4]
    return new


def verify_trash_reads(requests, target, original_digest, original_size, camera_size):
    # This watcher reopened an existing mapping. Before trashing it, the
    # worker checks that the original still matches the held local file.
    expected = dict(method='GET', id=target, sha256=original_digest, status=200)
    # A same-size file in the other upload folder requires a separate
    # comparison against the same asset before this mapping may be trashed.
    count = 2 if original_size == camera_size else 1
    assert requests == [expected] * count, 'Unexpected original reads for the live unlink'
    return dict(originalBytes=original_size, cameraBytes=camera_size, reads=requests)


def exercise_trash_rollback(report, api, auth, profile, media, camera, received, uploads, ready, transfers):
    # Reuse the private update fixture. The separate repair-portal trial
    # covers editing the path in the GUI. Here the installed worker saves it.
    assert report['grantFlockErrno'] in (errno.ENOSYS, errno.EOPNOTSUPP)
    count = len(transfers)
    prior = files_at(profile)
    draft = installed_worker('describe')
    assert len(draft['sources']) == 2 and draft['sources'][1]['mode'] == 'uploadAll'
    command(['flatpak', 'override', '--user', '--filesystem='+str(media), APP])
    assert command(['flatpak', '--user', 'info', '--file-access='+str(media), REF]) == 'read-write'
    draft['sources'][1]['path'] = str(media)
    draft['apiKey'] = auth['x-api-key']
    installed_worker('save', draft)
    assert installed_worker('describe')['sources'] == draft['sources']
    uploads[camera.name] = camera
    sessions, build = report['sessions'], report['second']
    sessions.append(desktop('repair-before-unlink', build, ready, profile, transfers))
    assert len(transfers) == count + 1
    post = transfers[-1]
    assert (post['name'], post['method'], post['result'], post['sha256']) == (camera.name, 'POST', 'created', sha(camera))
    repaired = files_at(profile)
    assert repaired['databaseInode'] == prior['databaseInode']
    assert set(prior['rowsAndClocks'][0]) < set(repaired['rowsAndClocks'][0])
    before = mapping_status(profile)
    assert len(before) == 5 and all(r[3:] == (0, None) for r in before)
    victim = uploads['during rollback.png']
    assert victim == profile.parent/'Private mirror'/'during rollback.png'
    target, = [r[2] for r in before if r[1] == victim.name]
    others = {r[1]: r[2] for r in before if r[2] != target}
    originals = [received, *(file for file in uploads.values() if file != victim)]
    identities = media_identity(originals)
    original_digest, = [t['sha256'] for t in transfers if t['method'] == 'POST' and t['id'] == target]
    assert sha(camera) != original_digest
    original_size = victim.stat().st_size
    before_unlink = len(transfers)

    def remove_fixture():
        control(r'0 uploaded\s+·\s+0 downloaded\s+·\s+5 unchanged\s+·\s+0 pending\s+·\s+0 failed',
                ('label',), pattern=True)
        assert not victim.is_symlink() and victim.is_file()
        assert sha(victim) == original_digest and len(transfers) == before_unlink
        victim.unlink()

    def deleted():
        return any(r[2] == target and r[3] == 1 and r[4] for r in mapping_status(profile))

    sessions.append(desktop('live-unlink', build, deleted, profile, transfers, after_map=remove_fixture))
    report['trashVerification'] = verify_trash_reads(
        transfers[before_unlink:], target, original_digest, original_size, camera.stat().st_size)
    after_unlink = len(transfers)
    after = mapping_status(profile)
    tombstone = check_tombstone(before, after, target)
    retained = files_at(profile)
    assert retained['yaml'] == repaired['yaml'] and retained['databaseInode'] == repaired['databaseInode']
    for index in (0, 1):
        assert api.call('GET', '/assets/'+target, headers=auth)['isTrashed']
        check_switch(report, index, profile, retained, originals, deleted, transfers, prefix='trash-')
        assert mapping_status(profile) == after and not victim.exists() and media_identity(originals) == identities
        assert sessions[-1]['reopenedSummary'].endswith('·  0 failed')
    assert len(transfers) == after_unlink
    assert api.call('GET', '/assets/'+target, headers=auth)['isTrashed']
    active = api.call('POST', '/search/metadata', {'page':1, 'size':100}, auth)['assets']
    assert not active.get('nextPage') and {asset['id'] for asset in active['items']} == set(others.values())
    for original in originals:
        data = api.call('GET', '/assets/'+others[original.name]+'/original', headers=auth, raw=True)
        assert data == original.read_bytes()
    report.update(repairedProfile=repaired, retainedTombstone=tombstone,
                  serverAssetIds=sorted(others.values()), finalProfile=retained)


def exercise_update(report, ip, grant, media, *, rollback=False, trash_rollback=False):
    from immich_server import Peer, PERMISSIONS, create_api_keys, png
    from gnome_named_mirror import observe_transfers, publish
    from first_profile_start import state
    api = Peer(ip)
    token, (key,) = create_api_keys(api, PERMISSIONS)
    auth = {'x-api-key':key}
    report['immichVersion'] = api.call('GET','/server/version',headers=auth)
    data = Path.home()/'.var/app'/APP/'data'
    profile = data/'immich-folder-watch-prototype'
    report['profile'] = str(profile)
    # Seed only the isolated app's data through its installed settings worker.
    # Each GUI launch below uses the ordinary package command with no arguments.
    profile_draft = installed_worker('describe')
    owned = data/'Private mirror'
    owned.mkdir()
    granted = media/'from granted camera.png'
    granted.write_bytes(png())
    grant_error = 0
    with (grant/granted.name).open('rb') as stream:
        try:
            fcntl.flock(stream, fcntl.LOCK_SH|fcntl.LOCK_NB)
        except OSError as error:
            grant_error = error.errno
    assert grant_error in (0, errno.ENOSYS, errno.EOPNOTSUPP)
    report['grantFlockErrno'] = grant_error
    report['documentsBinary'] = sha(Path('/usr/libexec/xdg-document-portal'))
    if json.loads((OUT/'inputs.json').read_bytes())['patchedDocuments']:
        assert grant_error == 0
    report['sessions'] = []
    album = api.call('POST','/albums',{'albumName':'Flatpak test mirror'},auth)
    sources = [dict(path=str(owned), mode='sync', albumName=album['albumName'], extensions=['.png']),
               dict(path=str(grant), mode='uploadAll',extensions=['.png'])]
    all_uploads = {}
    remote = Path('/tmp/from remote camera.png')
    remote.write_bytes(png())
    foreign = publish(api,token,album['id'],remote)
    received = owned/remote.name
    with observe_transfers(api) as (url, transfers, _):
        profile_draft.update(serverUrl=url, apiKey=key, allowInsecureHttp=True, batchIntervalSeconds=1, sources=sources)
        saved = installed_worker('save',profile_draft)
        assert saved.get('saved',True)
        def new_photo(name):
            photo=owned/name
            photo.write_bytes(png())
            all_uploads[name]=photo
        new_photo('before update.png')
        if not grant_error:
            all_uploads[granted.name]=granted
        def ready():
            if not received.is_file() or received.read_bytes()!=remote.read_bytes():
                return False
            rows,_ = state(profile/'active/sync-state.db')
            return {r[1] for r in rows} == {*all_uploads,remote.name}
        report['sessions'].append(desktop('old',report['first'],ready,profile,transfers))
        before=files_at(profile)
        report['beforeUpdate']=before
        if grant_error:
            msgs = [line for path in (profile/'active/activity').glob('*.log') for line in path.read_text().splitlines()
                    if granted.name in line and '[Error]' in line and 'shared file locks' in line]
            assert msgs and not any(t.get('name')==granted.name for t in transfers)
            report['grantRefusal'] = msgs[-1]
        previous_count=len(transfers)
        report['second']=install(1,report['first']['commit'])
        assert files_at(profile)==before
        new_photo('after update.png')
        report['sessions'].append(desktop('update',report['second'],ready,profile,transfers))
        after=files_at(profile)
        assert after['databaseInode']==before['databaseInode'] and after['yaml']==before['yaml']
        assert set(before['rowsAndClocks'][0]) < set(after['rowsAndClocks'][0])
        assert len(transfers) == previous_count+1 and transfers[-1].get('name')=='after update.png'
        last_count=len(transfers)
        report['sessions'].append(desktop('restart',report['second'],ready,profile,transfers))
        assert files_at(profile)==after and len(transfers)==last_count
        if rollback:
            originals = [received, *all_uploads.values()]
            check_switch(report, 0, profile, after, originals, ready, transfers)
            name = 'during rollback.png'
            new_photo(name)
            report['sessions'].append(desktop('rollback-write', report['first'], ready, profile, transfers))
            retained = files_at(profile)
            assert retained['databaseInode'] == after['databaseInode'] and retained['yaml'] == after['yaml']
            assert media_identity(originals) == report['rollback']['originals']
            previous_rows, previous_clock = after['rowsAndClocks']
            rows, clock = retained['rowsAndClocks']
            assert len(transfers) == last_count + 1 and transfers[-1].get('name') == name
            assert len(rows) == len(previous_rows) + 1 and set(previous_rows) < set(rows)
            added, = set(rows) - set(previous_rows)
            assert added[1:] == (name, transfers[-1]['id'], all_uploads[name].stat().st_size)
            assert len(clock) == len(previous_clock) == 1
            assert clock[0][0] == previous_clock[0][0] and clock[0][1] > previous_clock[0][1]
            check_switch(report, 1, profile, retained, [*originals, all_uploads[name]], ready, transfers)
            after = retained
        report['finalProfile']=after
        original_requests=[t for t in transfers if t['method']=='POST']
        assert len(original_requests)==len(all_uploads)
        assert {t['name'] for t in original_requests}==set(all_uploads)
        for t in original_requests:
            assert t['result']=='created' and t['sha256']==sha(all_uploads[t['name']])
            assert api.call('GET','/assets/'+t['id']+'/original',headers=auth,raw=True)==all_uploads[t['name']].read_bytes()
        assert [t['id'] for t in transfers if t['method']=='GET']==[foreign]
        ids={r[2] for r in after['rowsAndClocks'][0]}
        page=api.call('POST','/search/metadata',{'page':1,'size':100},auth)['assets']
        assert not page.get('nextPage') and {a['id'] for a in page['items']}==ids
        assert ids=={foreign,*(t['id'] for t in original_requests)}
        report['transfers']=transfers
        report['serverAssetIds']=sorted(ids)
        if trash_rollback:
            report['beforeRepairAssetIds'] = report.pop('serverAssetIds')
            exercise_trash_rollback(report, api, auth, profile, media, granted, received, all_uploads, ready, transfers)


def edit_direct_path(directory):
    """Add the literal granted path in the installed editor through its native editable text control."""
    import gi
    gi.require_version('Atspi', '2.0')
    from gi.repository import Atspi
    from session import wait_for
    def click(name):
        node = control(name, ('button','radio button','toggle button','check box','combo box'))
        assert Atspi.Action.do_action(node, 0), name

    click('Folders')
    click('Add folder')
    node = control('Local folder', ('text','entry'))
    assert Atspi.EditableText.set_text_contents(node, str(directory)), 'The editor refused its folder text action'
    wait_for(lambda: Atspi.Text.get_text(control('Local folder', ('text','entry')),0,-1)==str(directory),
             8, 'The path field did not retain the literal directory')
    click('Synchronization mode')
    click('Upload all files')
    click('Save and apply')
    control('Connection verified and configuration applied', ('label',))


def single_folder(report, ip):
    from first_profile_start import state
    from gnome_named_mirror import observe_transfers
    from immich_server import Peer, PERMISSIONS, create_api_keys, png
    from session import wait_for
    api = Peer(ip)
    _, (key,) = create_api_keys(api, PERMISSIONS)
    auth = {'x-api-key':key}
    report['immichVersion']=api.call('GET','/server/version',headers=auth)
    data = Path.home()/'.var/app'/APP/'data'
    profile = data/'immich-folder-watch-prototype'
    directory = Path.home()/'external-camera'
    other = Path.home()/'private-neighbor'
    report['profile']=str(profile)
    directory.mkdir()
    other.mkdir()
    hidden=other/'private.jpg'
    hidden.write_bytes(png())
    def file_access(path):
        return command(['flatpak','--user','info','--file-access='+str(path),REF])
    assert file_access(directory) == file_access(other) == 'hidden'
    command(['flatpak','override','--user','--filesystem='+str(directory),APP])
    assert file_access(directory) == 'read-write' and file_access(other) == 'hidden'
    command(['flatpak','run','--user','--command=sh',REF,'-ec','test -d "$1" && ! test -e "$2"','sh',str(directory),str(other)])
    report['explicitGrant'] = dict(path=str(directory), permission='read-write', neighboringFolder='hidden')
    seeded = installed_worker('describe')
    owned = data/'Empty start folder'
    owned.mkdir()
    with observe_transfers(api) as (url, transfers, _):
        seeded.update(serverUrl=url, apiKey=key, allowInsecureHttp=True, batchIntervalSeconds=1,
                      sources=[dict(path=str(owned), mode='uploadAll',extensions=['.png'])])
        installed_worker('save',seeded)
        original=directory/'explicitly allowed.png'
        original.write_bytes(png())
        def ready():
            rows,_ = state(profile/'active/sync-state.db')
            return len(rows)==1 and rows[0][1] == original.name
        first = desktop('direct-folder',report['first'],ready,profile,transfers, after_map=lambda: edit_direct_path(directory))
        saved = installed_worker('describe')['sources']
        assert [(s['path'],s['mode']) for s in saved] == [(str(owned),'uploadAll'),(str(directory),'uploadAll')]
        before=files_at(profile)
        again = desktop('direct-folder-restart',report['first'],ready,profile,transfers)
        assert files_at(profile) == before
        transfer, = transfers
        assert transfer['method']=='POST' and transfer['name']==original.name and transfer['result']=='created'
        assert api.call('GET','/assets/'+transfer['id']+'/original',headers=auth,raw=True)==original.read_bytes()
        page=api.call('POST','/search/metadata',{'page':1,'size':100},auth)['assets']
        assert [a['id'] for a in page['items']]==[transfer['id']] and not page.get('nextPage')
        assert hidden.exists() and file_access(other)=='hidden'
        report.update(sessions=[first,again],finalProfile=before,transfers=transfers,savedFolder=saved[-1]['path'])


def start_shell(stack, *, after_removal=False):
    """Wait for a new private compositor and its own Wayland socket."""
    from session import checked_start, check_alive, wait_for
    address = 'ifw-flatpak-removed' if after_removal else 'ifw-flatpak-wayland'
    os.environ['WAYLAND_DISPLAY'] = address
    command(['dbus-update-activation-environment', 'WAYLAND_DISPLAY', 'XDG_CURRENT_DESKTOP'])
    log = OUT/('gnome-shell-removed.log' if after_removal else 'gnome-shell.log')
    shell = checked_start(stack, ['gnome-shell','--wayland','--headless','--no-x11','--virtual-monitor=1024x768',
                                  '--wayland-display='+address], log)
    wait_for(lambda: check_alive(shell, log) or (RUNTIME_DIR/address).is_socket(),
             20, 'GNOME did not open its Wayland socket')
    wait_for(lambda: check_alive(shell, log) or 'GNOME Shell started at ' in log.read_text(errors='replace'),
             20, 'GNOME Shell did not complete startup')
    return shell


def inside(ip):
    # Synthetic passwd entry fixes getpwuid() for Flatpak. Neither the host
    # installation, its user data, nor its desktop bus is mounted.
    from session import stop
    from gi.repository import Gio
    from flatpak_fixture import LAUNCH_BUS, start_launch_bus
    pins = json.loads((OUT/'inputs.json').read_bytes())
    report = dict(passed=False, gnome=command(['gnome-shell','--version']), mode=pins['mode'])
    try:
        assert os.getuid() == desktop_uid(pins['mode']) and Path.home() == Path('/tmp/home') and not Path.home().exists()
        assert Path(os.environ['XDG_RUNTIME_DIR']) == RUNTIME_DIR
        assert not Path('/var/lib/flatpak').exists() and os.environ['FLATPAK_SYSTEM_DIR'] == str(SYSTEM)
        os.umask(0o077)
        Path.home().mkdir()
        RUNTIME_DIR.chmod(0o700)
        for pin in pins['runtime'].values():
            path = SYSTEM/pin['ref']/pin['commit']
            assert sha(path/'metadata') == pin['metadata']
            assert any(line.split()[4] == str(path) and 'ro' in line.split()[5].split(',')
                       for line in Path('/proc/self/mountinfo').read_text().splitlines())
            (path.parent/'active').symlink_to(path.name)
        command(['ostree', '--repo='+str(SYSTEM/'repo'), 'init', '--mode=bare-user-only'])
        with ExitStack() as stack:
            os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
            command(['gsettings', 'set', 'org.gnome.desktop.interface', 'toolkit-accessibility', 'true'])
            menu = pins['mode'] == 'menu-repair'
            installed = pins['mode'] in INSTALLED
            if installed:
                assert [name for _, name in socket.if_nameindex()] == ['lo']
                assert not pins['patchedDocuments'] and not pins['developmentWorker']
                report['first'] = install(0)
                command(['gsettings', 'set', 'org.gnome.desktop.notifications', 'show-banners', 'false'])
            cold = menu and pins['bundles'][0]['coldMenu']
            if menu:
                import menu_repair
                menu_repair.prepare(report, pins)
                report['menuObservation'] = 'fresh-shell' if cold else 'live-refresh'
                report['liveMenuRefreshVerified'] = False
                # Grid launches inherit the Shell's environment, including the
                # private system bus that flatpak run normally gets below.
                bus = Gio.bus_get_sync(Gio.BusType.SESSION)
                report['bus'] = start_launch_bus(stack,bus)
                os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = LAUNCH_BUS
                if cold:
                    assert not os.path.lexists(menu_repair.EXPORTED)
                    report['first'] = install(0)
            shell = start_shell(stack)
            bus = Gio.bus_get_sync(Gio.BusType.SESSION)
            if not menu:
                report['bus'] = start_launch_bus(stack,bus)
            os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = LAUNCH_BUS
            if installed or pins['mode'] in TRANSFER_MODES:
                command(['gdbus','call','--session','--dest','org.a11y.Bus','--object-path','/org/a11y/bus',
                         '--method','org.freedesktop.DBus.Properties.Set','org.a11y.Status','IsEnabled','<true>'])
            if installed:
                module = HERE/INSTALLED[pins['mode']]
                sys.path.insert(0, str(module.parent))
                driver = importlib.import_module(module.stem)
                if 'logsDelaySeconds' in pins:
                    assert pins['mode'] == 'installed-logs'
                    report['logsDelaySeconds'] = pins['logsDelaySeconds']
                driver.trial(report, shell, bus)
            else:
                direct = pins['mode'] in REPAIR_MODES or pins['checkTrashRollback']
                media = Path.home()/'Portal camera' if direct else Path('/tmp/isolated camera')
                media.mkdir()
                grant = grant_directory(media)
                report['directoryGrant'] = str(grant)
            if menu:
                grid = menu_repair.Grid(bus, shell.pid)
                if not cold:
                    report['beforeInstall'] = grid.absent()
            if pins['bundles'] and not cold and not installed:
                report['first'] = install(0)
            if menu:
                menu_repair.trial(report, ip, grid, pins['bundles'][0])
            if pins['mode'] in (*REPAIR_MODES, *WRITER_MODES):
                from portal_writer import compare, exercise
                report['writerExclusion'] = compare(grant, media, pins['patchedDocuments'])
                if pins['mode'] == 'writer-cleanup':
                    exercise(report, grant, media, pins)
            if pins['mode'] in ('login-control', 'login-profiles'):
                from login_profiles import trial
                trial(report, ip)
            if pins['mode'] == 'denied':
                p = subprocess.run(['flatpak','run','--user',REF], text=True, capture_output=True, timeout=20)
                report['firstLaunch'] = dict(exit=p.returncode, log=p.stderr.strip())
                assert p.returncode == 1 and p.stderr.strip() == 'Error: "org.freedesktop.DBus.Error.ServiceUnknown: org.freedesktop.DBus.Error.ServiceUnknown"', p.stderr
            if pins['mode'] == 'update':
                exercise_update(report, ip, grant, media, rollback=pins['checkRollback'],
                                trash_rollback=pins['checkTrashRollback'])
            if pins['mode'] in REPAIR_MODES:
                if pins['checkPortalHistory']:
                    from mapped_portal import trial
                else:
                    from repair_portal import trial
                trial(report, ip, grant, media)
            if pins['mode'] == 'single-folder':
                single_folder(report, ip)
            if pins['bundles']:
                command(['flatpak','--user','uninstall','--noninteractive',REF])
                assert not command(['flatpak','--user','list','--app','--columns=ref'])
                if menu:
                    if cold:
                        assert shell.poll() is None
                        stop(shell)
                        fresh = start_shell(stack, after_removal=True)
                        grid = menu_repair.Grid(bus, fresh.pid)
                    menu_repair.removed(report, grid)
                if pins['mode'] in ('update', 'single-folder', *REPAIR_MODES):
                    assert files_at(Path(report['profile'])) == report['finalProfile']
                    if 'retainedTombstone' in report:
                        assert report['retainedTombstone'] in mapping_status(Path(report['profile']))
                    report['retainedOnUninstall'] = True
        assert sha(Path(__file__)) == pins['observer']
        if pins['checkPortalHistory']:
            assert report['mappedPathRetained'], 'Existing transfer history changed during the portal path edit; see phases.'
            verify_history(report)
        report['passed'] = True
    except Exception as error:
        report['error'] = repr(error)
        raise
    finally:
        write(OUT/'result.json',report)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required for the private desktop trial')
    if sys.argv[1:2] == ['--inside']:
        inside(sys.argv[2] if len(sys.argv)>2 else None)
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--mode', choices=('preflight','denied','update','single-folder','menu-repair','login-control','login-profiles',*WRITER_MODES,*REPAIR_MODES,*INSTALLED), required=True,
                            help='Use single-folder for candidate startup. Only the historical bcd0876 control should exit with ServiceUnknown in denied mode.')
        parser.add_argument('--development-worker', type=Path, help='run a separate development worker in the private Flatpak for writer-cleanup only')
        parser.add_argument('--expect-stale-edit', action='store_true',
                            help='reproduce a missed edit with restored mtime after disabling cleanup')
        parser.add_argument('--check-rollback', action='store_true',
                            help='reopen the updated profile in the previous Flatpak, upload once and update again')
        parser.add_argument('--check-trash-rollback', action='store_true',
                            help='repeat the package switch after direct grant repair and one live synthetic unlink')
        parser.add_argument('--check-portal-undo', action='store_true', help='require native Mutter keyboard Undo during portal path correction')
        parser.add_argument('--check-portal-history', choices=('uploadAll', 'sync'),
                            help='compare existing transfers through a supported chooser grant and its direct folder')
        parser.add_argument('--interrupt-portal-save', action='store_true',
                            help='hold the database writer across the installed worker path change')
        parser.add_argument('--patched-documents', type=Path, help='bind the qualified flock-capable portal only inside the private desktop')
        parser.add_argument('--receipt-sha256', help='SHA-256 of the authenticated build.json for menu-repair')
        parser.add_argument('--cold-menu', action='store_true',
                            help='install before Shell startup and check removal in another fresh Shell')
        parser.add_argument('--logs-delay', type=int, choices=(0, 2),
                            help='trace portal replies and wait this many seconds before Open logs in installed-logs')
        parser.add_argument('--output', type=Path, required=True)
        parser.add_argument('bundles', nargs='*', type=Path)
        args = parser.parse_args()
        if (args.receipt_sha256 is not None) != (args.mode == 'menu-repair'):
            parser.error('Use --receipt-sha256 with --mode menu-repair')
        if args.cold_menu and args.mode != 'menu-repair':
            parser.error('Use --cold-menu only with --mode menu-repair')
        if args.logs_delay is not None and args.mode != 'installed-logs':
            parser.error('Use --logs-delay only with --mode installed-logs')
        if args.check_trash_rollback and (not args.check_rollback or args.patched_documents):
            parser.error('--check-trash-rollback requires --check-rollback and the stock portal')
        if args.check_rollback and args.mode != 'update':
            parser.error('--check-rollback requires --mode update')
        if args.check_portal_undo and args.mode != 'repair-portal':
            parser.error('--check-portal-undo requires --mode repair-portal')
        if args.check_portal_history and (args.mode != 'repair-portal' or not args.patched_documents or args.check_portal_undo):
            parser.error('--check-portal-history requires --mode repair-portal and the qualified --patched-documents')
        if args.interrupt_portal_save and not args.check_portal_history:
            parser.error('--interrupt-portal-save requires --check-portal-history')
        if args.mode in REPAIR_MODES and args.patched_documents and not args.check_portal_history:
            parser.error('This trial requires the stock Documents portal')
        if args.development_worker and args.mode != 'writer-cleanup':
            parser.error('--development-worker requires --mode writer-cleanup')
        if args.expect_stale_edit and (args.mode != 'writer-cleanup' or not args.patched_documents):
            parser.error('--expect-stale-edit requires writer-cleanup and the qualified --patched-documents')
        if args.mode in INSTALLED and args.patched_documents:
            parser.error('Installed desktop checks use the unmodified Documents portal')
        if len(args.bundles) != {**dict.fromkeys((*REPAIR_MODES,*WRITER_MODES,*INSTALLED,'menu-repair'),1),'preflight':0,'denied':1,'update':2, 'single-folder':1, 'login-control':1, 'login-profiles':2}[args.mode]:
            parser.error('Supply one control bundle, or the two successive bundles for an update')
        run(args)

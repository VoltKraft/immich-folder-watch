"""Keep a superseded interrupted copy, then confirm the current donor on private GNOME."""
import argparse
from contextlib import closing, ExitStack
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import threading

HERE = Path(__file__).resolve().parent
QA = HERE.parents[1]
sys.path[:0] = [str(HERE), str(HERE.parent)]
from gnome_ime import EDITOR, WORKER, NAMESPACES, digest, package, write
from changed_donor import check_history
from successor_worker import contents, flush_error
from successor_wal import TABLES, stopped_rows
from worker_flow import KEY, PHOTO


ROOT = Path('/qa')
EXE = Path('/app')/EDITOR
BINARY = Path('/app')/WORKER
TRACE = Path('/tmp/worker-calls')
HOME = Path('/tmp/home')
DONOR = HOME/'.var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch'
REGISTRY = HOME/'.local/share/immich-folder-watch-imports'
SCHEMA = 'f75665855238aabbfb63bcd38f82c0287afc0e3d4675ae58bbfbbc87fb01938b'
LAUNCHER = """#!/usr/bin/python3
import json, os, sys
with open('/tmp/worker-calls', 'a') as log:
    print(json.dumps([os.getppid(), sys.argv[1:]]), file=log)
worker = '/app/immich-folder-watch-worker'
os.execv(worker, [worker, *sys.argv[1:]])
"""


def isolated(args):
    sys.path.insert(0, str(QA/'performance'))
    from linux import namespace

    exe = args.exe.resolve(strict=True)
    if exe.name != EDITOR:
        raise ValueError('Use the ordinary Linux editor next to its worker.')
    names = (EDITOR, WORKER)
    pair = (dict(revision=None, files={f: digest(exe.parent/f) for f in names})
            if args.local else package(exe.parent))
    schema = QA.parents[1]/'rust/tests/fixtures/legacy/linux/sqlite/sensitive.sql'
    assert digest(schema) == SCHEMA
    inputs = dict(pair=pair, language=args.language, phase=args.phase, driverSha256=digest(Path(__file__)),
                  namespaces={key: os.readlink('/proc/self/ns/'+key) for key in NAMESPACES})
    args.output.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='ifw-changed-donor-') as name:
        work = Path(name)
        probe, launcher = work/'flush.so', work/'observe'
        subprocess.run(['cc', '-shared', '-fPIC', '-Wall', '-Wextra', '-Werror', '-o', probe, HERE/'import_flush.c'],
                       env=dict(os.environ, CCACHE_DISABLE='1'), check=True, timeout=30)
        launcher.write_text(LAUNCHER)
        launcher.chmod(0o700)
        inputs.update(flushSha256=digest(probe), launcherSha256=digest(launcher), schemaSha256=SCHEMA)
        for folder in (args.output, work):
            write(folder/'inputs.json', inputs)
        command = namespace(work, exe.parent, None, desktop_spike=True)
        command = command[:command.index('--chdir')]
        index = command.index('/app')
        command[index-2:index+1] = ['--dir', '/app', '--dir', '/observed']
        for source, target in [(exe, EXE), (exe.with_name(WORKER), BINARY), (exe, Path('/observed')/EDITOR),
                               (launcher, Path('/observed')/WORKER), (schema, '/donor.sql'),
                               (QA/'gui', '/gui-qa'), (HERE.parent, '/prototype'),
                               (Path('/etc/ssl/certs/ca-certificates.crt').resolve(strict=True), '/trust.pem')]:
            command += ['--ro-bind', str(source), str(target)]
        for key, value in dict(XDG_RUNTIME_DIR='/tmp/runtime', XDG_CURRENT_DESKTOP='GNOME',
                               XDG_SESSION_TYPE='wayland', WAYLAND_DISPLAY='ifw-import-test',
                               GSETTINGS_BACKEND='keyfile', GIO_USE_VFS='local', ATSPI_DBUS_IMPLEMENTATION='dbus-daemon',
                               SSL_CERT_FILE='/trust.pem', NO_PROXY='127.0.0.1', HTTPS_PROXY='http://127.0.0.1:9').items():
            command += ['--setenv', key, value]
        command += ['--unsetenv', 'DISPLAY', '--chdir', '/qa', '--', 'dbus-run-session', '--', 'python3', '-IB',
                    '/prototype/shipping-handover/gnome_changed_donor.py', '--session']
        try:
            with (work/'session.log').open('wb') as log:
                subprocess.run(command, check=True, timeout=190, stdout=log, stderr=subprocess.STDOUT)
        finally:
            for name in ('session.log', 'desktop.log', 'restart.log', 'shell.log', 'peer.log'):
                path = work/name
                if path.is_file() and not path.is_symlink() and KEY.encode() not in path.read_bytes():
                    shutil.copyfile(path, args.output/name)
        result = json.loads((work/'result.json').read_bytes())
        assert result['inputs'] == inputs
    assert not work.exists()
    write(args.output/'result.json', result)
    print('Passed changed donor on GNOME', args.language, args.phase, args.output)


def worker(*args, draft=None, inject=None):
    result = subprocess.run([BINARY, *args], env={**os.environ, **(inject or {})}, capture_output=True,
                            input=json.dumps(draft).encode() if draft else b'', timeout=30)
    assert result.returncode == int(bool(inject)), (args[0], result.returncode)
    if inject:
        assert not result.stdout and 'os error 5' in json.loads(result.stderr)['error']
        return
    return json.loads(result.stdout)


def offer():
    return worker('select-profile', '--offer-import')['importOffer']


def approve(proposal, verb):
    assert proposal['source'] == str(DONOR)
    return ['--profile', proposal['destination'], verb, str(DONOR), '--expect-offer', proposal['token']]


def interrupt(peer, inputs):
    media = Path('/tmp/photos')
    media.mkdir()
    photo = media/'original.jpg'
    photo.write_bytes(PHOTO)
    seed = Path('/tmp/seed')
    args = ('--profile', seed)
    DONOR.mkdir(parents=True)
    yaml, db = DONOR/'config.yaml', DONOR/'sync-state.db'

    def settings(attempts):
        draft = worker(*args, 'describe')
        draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', allowInsecureHttp=True,
                     apiKey=KEY, batchIntervalSeconds=1, maxBatchSize=1, maxAttempts=attempts,
                     localization=dict(draft['localization'], language=inputs['language']),
                     sources=[dict(path=str(media), mode='uploadAll', albumName='', extensions=['.jpg'])])
        saved = worker(*args, 'save', draft=draft)
        yaml.write_bytes((seed/'active/config.yaml').read_bytes())
        assert digest(yaml) == saved['revision']

    def advance(generation):
        # Run the fixture's short-lived SQLite writer outside the threaded GNOME driver.
        subprocess.run([sys.executable, '-IB', '-c',
                        'import sys;sys.path.insert(0,sys.argv[1]);from successor_wal import change_wal;'
                        'change_wal(sys.argv[2],int(sys.argv[3]))', HERE, db, str(generation)], check=True, timeout=20)

    settings(3)
    assert worker(*args, 'scan')['uploaded'] == 1 and peer.uploads == [PHOTO]
    real = stopped_rows(seed/'active/sync-state.db')
    with closing(sqlite3.connect(db)) as conn:
        conn.executescript(Path('/donor.sql').read_text())
        with conn:
            # The stock 2024 tombstone is due for deletion on the first scan.
            # Keep it live throughout this exact row comparison.
            assert conn.execute("UPDATE sync_entries SET tombstone_expires_at_utc="
                                "'2099-01-01T00:02:00.0000000+00:00' WHERE status=1").rowcount == 1
            for table in ('sync_entries', 'sync_account_status'):
                row, = real[table]
                conn.execute(f'INSERT INTO {table} VALUES ('+', '.join('?' for _ in row[1:])+')', row[1:])
        assert conn.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',)
    original = stopped_rows(db)
    main = digest(db)
    initial = inputs['phase'] in ('claim', 'witness')
    if initial:
        previous, middle = None, original
        witness = REGISTRY/('first-import-v1.json' if inputs['phase'] == 'witness' else 'installed-profile-v1.json')
    else:
        first = worker(*approve(offer(), 'import-legacy'))
        previous = Path(first['importedProfile']['destination'])
        assert stopped_rows(previous/'active/sync-state.db') == original
        settings(4)
        advance(1)
        middle = stopped_rows(db)
        assert all(original[t] != middle[t] for t in TABLES)
        fence = previous/'active/settings-transactions'
        link = REGISTRY/('successor-'+first['selection']+'.json')
        witness = fence if inputs['phase'] == 'retirement' else link
    proposal = offer()
    pending = Path(proposal['destination'])
    worker(*approve(proposal, 'import-legacy'), inject=flush_error(ROOT/'flush.so', witness.parent, witness))
    if initial:
        assert (REGISTRY/'first-import-v1.json').exists() == (inputs['phase'] == 'witness')
        record = json.loads((REGISTRY/'installed-profile-v1.json').read_bytes())
    else:
        assert fence.is_file() and link.exists() == (inputs['phase'] == 'registry')
        record = json.loads(fence.read_bytes())['successor']
    stage = pending.with_name(record['stagingName'])
    assert not pending.exists() and stopped_rows(stage/'active/sync-state.db') == middle
    saved = contents(stage)
    resume = offer()
    assert resume['resume'] and not resume.get('preserveOnly')
    settings(5)
    advance(2)
    latest = stopped_rows(db)
    assert digest(db) == main and all(middle[t] != latest[t] for t in TABLES)
    assert yaml.read_bytes() != (stage/'active/config.yaml').read_bytes()
    preserve = offer()
    assert preserve['resume'] and preserve['preserveOnly'] and preserve['destination'] == str(pending)
    assert preserve['token'] != resume['token']
    if initial:
        assert preserve['preserveFirst'] and 'previousDestination' not in preserve
    else:
        assert preserve['previousDestination'] == str(previous)
    assert contents(stage) == saved
    return previous, pending, stage, preserve, latest


def exercise(stack, inputs, peer):
    from guided_import import DesktopInput, visible
    from import_desktop import Atspi, control_in, holds_file, nodes, start_shell, watcher_pid
    from session import checked_start, german_editor_env, wait_for
    from gi.repository import Gio

    previous, pending, stage, preserve, latest = interrupt(peer, inputs)
    donor, retired, staged = contents(DONOR), contents(previous) if previous else None, contents(stage)
    stage_id = stage.stat().st_ino
    version = subprocess.check_output(['gnome-shell', '--version'], text=True).strip()
    Gio.Settings.new('org.gnome.shell').set_string('welcome-dialog-last-shown-version', version.split()[-1])
    Gio.Settings.new('org.gnome.desktop.interface').set_boolean('enable-animations', False)
    Gio.Settings.sync()
    start_shell(stack, ROOT, 'shell')
    wait_for(lambda: 'GNOME Shell started at ' in (ROOT/'shell.log').read_text(errors='replace'), 22, 'GNOME startup')
    seat = DesktopInput(stack)
    Atspi.set_timeout(1500, 2500)
    german = inputs['language'] == 'de'
    env = german_editor_env() if german else dict(os.environ, LC_ALL='C.UTF-8')
    keep = 'Kopie behalten und prüfen' if german else 'Keep copy and review'
    confirm = 'Aktualisiertes Profil übernehmen' if german else 'Import updated profile'
    log = ROOT/'desktop.log'
    before = peer.http_log.read_bytes()
    app = checked_start(stack, [Path('/observed')/EDITOR], log, env=env)

    def calls():
        return [args for parent, args in map(json.loads, TRACE.read_text().splitlines()) if parent == app.pid]

    def dialog(title, prior, destination, button):
        for item in (title, DONOR, prior, destination, button):
            if item is None:
                continue
            text = str(item)
            assert visible(app, log, text) == text
        forbidden = {'Continue without importing', 'Ohne Übernahme fortfahren', 'Finish import',
                     'Übernahme abschließen', keep if button == confirm else confirm}
        assert not any(item.get_name() in forbidden for item in nodes(app.pid))
        assert watcher_pid(app, BINARY) is None and not destination.exists()
        assert peer.http_log.read_bytes() == before and not any('watch' in args for args in calls())
        assert (not previous or contents(previous) == retired) and contents(DONOR) == donor

    dialog('Das .NET-Profil hat sich geändert' if german else 'The .NET profile has changed',
           previous, pending, keep)
    assert calls() == [['select-profile', '--offer-import']]
    assert contents(stage) == staged
    seat.press(app, log, keep)
    title = 'Aktualisiertes .NET-Profil übernehmen?' if german else 'Import the updated .NET profile?'
    visible(app, log, title)
    assert not stage.exists() and pending.stat().st_ino == stage_id
    marker = Path('active/settings-transactions')
    preserved = check_history(pending, staged, retired=False)[marker]
    link = REGISTRY/'installed-profile-v1.json'
    if previous:
        link = REGISTRY/('successor-' + digest(link) + '.json')
    else:
        assert (REGISTRY/'first-import-v1.json').read_bytes() == link.read_bytes()
    assert json.loads(preserved[2]) == dict(format='ifw-preserved-import-v1', selection=digest(link))
    fresh = offer()
    assert not fresh['resume'] and not fresh.get('preserveOnly') and fresh['previousDestination'] == str(pending)
    destination = Path(fresh['destination'])
    assert destination not in (previous, pending, stage)
    dialog(title, pending, destination, confirm)
    assert calls() == [['select-profile', '--offer-import'], approve(preserve, 'preserve-interrupted-import'),
                       ['select-profile', '--offer-import']]
    seat.press(app, log, confirm)
    starts = []
    for attempt in range(2):
        if attempt:
            log = ROOT/'restart.log'
            app = checked_start(stack, [EXE], log, env=env)
        label = ('0 hochgeladen  ·  0 heruntergeladen  ·  1 unverändert  ·  0 ausstehend  ·  0 fehlgeschlagen' if german
                 else '0 uploaded  ·  0 downloaded  ·  1 unchanged  ·  0 pending  ·  0 failed')
        scan = control_in(app, log, label, 'label').get_name()
        assert scan == label
        watcher = wait_for(lambda: watcher_pid(app, BINARY), 12, 'Missing watcher after confirmation')
        assert holds_file(watcher, destination/'active/sync-state.db')
        seat.press(app, log, 'Beenden' if german else 'Quit')
        assert app.wait(timeout=15) == 0 and not Path(f'/proc/{watcher}').exists()
        selected = worker('select-profile', '--background')
        assert selected['path'] == str(destination)
        if not attempt:
            commands = calls()
            assert commands[3] == approve(fresh, 'import-legacy')
            assert sum('import-legacy' in args for args in commands) == 1
            assert sum('preserve-interrupted-import' in args for args in commands) == 1
            watch, = [args for args in commands if 'watch' in args]
            assert watch[:5] == ['--profile', str(destination), '--expect-profile', selected['selection'], 'watch']
        assert (destination/'active/config.yaml').read_bytes() == (DONOR/'config.yaml').read_bytes()
        assert stopped_rows(destination/'active/sync-state.db') == latest
        assert (not previous or contents(previous) == retired) and contents(DONOR) == donor
        assert pending.stat().st_ino == stage_id
        assert check_history(pending, staged, retired=True)[marker] == preserved
        assert peer.uploads == [PHOTO] and Path('/tmp/photos/original.jpg').read_bytes() == PHOTO
        starts.append(dict(editorPid=app.pid, watcherPid=watcher, scan=scan, selection=selected['selection']))
    assert starts[0]['selection'] == starts[1]['selection']
    return dict(inputs=inputs, desktop=version, protocol='Wayland', preservedInode=stage_id, actions=[keep, confirm],
                watcherBeforeImport=False, preservedOriginal=True, preservedMarkerRetained=True, donorPreserved=True,
                preservedMarkerSha256=digest(pending/marker),
                latestYaml=digest(DONOR/'config.yaml'),
                latestRowsSha256=hashlib.sha256(json.dumps(latest, sort_keys=True, separators=(',', ':')).encode()).hexdigest(),
                latestRowsAndIdsMatched={table: len(latest[table]) for table in TABLES}, starts=starts, repeatedUploads=0)


def session():
    if not __debug__ or HERE != Path('/prototype/shipping-handover'):
        raise RuntimeError('Use the isolated GNOME launcher with Python assertions enabled.')
    inputs = json.loads((ROOT/'inputs.json').read_bytes())
    if (Path.home() != HOME or os.environ['XDG_RUNTIME_DIR'] != '/tmp/runtime' or 'DISPLAY' in os.environ
            or {name for _, name in socket.if_nameindex()} != {'lo'}
            or any(os.readlink('/proc/self/ns/'+k) == inputs['namespaces'][k] for k in NAMESPACES)
            or {p.name: digest(p) for p in (EXE, BINARY)} != inputs['pair']['files']
            or digest(Path('/observed')/EDITOR) != digest(EXE)
            or digest(Path('/observed')/WORKER) != inputs['launcherSha256']
            or digest(ROOT/'flush.so') != inputs['flushSha256'] or digest(Path('/donor.sql')) != SCHEMA):
        raise RuntimeError('Require the expected pair and private namespaces.')
    os.umask(0o077)
    HOME.mkdir()
    Path('/tmp/runtime').mkdir()
    for key in ('FLATPAK_SYSTEM_DIR', 'FLATPAK_CONFIG_DIR', 'FLATPAK_USER_DIR'):
        folder = Path('/tmp')/key.lower()
        folder.mkdir()
        os.environ[key] = str(folder)
    subprocess.run(['ostree', f"--repo={os.environ['FLATPAK_SYSTEM_DIR']}/repo", 'init', '--mode=bare-user-only'],
                   check=True, timeout=10)
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
    sys.path[:0] = ['/gui-qa', '/gui-qa/flatpak', '/driver']
    from gnome_desktop import DesktopPeer
    with ExitStack() as stack:
        peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), DesktopPeer))
        peer.uploads, peer.albums, peer.assignments = [], [], []
        peer.http_log, peer.vanish_after_checks = ROOT/'peer.log', 0
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        stack.callback(thread.join)
        stack.callback(peer.shutdown)
        report = exercise(stack, inputs, peer)
    write(ROOT/'result.json', report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--language', choices=('en', 'de'), default='en')
    parser.add_argument('--phase', choices=('claim', 'witness', 'retirement', 'registry'), default='retirement')
    parser.add_argument('--local', action='store_true', help='Development pair without a release receipt')
    parser.add_argument('--session', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.session:
        session()
    elif not args.exe or not args.output or not __debug__:
        parser.error('Use --exe and a new --output directory with assertions enabled.')
    else:
        isolated(args)

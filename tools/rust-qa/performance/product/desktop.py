"""Private half of compare.py. All profiles, displays and Flatpak state are disposable."""
from collections import Counter
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import time
from types import SimpleNamespace

sys.path[:0] = ['/apphost-fixture', '/app', '/driver', '/portal-fixture', '/fixture']
from gi.repository import Gio, GLib
from flatpak_fixture import LAUNCH_BUS, prepare_runtime, setup_command, start_launch_bus
from observe import quit_footer, window, witness
from observe_apphost import output, signed_deployment
from directory_reads import DirectoryReads
from run import APP, namespaces, require, save, sha
from session import Subject, action, check_alive, checked_start, clock, observe, wait_for
from worker_flow import KEY, Peer
from x11 import Display
import budget
import paint

OUT = Path('/qa')
HOME = Path('/tmp/home')
DATA = HOME/'.var/app'/APP
REF = f'app/{APP}/x86_64/master'
WATCH = OUT/'watcher.log'
NAME = 'immich-folder-watch'


def desktop(stack, pins, report):
    require(os.getuid() == 0 and Path.home() == HOME and not HOME.exists()
            and all(pins['outerNamespaces'][k] != v for k, v in namespaces().items())
            and not Path('/proc/net/route').read_text().splitlines()[1:], 'Expected a fresh isolated session')
    for path, digest in [('original.flatpak', pins['bundle']['sha256']), ('original.commitmeta', pins['signature']),
                         ('public-key.asc', pins['key']), ('candidate.flatpak', pins['candidate']['bundleSha256'])]:
        require(sha(Path('/')/path) == digest, 'Unexpected mounted input '+path)
    HOME.mkdir()
    if pins.get('probes'):
        paint.PROBES.mkdir()
        for name, digest in paint.LIBRARIES.items():
            path = paint.PROBES/name
            shutil.copyfile(Path('/probes')/name, path)
            require(sha(path) == digest == pins['probes']['receipt']['outputs'][name], 'Wrong private probe')
    runtime = Path('/run/user/0')
    runtime.chmod(0o700)
    prepare_runtime(pins['platform']['commit'], local_refresh=True)
    gl = Path('/tmp/private-flatpak-system')/pins['glRef']/pins['glCommit']
    require(sha(gl/'metadata') == pins['glMetadata'], 'Wrong GL extension')
    (gl.parent/'active').symlink_to(gl.name)
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
    os.environ['WAYLAND_DISPLAY'] = 'ifw-budget'
    report['gnome'] = output(['gnome-shell', '--version'])
    log = OUT/'shell.log'
    shell = checked_start(stack, ['gnome-shell', '--headless', '--wayland', '--no-x11',
                                  '--virtual-monitor=1440x1024', '--wayland-display=ifw-budget'], log)
    wait_for(lambda: check_alive(shell, log) or (runtime/'ifw-budget').is_socket(), 20, 'No private GNOME socket')
    wait_for(lambda: check_alive(shell, log) or 'GNOME Shell started at ' in log.read_text(errors='replace'),
             25, 'GNOME Shell startup failed')
    # One private rootful Xwayland surface provides the same XDamage and XRes
    # observations for Avalonia and Rust. No window manager inside that root.
    Path('/tmp/.X11-unix').mkdir(exist_ok=True)
    Path('/tmp/.X11-unix').chmod(0o1777)
    xlog = OUT/'xwayland.log'
    xserver = checked_start(stack, ['Xwayland', ':93', '-geometry', '1280x900', '-nolisten', 'tcp',
                                    '-ac', '-noreset'], xlog)
    os.environ['DISPLAY'] = ':93'

    def connect():
        check_alive(xserver, xlog)
        try:
            return Display()
        except OSError:
            return None

    display = wait_for(connect, 15, 'Private Xwayland did not open')
    stack.callback(display.close, display.display)
    report['display'] = dict(backend='Xwayland', shellPid=shell.pid, serverPid=xserver.pid,
                             damage=display.damage_version, geometry='1280x900')
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    report['launchBus'] = start_launch_bus(stack, bus)
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = LAUNCH_BUS
    watcher = checked_start(stack, ['/usr/bin/python3', '-B', '/watcher.py'], WATCH)
    wait_for(lambda: check_alive(watcher, WATCH) or 'WATCHER_READY' in WATCH.read_text(), 8, 'No tray watcher')
    peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), Peer))
    peer.uploads, peer.rejected_key_requests = [], 0
    thread = threading.Thread(target=peer.serve_forever)
    thread.start()
    stack.callback(thread.join)
    stack.callback(peer.shutdown)
    return SimpleNamespace(display=display, bus=bus, shell=shell, server=xserver, watcher=watcher, peer=peer)


def install(rust, pins, report):
    bundle = '/candidate.flatpak' if rust else '/original.flatpak'
    setup_command(['flatpak', '--user', 'install', '--noninteractive', '--no-deps', '--no-related', '--bundle', bundle])
    if not rust:
        return signed_deployment(REF, pins, report)
    location = Path(output(['flatpak', '--user', 'info', '--show-location', REF]))
    build = pins['candidate']
    require(location.name == build['commit'] == output(['flatpak', '--user', 'info', '--show-commit', REF]),
            'Unexpected installed Rust commit')
    for name, digest in build['files'].items():
        require(sha(location/'files'/name) == digest, 'Unexpected Rust package member '+name)
    return location/'files/bin'/NAME


def profile(rust, media, peer):
    require(not DATA.exists(), 'A product profile survived the preceding trial')
    endpoint = f'http://127.0.0.1:{peer.server_port}/api'
    if rust:
        def worker(verb, draft=None):
            cmd = ['flatpak', 'run', '--user', '--filesystem='+str(media),
                   '--command='+NAME+'-worker', REF, verb]
            row = subprocess.run(cmd, input=json.dumps(draft) if draft else '', text=True,
                                 capture_output=True, timeout=30, check=True)
            return json.loads(row.stdout)

        source = dict(path=str(media), mode='uploadNew', includeSubdirectories=True, extensions=['.jpg'])
        saved = worker('save', dict(worker('describe'), sources=[source], serverUrl=endpoint, apiKey=KEY,
                                     allowInsecureHttp=True, batchIntervalSeconds=1))
        require(saved['sources'][0]['includeSubdirectories'] and saved['sources'][0]['mode'] == 'uploadNew',
                'Unexpected saved source')
        return DATA/'data/immich-folder-watch-prototype/active/sync-state.db'
    directory = DATA/'config/immich-folder-watch'
    directory.mkdir(parents=True)
    (directory/'config.yaml').write_text(f'''immich:
  serverApiUrl: "{endpoint}"
  apiKey: "{KEY}"
  allowInsecureHttp: true
watch:
  batchIntervalSeconds: 1
  sources:
    - path: "{media}"
      syncMode: "uploadNew"
      includeSubdirectories: true
      deleteAfterUpload: false
      extensions: [".jpg"]
''')
    return directory/'sync-state.db'


class Product:
    # Reuse only the process-tree sampler. The original Subject launcher expects
    # a development protocol, and flatpak's outer process is not the editor.
    usage = Subject.usage
    frames = None
    max_processes = 0

    def __init__(self, stack, session, pins, report, image, rust, media, database, tag, instrument=False):
        self.session = session
        self.log = OUT/(tag+'.log')
        self.worker = None
        position = WATCH.stat().st_size
        command = ['flatpak', 'run', '--user', '--nosocket=wayland', '--filesystem='+str(media), REF]
        if instrument:
            require(pins.get('probes'), 'Missing render counter receipt')
            self.frames = paint.Frames(DATA/'cache')
            command = paint.command(command, rust)
        self.started = clock()
        env = dict(os.environ)
        env.pop('WAYLAND_DISPLAY', None)
        self.child = checked_start(stack, command, self.log, env=env)
        xid = wait_for(lambda: check_alive(self.child, self.log) or session.display.visible(), 45, 'No editor window')
        self.startup = (clock()-self.started)*1000
        observed = window(session.display, xid)
        proc = Path('/proc')/str(observed['xserverClientPid'])
        self.process = SimpleNamespace(pid=int(proc.name))
        require((proc/'exe').samefile(image) and sha(proc/'exe') == sha(image), 'Different running image')
        if rust:
            build = pins['candidate']
            metadata = (proc/'root/.flatpak-info').read_text().splitlines()
            require('app-commit='+build['commit'] in metadata and 'name='+APP in metadata,
                    'Rust X client belongs to another deployment')
            self.proof = dict(guiPid=int(proc.name), window=observed, commit=build['commit'])
        else:
            self.proof = witness(self.child, observed, pins, report, OUT, tag)
        if instrument:
            require((proc/'fd/9').samefile(self.frames.path), 'Render records belong to another process')
            name = 'libvulkan.so.1' if rust else 'AvaloniaFrameProbe.dll'
            probe = proc/'root'/str(paint.PROBES/name).lstrip('/')
            require(probe.samefile(paint.PROBES/name) and sha(probe) == paint.LIBRARIES[name],
                    'Unexpected mounted render observer')
            if rust:
                require(sha(proc/'root'/paint.LOADER.lstrip('/')) == paint.LOADER_SHA, 'Unexpected Platform Vulkan loader')
            self.proof.update(renderObserver=name, renderObserverSha256=sha(probe))
        wait_for(database.is_file, 20, 'Missing active database')
        for path in (media, database):
            require((proc/'root'/str(path).lstrip('/')).samefile(path), 'Wrong mounted media or profile')

        def registration():
            lines = WATCH.read_bytes()[position:].decode().splitlines()
            return next((s.split()[1] for s in lines if s.startswith('REGISTERED '+APP+'.')), None)

        self.name = wait_for(registration, 12, 'Missing tray registration')
        require(self.name.startswith(APP+'.Prototype.p') if rust else self.name == APP+'.Tray',
                'Unexpected tray owner')
        self.proof.update(sha256=sha(image), tray=self.name)
        if rust:
            def watcher():
                for task in (proc/'task').glob('*/children'):
                    try:
                        for pid in task.read_text().split():
                            path = Path('/proc')/pid
                            if b'watch' in (path/'cmdline').read_bytes().split(b'\0') and (
                                    path/'exe').samefile(image.with_name(NAME+'-worker')):
                                return path
                    except (FileNotFoundError, ProcessLookupError):
                        continue
            self.worker = wait_for(watcher, 20, 'Missing packaged watch process')
            self.proof.update(workerPid=int(self.worker.name), workerSha256=sha(self.worker/'exe'))

    def alive(self):
        check_alive(self.child, self.log)
        if self.worker and not self.worker.exists():
            raise RuntimeError('The original watcher exited')
        for proc in (self.session.shell, self.session.server, self.session.watcher):
            require(proc.poll() is None, 'A private GNOME service exited')

    def probe(self, callback):
        self.alive()
        return callback()

    def call(self, path, interface, method, parameters):
        self.session.bus.call_sync(self.name, path, interface, method, parameters, None,
                                   Gio.DBusCallFlags.NO_AUTO_START, 4000, None)

    def show(self):
        self.call('/StatusNotifierItem', 'org.kde.StatusNotifierItem', 'Activate', GLib.Variant('(ii)', (0, 0)))

    def quit(self):
        display = self.session.display
        if not display.visible():
            action(self, display, True)
        self.alive()
        xid = display.visible()
        require(window(display, xid)['xserverClientPid'] == self.process.pid, 'A different GUI reopened')
        if self.worker:
            self.call('/io/github/voltkraft/ImmichFolderWatch/Prototype', 'org.freedesktop.Application',
                      'ActivateAction', GLib.Variant('(sava{sv})', ('quit', [], {})))
        else:
            time.sleep(.4)
            quit_footer(display, xid)
        require(self.child.wait(timeout=25) == 0, 'Unclean editor exit')
        wait_for(lambda: not output(['flatpak', 'ps', '--columns=application']), 10, 'A product survived Quit')
        require(not display.visible(), 'Editor remained visible after Quit')


def idle(subject, display):
    time.sleep(3)
    if subject.frames:
        initial = subject.frames.read()
        require(initial > 0 and subject.frames.ready, 'Missing initial render or attachment')
    shown = observe(subject, display, budget.SECONDS, True)
    action(subject, display, False)
    time.sleep(3)
    hidden = observe(subject, display, budget.SECONDS, False)
    display.drain()
    if subject.frames:
        prior = subject.frames.read()
    action(subject, display, True)
    damage = wait_for(display.drain, 4, 'No XDamage on deliberate reopen')
    if subject.frames:
        fresh = wait_for(lambda: subject.frames.read()-prior, 4, 'Reopen produced no new render pass')
        # Keep timing, CPU, RSS and XDamage rates from the ordinary process only.
        return paint.measurement(shown, hidden, initial, fresh, damage)
    if subject.worker:
        require(subject.max_processes >= 2, 'The process-tree meter missed the worker')
    return dict(startup_ms=subject.startup, shown=shown, hidden=hidden,
                max_subject_processes=subject.max_processes, show_control_damage_rectangles=damage)


def scan(subject, display, reads):
    events = []
    until = clock()+90
    while clock() < until:
        counts = Counter(index for _, index in reads.events)
        if (len(counts) == budget.DIRECTORIES and min(counts.values()) >= 2
                and clock()-reads.events[-1][0] > .3):
            break
        # A single witnessed traversal can be useful evidence. It leaves the
        # scan limits open if a second traversal does not arrive.
        if len(counts) == budget.DIRECTORIES and clock()-reads.events[-1][0] > 4:
            break
        show = not bool(display.visible())
        before, after = action(subject, display, show)
        events.append((before, after, 'show' if show else 'close'))
        display.drain()
        time.sleep(budget.INTERVAL)
    return budget.scan_window(reads, events, subject.started)


def trials(session, pins, report, rust, image, empty, tree):
    rows = []
    name = 'rust' if rust else 'dotnet'
    for index in range(budget.TRIALS):
        trial = {}
        scans = []
        phases = [('idle', empty)] + [(f'scan-{i+1}', tree) for i in range(budget.SCAN_LAUNCHES)]
        if pins.get('probes'):
            phases.append(('paint', empty))
        for phase, media in phases:
            tag = f'{name}-{index+1}-{phase}'
            database = profile(rust, media, session.peer)
            with ExitStack() as stack:
                reads = DirectoryReads(stack, media)
                session.display.drain()
                subject = Product(stack, session, pins, report, image, rust, media, database, tag,
                                  instrument=phase == 'paint')
                wait_for(lambda: subject.probe(lambda: bool(reads.events)), 40, 'No directory access by watcher')
                if phase in ('idle', 'paint'):
                    row = idle(subject, session.display)
                else:
                    row = scan(subject, session.display, reads)
                subject.quit()
                if subject.frames:
                    row['totalPasses'] = subject.frames.read()
                    shutil.copyfile(subject.frames.path, OUT/(tag+'.frames'))
                require(not session.peer.uploads, 'uploadNew uploaded an existing file')
                row.update(identity=subject.proof, normalQuit=True)
                if phase.startswith('scan-'):
                    scans.append(row)
                else:
                    trial[phase] = row
                save(OUT/(tag+'.json'), row)
            DATA.rename(HOME/('retired-'+tag))
        trial['scan'] = budget.paired_scan(scans)
        rows.append(trial)
    save(OUT/(name+'.json'), rows)
    return rows


def smoke(session, pins, report, empty):
    observations = {}
    for rust in (False, True):
        image = install(rust, pins, report)
        name = 'rust' if rust else 'dotnet'
        database = profile(rust, empty, session.peer)
        with ExitStack() as stack:
            reads = DirectoryReads(stack, empty)
            client = Product(stack, session, pins, report, image, rust, empty, database, name,
                             instrument=bool(pins.get('probes')))
            wait_for(lambda: client.probe(lambda: bool(reads.events)), 40, 'No directory access by watcher')
            time.sleep(2)
            if client.frames:
                initial = client.frames.read()
                require(initial > 0 and client.frames.ready, 'No initial render or attachment')
            action(client, session.display, False)
            session.display.drain()
            if client.frames:
                previous = client.frames.read()
            action(client, session.display, True)
            wait_for(session.display.drain, 4, 'No XDamage on reopen')
            if client.frames:
                fresh = wait_for(lambda: client.frames.read()-previous, 4, 'No render on reopen')
                client.proof.update(initialPasses=initial, reopenPasses=fresh)
            client.quit()
            if client.frames:
                client.frames.read()
                shutil.copyfile(client.frames.path, OUT/(name+'.frames'))
            observations[name] = client.proof
        DATA.rename(HOME/('retired-'+name))
        setup_command(['flatpak', '--user', 'uninstall', '--noninteractive', REF])
    return observations


def main():
    os.umask(0o077)
    pins = json.loads((OUT/'inputs.json').read_bytes())
    report = dict(completed=False, namespaces=namespaces(), revision=pins['candidate']['revision'],
                  workload=dict(files=budget.DIRECTORIES*budget.PER_DIRECTORY, trials=budget.TRIALS,
                                seconds=budget.SECONDS, inputIntervalMs=budget.INTERVAL*1000,
                                scanLaunchesPerTrial=budget.SCAN_LAUNCHES,
                                storage='tmpfs', directoryObserver='fanotify FID', mode='recursive uploadNew', frameCounter=bool(pins.get('probes'))))
    with ExitStack() as stack:
        session = desktop(stack, pins, report)
        empty, tree = HOME/'empty', HOME/'inventory'
        (empty/'probe').mkdir(parents=True)
        if pins['smoke']:
            report.update(observations=smoke(session, pins, report, empty), status='smoke-only',
                          completed=True, workload=dict(files=0, measured=False))
            save(OUT/'result.json', report)
            return
        tree.mkdir()
        for index in range(budget.DIRECTORIES):
            folder = tree/f'd{index:04d}'
            folder.mkdir()
            for item in range(budget.PER_DIRECTORY):
                (folder/f'fixture-{index*budget.PER_DIRECTORY+item:06d}.jpg').touch(exist_ok=False)
        reference = install(False, pins, report)
        baseline = trials(session, pins, report, False, reference, empty, tree)
        frozen = OUT/'reference-budget.json'
        save(frozen, budget.freeze(baseline, sha(OUT/'dotnet.json')))
        report['budgetSha256'] = sha(frozen)
        save(OUT/'result.json', report)
        setup_command(['flatpak', '--user', 'uninstall', '--noninteractive', REF])
        candidate = install(True, pins, report)
        rows = trials(session, pins, report, True, candidate, empty, tree)
        require(sha(frozen) == report['budgetSha256'], 'Reference limits changed')
        fixed = json.loads(frozen.read_bytes())
        require(sha(OUT/'dotnet.json') == fixed['rawSha256'], 'Reference trials changed')
        report.update(budget.compare(fixed, rows))
        setup_command(['flatpak', '--user', 'uninstall', '--noninteractive', REF])
    report['completed'] = True
    save(OUT/'result.json', report)


if __name__ == '__main__':
    main()

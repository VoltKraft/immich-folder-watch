"""Exercise Job Notebook's settings, hidden job, SNI actions and restart on private GNOME Wayland."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time


TITLE = 'Job Notebook'
COMPLETION = 'Job completed: long batches (40 batches, sum of squares 22140)'
SERVICE_PREFIX = 'org.example.JobNotebook.p'
ITEM = '/StatusNotifierItem'
WATCHER = 'org.kde.StatusNotifierWatcher'
DBUS = 'org.freedesktop.DBus'
WORK = Path('/qa')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def isolated(executable, output, product):
    qa = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(qa / 'performance'))
    from linux import namespace

    output.mkdir(parents=True, mode=0o700, exist_ok=False)
    inputs = {'binarySha256': digest(executable), 'observerSha256': digest(Path(__file__)),
              'waylandObserverSha256': digest(qa / 'gui/wayland.py'),
              'namespaces': {key: os.readlink(f'/proc/self/ns/{key}') for key in ('ipc','mnt','net','pid','user')}}
    if product:
        inputs.update(productSha256=digest(product), productWorkerSha256=digest(product.with_name('immich-folder-watch-worker')))
    (output / 'inputs.json').write_text(json.dumps(inputs, indent=2)+'\n')
    with tempfile.TemporaryDirectory() as stage:
        # The namespace exposes the one native executable, installed system libraries
        # and the QA drivers. Runtime, network, home, bus and /proc are private.
        (Path(stage) / 'job-notebook').touch()
        command = namespace(output, Path(stage), None, desktop_spike=True)
        command = command[:command.index('--chdir')]
        if product:
            assert product.name == 'immich-folder-watch' and product.with_name('immich-folder-watch-worker').is_file()
            worker = product.with_name('immich-folder-watch-worker')
            command += ['--dir', '/control', '--ro-bind', str(product), '/control/' + product.name,
                        '--ro-bind', str(worker), '/control/' + worker.name]
        command += [
            '--ro-bind', str(executable), '/app/job-notebook',
            '--ro-bind', str(qa / 'gui'), '/gui-qa',
            '--ro-bind', str(Path(__file__).resolve()), '/gnome_trial.py',
            '--setenv', 'XDG_RUNTIME_DIR', '/tmp/runtime',
            '--unsetenv', 'DISPLAY',
            '--setenv', 'WAYLAND_DISPLAY', 'ifw-test',
            '--setenv', 'XDG_CURRENT_DESKTOP', 'GNOME',
            '--setenv', 'XDG_SESSION_TYPE', 'wayland',
            '--setenv', 'GSETTINGS_BACKEND', 'keyfile',
            '--setenv', 'GIO_USE_VFS', 'local',
            '--setenv', 'ATSPI_DBUS_IMPLEMENTATION', 'dbus-daemon',
            '--setenv', 'LC_ALL', 'C.UTF-8',
            '--chdir', '/qa', '--', 'dbus-run-session', '--', 'python3', '-B', '/gnome_trial.py', '--session',
        ]
        with (output / 'session.log').open('w') as log:
            subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=180)
    report = json.loads((output / 'result.json').read_bytes())
    assert inputs['binarySha256'] == report['binarySha256']
    if product:
        assert all(inputs[key] == report['coexistence'][key] for key in ('productSha256','productWorkerSha256'))
    return report


def trial():
    sys.path[:0] = ['/gui-qa', '/driver']
    from desktop_input import Atspi, Gio, GLib, nodes, tap
    from session import checked_start, check_alive, stop, wait_for
    from wayland import WaylandObserver
    from wayland_input import prepare_shell

    exe = Path('/app/job-notebook')
    outer = json.loads((WORK/'inputs.json').read_bytes())
    private = {key: os.readlink(f'/proc/self/ns/{key}') for key in outer['namespaces']}
    assert all(value != outer['namespaces'][key] for key, value in private.items())
    parent = WORK / 'profiles'
    parent.mkdir(mode=0o700)
    directory = parent / 'job-notebook'
    activity = directory / 'activity.log'
    settings = directory / 'settings.txt'
    log_text = lambda: activity.read_text() if activity.exists() else ''
    for variable in ['XDG_RUNTIME_DIR', 'HOME']:
        Path(os.environ[variable]).mkdir(mode=0o700)
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
    subprocess.run(['dbus-update-activation-environment', 'DBUS_SYSTEM_BUS_ADDRESS'], check=True)
    prepare_shell(None, False, False, None)
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)

    def call(name, path, interface, method, params=None):
        return bus.call_sync(name, path, interface, method, params, None, Gio.DBusCallFlags.NONE, 3000, None).unpack()

    def daemon(method, value):
        return call(DBUS, '/org/freedesktop/DBus', DBUS, method, GLib.Variant('(s)', (value,)))[0]

    def names(app):
        try:
            return [(node.get_role_name(), node.get_name(), node) for node in nodes(app.pid)]
        except GLib.Error:
            return []

    def control(app, label, role):
        def find():
            assert app.poll() is None
            return next((node for r, text, node in names(app) if r == role and text == label), None)
        return wait_for(find, 15, f'Missing {role} {label}')

    def click(app, label):
        assert Atspi.Action.do_action(control(app, label, 'button'), 0), label

    def snapshot(display, name):
        target = WORK / (name + '.png')
        time.sleep(.25)
        def image():
            check_alive(display.consumer, display.capture_log)
            for path in sorted(display.frames.glob('*.png'), reverse=True):
                try:
                    frame = path.read_bytes()
                except FileNotFoundError:
                    continue
                if frame.endswith(b'IEND\xaeB`\x82'):
                    return frame
        target.write_bytes(wait_for(image, 6, 'No complete GNOME screen frame'))
        return digest(target)

    def start_watcher(stack, n):
        file = WORK / f'watcher-{n}.log'
        watcher = checked_start(stack, ['python3', '-B', '/gui-qa/watcher.py'], file)
        wait_for(lambda: check_alive(watcher, file) or 'WATCHER_READY' in file.read_text(), 6, 'SNI watcher startup')
        assert daemon('GetConnectionUnixProcessID', WATCHER) == watcher.pid
        return watcher, file

    def registration_for(app, log, prefix):
        def registration():
            assert app.poll() is None
            for line in log.read_text().splitlines():
                parts = line.split()
                if len(parts) != 3 or parts[0] != 'REGISTERED' or not parts[1].startswith(prefix):
                    continue
                try:
                    owner = daemon('GetNameOwner', parts[1])
                    if owner == parts[2] and daemon('GetConnectionUnixProcessID', owner) == app.pid:
                        return parts[1], owner
                except GLib.Error:
                    continue
        return wait_for(registration, 12, 'Private tray registration for the running PID')

    def item_for(app, log):
        service, owner = registration_for(app, log, SERVICE_PREFIX)
        properties, = call(service, ITEM, 'org.freedesktop.DBus.Properties', 'GetAll',
                           GLib.Variant('(s)', ('org.kde.StatusNotifierItem',)))
        assert (properties['Title'], properties['Id']) == (TITLE, 'job-notebook')
        menu = properties['Menu']
        revision, layout = call(service, menu, 'com.canonical.dbusmenu', 'GetLayout',
                                GLib.Variant('(iias)', (0, 1, ['label'])))
        entries = {item[1]['label']: item[0] for item in layout[2]}
        assert set(entries) == {'Open', 'Quit'} and len(set(entries.values())) == 2

        def invoke(label):
            call(service, menu, 'com.canonical.dbusmenu', 'Event', GLib.Variant('(isvu)',
                 (entries[label], 'clicked', GLib.Variant('s', ''), 0)))
        return invoke, dict(pid=app.pid, service=service, owner=owner, path=menu, entries=entries, revision=revision)

    captures = {}
    class Screen(WaylandObserver):
        def capture(self, stack, gio, glib):
            policy_log = WORK / 'wireplumber.log'
            policy = checked_start(stack, ['wireplumber'], policy_log)
            def policy_ready():
                check_alive(policy, policy_log)
                return 'WirePlumber' in subprocess.check_output(['pw-cli', 'ls', 'Client'], text=True, timeout=3)
            wait_for(policy_ready, 8, 'No private PipeWire policy')
            # Use one linked RemoteDesktop/ScreenCast session for both native input and its monitor.
            self.call(self.session, self.service + '.Session', 'Stop')
            self.session, = self.call('/org/gnome/Mutter/RemoteDesktop', self.service, 'CreateSession')
            remote_id, = call(self.service, self.session, 'org.freedesktop.DBus.Properties', 'Get',
                              glib.Variant('(ss)', (self.service + '.Session', 'SessionId')))
            service = 'org.gnome.Mutter.ScreenCast'
            config = 'org.gnome.Mutter.DisplayConfig'
            state = call(config, '/org/gnome/Mutter/DisplayConfig', config, 'GetCurrentState')
            monitor = state[1][0][0][0]
            cap, = call(service, '/org/gnome/Mutter/ScreenCast', service, 'CreateSession',
                        glib.Variant('(a{sv})', ({'remote-desktop-session-id': glib.Variant('s', remote_id)},)))
            self.stream, = call(service, cap, service + '.Session', 'RecordMonitor',
                                glib.Variant('(sa{sv})', (monitor, {'cursor-mode':glib.Variant('u', 1)})))
            ids = []
            sub = bus.signal_subscribe(service, service + '.Stream', 'PipeWireStreamAdded', self.stream, None,
                                       gio.DBusSignalFlags.NONE, lambda *event: ids.append(event[5].unpack()[0]))
            stack.callback(bus.signal_unsubscribe, sub)
            self.call(self.session, self.service + '.Session', 'Start')
            def announced():
                context = glib.MainContext.default()
                while context.pending():
                    context.iteration(False)
                return ids
            self.capture_node, = wait_for(announced, 8, 'No PipeWire stream for the linked monitor')
            def serial():
                listing = json.loads(subprocess.check_output(['pw-dump'],timeout=4))
                return next((n['info']['props']['object.serial'] for n in listing
                             if n['id'] == self.capture_node and n['type'] == 'PipeWire:Interface:Node' and
                             n['info']['props'].get('node.name') == 'gnome-shell'), None)
            number = wait_for(serial, 6, 'Missing GNOME video stream')
            self.frames = Path('/tmp/frames')
            self.frames.mkdir()
            self.capture_log = WORK / 'capture.log'
            self.consumer = checked_start(stack, ['gst-launch-1.0', '-q', 'pipewiresrc', f'target-object={number}',
                                                '!', 'videoconvert', '!', 'pngenc', '!', 'multifilesink', 'max-files=2',
                                                'location=/tmp/frames/frame-%07d.png'], self.capture_log)
            wait_for(lambda: check_alive(self.consumer, self.capture_log) or any(self.frames.glob('*.png')), 8,
                     'PipeWire did not deliver the private GNOME monitor')

    with ExitStack() as stack:
        # Mutter sees the real Wayland buffers and keyboard focus of the synthetic desktop.
        display = Screen(stack, capture=True, shell=True, window_title=TITLE)
        subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.a11y.Bus', '--object-path', '/org/a11y/bus',
                        '--method', 'org.freedesktop.DBus.Properties.Set', 'org.a11y.Status', 'IsEnabled', '<true>'], check=True)
        watcher, watcher_log = start_watcher(stack, 1)

        def start(name, *args):
            log = WORK / (name + '.log')
            app = checked_start(stack, [str(exe), '--profile', str(parent), *args], log)
            assert Path(f'/proc/{app.pid}/exe').samefile(exe)
            return app

        app = start('initial')
        action, first_item = item_for(app, watcher_log)
        control(app, 'Saved setting: short batches', 'label')
        wait_for(display.poll, 10, 'First native Wayland buffer')
        check = control(app, 'Use long batches', 'check box')
        assert not check.get_state_set().contains(Atspi.StateType.CHECKED)
        # Leave GNOME's startup overview before using the actual virtual keyboard.
        for _ in range(4):
            overview, = call('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties', 'Get',
                             GLib.Variant('(ss)', ('org.gnome.Shell', 'OverviewActive')))
            if not overview:
                break
            tap(display, 0xff1b)
            time.sleep(.35)
        display.focus_for_input()
        captures['initial'] = snapshot(display, 'initial')
        assert Atspi.Action.do_action(check, 0)
        wait_for(lambda: control(app, 'Use long batches', 'check box').get_state_set().contains(Atspi.StateType.CHECKED),
                 6, 'The accessible checkbox action did not select long batches')
        click(app, 'Save settings')
        control(app, 'Saved setting: long batches', 'label')
        assert settings.read_bytes() == b'long batches\n'
        settings_sha = digest(settings)
        captures['saved'] = snapshot(display, 'saved')
        click(app, 'Run background job')
        wait_for(lambda: 'Job started: long batches' in log_text(), 3, 'Job did not start')
        click(app, 'Hide window')
        wait_for(lambda: not display.poll(), 6, 'The job window remained mapped')
        assert app.poll() is None and 'Job completed:' not in log_text()
        hidden_events = len(display.events)
        wait_for(lambda: COMPLETION in log_text(), 20, 'Hidden job did not finish with its expected result')
        assert not display.poll() and len(display.events) == hidden_events and app.poll() is None
        captures['hidden'] = snapshot(display, 'hidden')
        action('Open')
        wait_for(display.poll, 12, 'Tray did not remap Job Notebook')
        control(app, 'Saved setting: long batches', 'label')
        control(app, COMPLETION, 'label')

        stop(watcher)
        watcher2, watcher_log = start_watcher(stack, 2)
        action, replacement = item_for(app, watcher_log)
        assert replacement['owner'] == first_item['owner']
        click(app, 'Hide window')
        wait_for(lambda: not display.poll(), 6, 'The replacement host saw a visible application')
        action('Quit')
        assert app.wait(timeout=12) == 0
        assert 'Application stopped' in log_text()
        original_log = activity.read_bytes()
        log_inode = activity.stat().st_ino

        reopened = start('restart', '--background')
        restart_action, restart_item = item_for(reopened, watcher_log)
        assert restart_item['service'] == first_item['service'] and restart_item['owner'] != first_item['owner']
        assert not display.poll()
        secondary = start('foreground-activation')
        assert secondary.wait(timeout=10) == 0
        wait_for(display.poll, 10, 'Foreground launch did not reopen the hidden process')
        control(reopened, 'Saved setting: long batches', 'label')
        assert control(reopened, 'Use long batches', 'check box').get_state_set().contains(Atspi.StateType.CHECKED)
        assert daemon('GetConnectionUnixProcessID', restart_item['owner']) == reopened.pid
        captures['restarted'] = snapshot(display, 'restarted')
        product = Path('/control/immich-folder-watch')
        coexistence = None
        if product.is_file():
            click(reopened, 'Hide window')
            wait_for(lambda: not display.poll(), 6, 'The notebook still had a visible window')
            path = WORK / 'separate-product-profile'
            control_app = checked_start(stack, [str(product), '--profile', str(path)], WORK / 'product.log')
            product_service, product_owner = registration_for(control_app, watcher_log,
                'io.github.voltkraft.ImmichFolderWatch.Prototype.')
            control(control_app, 'Quit', 'button')
            assert Path(f'/proc/{control_app.pid}/exe').samefile(product)
            assert product_owner != restart_item['owner'] and product_service != restart_item['service']
            previous_opens = log_text().count('Window opened')
            activate = start('activate-beside-product')
            assert activate.wait(timeout=10) == 0
            wait_for(lambda: log_text().count('Window opened') == previous_opens + 1, 10,
                     'Secondary launch did not reopen the notebook beside the running product')
            control(reopened, 'Saved setting: long batches', 'label')
            assert daemon('GetConnectionUnixProcessID', product_owner) == control_app.pid
            # Wayland object IDs are local to each client. With two editors
            # running, use the notebook's own log and process-scoped controls.
            previous = log_text()
            click(reopened, 'Run background job')
            wait_for(lambda: 'Job started: long batches' in log_text()[len(previous):], 5,
                     'The restarted notebook did not start a second job')
            click(reopened, 'Hide window')
            wait_for(lambda: 'Window hidden' in log_text()[len(previous):], 5,
                     'The restarted notebook did not hide')
            assert COMPLETION not in log_text()[len(previous):]
            control(control_app, 'Quit', 'button')
            wait_for(lambda: COMPLETION in log_text()[len(previous):], 20,
                     'Job did not finish beside the product')
            assert log_text().startswith(previous)
            job = log_text()[len(previous):]
            assert job.count('Job started:') == job.count('Window hidden') == job.count('Job completed:') == 1
            assert 'Window opened' not in job
            assert control_app.poll() is None and daemon('GetNameOwner', product_service) == product_owner
            assert reopened.poll() is None and daemon('GetNameOwner', restart_item['service']) == restart_item['owner']
            restart_action('Open')
            control(reopened, COMPLETION, 'label')
            control(reopened, 'Saved setting: long batches', 'label')
        restart_action('Quit')
        assert reopened.wait(timeout=12) == 0 and not daemon('NameHasOwner', restart_item['service'])
        if product.is_file():
            assert control_app.poll() is None and daemon('GetNameOwner', product_service) == product_owner
            control(control_app, 'Quit', 'button')
            click(control_app, 'Quit')
            assert control_app.wait(timeout=15) == 0 and not daemon('NameHasOwner', product_service)
            coexistence = dict(productPid=control_app.pid, productService=product_service, productOwner=product_owner,
                               productSha256=digest(product), productWorkerSha256=digest(product.with_name('immich-folder-watch-worker')),
                               notebookSecondaryPid=activate.pid, notebookPid=reopened.pid, productSurvivedNotebookQuit=True,
                               hiddenJob=job.splitlines())
        assert activity.stat().st_ino == log_inode and activity.read_bytes().startswith(original_log)
        assert digest(settings) == settings_sha
        timeline = log_text().splitlines()
        assert sum('Job completed:' in line for line in timeline) == (2 if coexistence else 1)
        assert sum('Application stopped' in line for line in timeline) == 2
        report = dict(architecture=platform.machine(), gnome=subprocess.check_output(['gnome-shell','--version'], text=True).strip(),
                      protocol='Wayland', trayHost='Private StatusNotifierWatcher protocol peer, no panel extension',
                      primary=first_item, watcherReplacement=replacement, watcherPids=[watcher.pid, watcher2.pid],
                      restart=restart_item, foregroundActivationPid=secondary.pid, hiddenJobCompleted=True,
                      windowEvents=display.events, settingControl='AT-SPI checkbox action', settingsSha256=settings_sha,
                      logSha256=digest(activity), activity=timeline, screenshots=captures, binarySha256=digest(exe),
                      coexistence=coexistence, namespaces=private)
    assert report['architecture'] == 'x86_64'
    (WORK / 'result.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--product', type=Path, help='ordinary product editor with its sibling worker for a coexistence check')
    parser.add_argument('--session', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.session:
        trial()
    elif args.exe and args.output:
        print(json.dumps(isolated(args.exe.resolve(), args.output.resolve(), args.product.resolve() if args.product else None), indent=2))
    else:
        parser.error('specify --exe and a new --output directory')

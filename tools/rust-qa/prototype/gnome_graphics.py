"""Observe private software Vulkan queue failures in the ordinary GNOME editor."""
import argparse
from contextlib import ExitStack
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import threading
import time


ROOT = Path('/qa')
OBSERVER = '23464be87e739c7e3cb7cedf47d066164e587e4450fce7b7eac990d1cc09b0f3'
PAIRED_OBSERVER = 'aa519480912311106c97418edb8d7bc60a146b653f1f7c1b3fe2536856853e0b'
LOADER_OBSERVER = '155c65d9ad8f11084cac10883edcd60a9636201f48ce20e887fcc8570cf462bb'
PAIRED_LOADER_OBSERVER = 'ec0abdd2f72e15a28fa5bd04602e325a113b69224ca4a178d05746d0c56266c7'


def observers(second_loss):
    if second_loss:
        return (PAIRED_OBSERVER, PAIRED_LOADER_OBSERVER)
    return (OBSERVER, LOADER_OBSERVER)


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def replaced(events):
    """Mutter can acknowledge the old unmap after mapping the replacement."""
    if len(events) != 3 or events[0]['event'] != 'map':
        return False
    old = events[0]['surface']
    return (any(e['event'] == 'unmap' and e['surface'] == old for e in events[1:])
            and any(e['event'] == 'map' and e['surface'] != old for e in events[1:]))


def paired_signals(log):
    idle = 'GRAPHICS_DRIVER_QUEUE_IDLE result=0 '
    lost = 'GRAPHICS_DRIVER_SIGNAL vkQueueSubmit returned VK_ERROR_DEVICE_LOST after VK_SUCCESS'
    return [line.startswith(idle) for line in log.splitlines() if line.startswith(idle) or line == lost] == [True, False]*2


def isolated(exe, observer, out, control, import_loss=None, outage=False, second_loss=False):
    qa = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(qa / 'performance'))
    from linux import namespace
    assert exe.name == 'immich-folder-watch' and sha(observer) in observers(second_loss)
    worker = exe.with_name('immich-folder-watch-worker')
    out.mkdir(mode=0o700, parents=True)
    spec = dict(control=control, importLoss=import_loss, outage=outage, secondLoss=second_loss,
                desktop=sha(exe), worker=sha(worker), observer=sha(observer),
                namespaces={key: os.readlink('/proc/self/ns/'+key) for key in ('user', 'pid', 'net', 'mnt', 'ipc')})
    (out/'inputs.json').write_text(json.dumps(spec, indent=2))
    command = namespace(out, exe.parent, None, desktop_spike=True)
    if outage:
        # Only the disposable editor sees this removable manifest. The shell
        # retains the original read-only system ICD throughout.
        index = command.index('--chdir')
        icd = command[command.index('VK_DRIVER_FILES') + 1]
        command[index:index] = ['--tmpfs', '/usr/share/vulkan/icd.d', '--ro-bind', icd, icd,
                                '--symlink', '/tmp/editor-icd.json', '/usr/share/vulkan/icd.d/lvp_icd.outage.json']
    roots = next(Path(p).resolve() for p in (ssl.get_default_verify_paths().cafile, '/etc/ssl/cert.pem',
                 '/etc/ssl/certs/ca-certificates.crt') if p and Path(p).is_file())
    command = command[:command.index('--chdir')] + [
        '--ro-bind', str(qa/'gui'), '/gui-qa', '--ro-bind', str(qa/'prototype'), '/prototype',
        '--ro-bind', str(observer), '/probe/libvulkan.so.1', '--ro-bind', str(roots), '/trust.pem',
        '--dir', '/tmp/empty-certs', '--setenv', 'SSL_CERT_FILE', '/trust.pem', '--setenv', 'SSL_CERT_DIR', '/tmp/empty-certs',
        '--unsetenv', 'DISPLAY', '--setenv', 'XDG_RUNTIME_DIR', '/tmp/runtime', '--setenv', 'WAYLAND_DISPLAY', 'ifw-test',
        '--setenv', 'XDG_CURRENT_DESKTOP', 'GNOME', '--setenv', 'XDG_SESSION_TYPE', 'wayland',
        '--setenv', 'GIO_USE_VFS', 'local', '--setenv', 'GSETTINGS_BACKEND', 'keyfile',
        '--setenv', 'ATSPI_DBUS_IMPLEMENTATION', 'dbus-daemon', '--chdir', '/qa',
        '--', 'python3', '-B', '/prototype/gnome_graphics.py', '--session']
    with (out/'session.log').open('w') as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
    print((out/'result.json').read_text())


def trial(stack):
    sys.path[:0] = ['/gui-qa', '/driver']
    from session import checked_start, stop, wait_for
    from wayland import WaylandObserver
    from wayland_input import prepare_shell
    from desktop_input import Atspi, GLib, nodes
    from gnome_desktop import desktop_worker_pids
    from worker_flow import KEY, PHOTO, Peer
    spec = json.loads((ROOT/'inputs.json').read_bytes())
    assert all(v != os.readlink('/proc/self/ns/'+k) for k, v in spec['namespaces'].items())
    assert {name for _, name in socket.if_nameindex()} == {'lo'} and not Path('/dev/dri').exists()
    assert os.environ['DBUS_SESSION_BUS_ADDRESS'] == 'unix:path=/tmp/session-bus'
    assert os.environ['VK_DRIVER_FILES'].startswith('/usr/share/vulkan/icd.d/lvp_icd.')
    assert sha(Path('/probe/libvulkan.so.1')) == spec['observer'] in observers(spec['secondLoss'])
    for path in ('/tmp/runtime', '/tmp/home', '/tmp/media'):
        Path(path).mkdir(mode=0o700)
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
    checked_start(stack, ['dbus-daemon', '--session', '--nofork', '--nopidfile', '--address=unix:path=/tmp/session-bus'],
                  ROOT/'dbus.log')
    wait_for(lambda: Path('/tmp/session-bus').is_socket(), 5, 'private bus')
    prepare_shell(None, False, False, None)
    display = WaylandObserver(stack, shell=True, window_title='Immich Folder Watch')
    wait_for(lambda: 'GNOME Shell started at ' in display.log.read_text(errors='replace'), 20, 'GNOME startup')
    display.bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties',
                          'Set', GLib.Variant('(ssv)', ('org.gnome.Shell', 'OverviewActive', GLib.Variant('b', False))),
                          None, display.flags, 3000, None)
    subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.a11y.Bus', '--object-path', '/org/a11y/bus',
                    '--method', 'org.freedesktop.DBus.Properties.Set', 'org.a11y.Status', 'IsEnabled', '<true>'], check=True)
    peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), Peer))
    peer.uploads, peer.rejected_key_requests = [], 0
    thread = threading.Thread(target=peer.serve_forever, daemon=True)
    thread.start()
    stack.callback(thread.join)
    stack.callback(peer.shutdown)
    worker = Path('/app/immich-folder-watch-worker')
    desktop = Path('/app/immich-folder-watch')
    assert sha(worker) == spec['worker'] and sha(desktop) == spec['desktop']
    args = ['--profile', '/tmp/profile']
    draft = json.loads(subprocess.check_output([worker, *args, 'describe']))
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY, allowInsecureHttp=True,
                 batchIntervalSeconds=1, localization=dict(draft['localization'], language='en'),
                 sources=[dict(path='/tmp/media', mode='uploadAll', albumName='', extensions=['.jpg'])])
    subprocess.run([worker, *args, 'save'], input=json.dumps(draft).encode(), stdout=subprocess.DEVNULL, check=True)
    if spec['importLoss']:
        import gnome_graphics_import as migration
        desktop, offer, original = migration.prepare(desktop, worker)
        assert sha(desktop) == spec['desktop']
        args = []
    events = ROOT/'frames'
    handle = stack.enter_context(events.open('xb'))
    env = dict(os.environ, LD_LIBRARY_PATH='/probe', IFW_QA_RENDER_FD=str(handle.fileno()),
               IFW_QA_GRAPHICS='paired-loss' if spec['secondLoss'] else 'driver-loss')
    if spec['outage']:
        manifest = Path('/tmp/editor-icd.json')
        original = Path(os.environ['VK_DRIVER_FILES']).read_bytes()
        with manifest.open('xb') as f:
            f.write(original)
        env.update(VK_DRIVER_FILES='/usr/share/vulkan/icd.d/lvp_icd.outage.json', VK_LOADER_DEBUG='error')
    log = ROOT/'editor.log'
    stream = stack.enter_context(log.open('wb'))
    app = subprocess.Popen([desktop, *args], env=env, stdout=stream, stderr=subprocess.STDOUT, pass_fds=(handle.fileno(),))
    stack.callback(stop, app)

    def control(label, entry=False):
        try:
            return next((n for n in nodes(app.pid) if n.get_name() == label and
                         (not entry or n.get_role_name() in ('entry', 'text'))), None)
        except GLib.Error:
            return None

    def watcher():
        if app.poll() is not None:
            return None
        group = list(desktop_worker_pids(app.pid, (b'watch',)))
        if len(group) == 1 and Path(f'/proc/{group[0]}/exe').samefile(worker):
            return group[0]

    if spec['importLoss']:
        return migration.check(spec['importLoss'], app, worker, display, events, log,
                               control, watcher, peer, offer, original)

    wait_for(lambda: display.poll() and events.read_bytes().count(b'F') >= 2 and control('Stop watching'),
             35, 'Editor did not present a watching window')
    before = wait_for(watcher, 10, 'watcher')
    display.focus_for_input()
    assert Atspi.Action.do_action(control('Folders'), 0)

    def focused_text():
        field = control('Immich album', True)
        if field and field.get_state_set().contains(Atspi.StateType.FOCUSED):
            return Atspi.Text.get_text(field, 0, -1)

    def key(value):
        display.key(value, True)
        display.key(value, False)

    field = wait_for(lambda: control('Immich album', True), 10, 'album editor')
    try:
        Atspi.Component.grab_focus(field)
    except GLib.Error:
        pass
    time.sleep(.25)
    for _ in range(25):
        if focused_text() is not None:
            break
        key(0xff09)
        time.sleep(.15)
    assert focused_text() == ''
    key(ord('x'))
    wait_for(lambda: focused_text() == 'x' and control('Unsaved changes'), 6, 'draft before event')
    config = Path('/tmp/profile/active/config.yaml')
    saved = sha(config)
    report = dict(control=spec['control'], editorPid=app.pid, watcherPid=before,
                  firstFrames=events.read_bytes().count(b'F'))
    try:
        marker = ROOT/'fault-on-next-submit'
        if spec['outage']:
            manifest.unlink()
        if not spec['control']:
            marker.touch(exist_ok=False)
        key(0xffe1)  # Shift leaves the draft and keyboard focus untouched.
        wait_for(lambda: not marker.exists(), 8, 'The next queue submit did not run')
        time.sleep(1)
        report['queueFinished'] = 'GRAPHICS_DRIVER_QUEUE_IDLE result=0 ' in log.read_text()
        report['lost'] = 'GRAPHICS_DRIVER_SIGNAL vkQueueSubmit returned VK_ERROR_DEVICE_LOST' in log.read_text()
        assert report['lost'] == report['queueFinished'] == (not spec['control'])
        after = events.read_bytes().count(b'F')
        Path('/tmp/media/after.jpg').write_bytes(PHOTO)
        wait_for(lambda: peer.uploads or app.poll() is not None, 25, 'No transfer after the graphics event')
        report.update(exitAfterEvent=app.poll(), watcherAfter=watcher(), uploads=len(peer.uploads))
        assert app.poll() is None and report['watcherAfter'] == before and peer.uploads == [PHOTO]
        if spec['outage']:
            def activate():
                subprocess.run([desktop, *args], check=True, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=12)

            def attempts():
                return log.read_text().count('lvp_icd.outage.json')

            report['automaticFailureMessages'] = wait_for(attempts, 8, 'No automatic attempt during outage')
            assert not display.poll()
            failed = []
            for _ in range(2):
                last = attempts()
                activate()
                wait_for(lambda: attempts() > last or app.poll() is not None, 10, 'Missing activation attempt')
                time.sleep(.5)
                failed.append(attempts() - last)
                report.update(failedReopens=failed, watcherWhileUnavailable=watcher())
                assert watcher() == before and not display.poll() and failed[-1] > 0
            with manifest.open('xb') as f:
                f.write(original)
            activate()
        wait_for(lambda: display.poll() and events.read_bytes().count(b'F') > after and control('Quit'),
                 15, 'No new presented window with Quit after upload')
        report.update(events=display.events, presentedAfterUpload=events.read_bytes().count(b'F')-after)
        if not spec['control']:
            assert replaced(display.events)
            assert control('The graphics device was lost. The editor reopened with your changes.')
        wait_for(lambda: focused_text() == 'x' and control('Unsaved changes'), 5, 'draft and focus after event')
        key(ord('y'))
        wait_for(lambda: focused_text() in ('xy', 'yx'), 5, 'keyboard input after event')
        report.update(draftRetained=True, keyboardInput=True)
        if spec['secondLoss']:
            # A second incident must follow a healthy, editable surface. Never
            # arm it during the automatic replacement of the first surface.
            started = time.monotonic()
            first = events.read_bytes().count(b'F')
            time.sleep(6)
            key(ord('z'))
            wait_for(lambda: sorted(focused_text() or '') == list('xyz')
                     and events.read_bytes().count(b'F') >= first + 2, 8, 'Recovery between incidents')
            draft_text = focused_text()
            assert watcher() == before and peer.uploads == [PHOTO] and display.poll()
            active, = display.mapped
            segment = len(display.events)
            frames = events.read_bytes().count(b'F')
            report.update(healthySeconds=time.monotonic()-started, healthyFrames=frames-first)
            second = ROOT/'fault-on-second-submit'
            second.touch(exist_ok=False)
            key(0xffe1)
            wait_for(lambda: not second.exists() and paired_signals(log.read_text()), 8, 'Second idle queue and loss')
            report.update(twoLosses=True)

            def reopened():
                assert app.poll() is None
                return (display.poll() and replaced([dict(event='map', surface=active), *display.events[segment:]])
                        and events.read_bytes().count(b'F') > frames and control('Quit'))

            try:
                wait_for(reopened, 10, 'No automatic replacement after second loss')
                report['secondAutomatic'] = True
            except TimeoutError:
                # The last Wayland buffer can remain mapped until winit pumps
                # the event loop again. Record it separately from fresh frames.
                stopped = events.read_bytes().count(b'F')
                report.update(secondAutomatic=False, watcherBeforeActivation=watcher(),
                              mappedBeforeActivation=display.poll(), framesBeforeActivation=stopped)
                assert watcher() == before and not any(e['event'] == 'map' for e in display.events[segment:])
                time.sleep(.5)
                assert events.read_bytes().count(b'F') == stopped
                subprocess.run([desktop, *args], check=True, timeout=10)
                wait_for(reopened, 10, 'Explicit activation after second loss')
                report['manualActivation'] = True
            wait_for(lambda: focused_text() == draft_text and control('Unsaved changes'), 6, 'Second retained draft')
            key(ord('k'))
            wait_for(lambda: sorted(focused_text() or '') == list('kxyz'), 6, 'Input after second loss')
            assert watcher() == before and peer.uploads == [PHOTO] and sha(config) == saved
            report.update(secondInput=True, watcherAfterSecond=watcher())
        assert Atspi.Action.do_action(control('Quit'), 0)
        discard = wait_for(lambda: control('Discard and quit'), 8, 'discard uncommitted album')
        assert Atspi.Action.do_action(discard, 0)
        report['quitExit'] = app.wait(timeout=15)
        assert report['quitExit'] == 0 and not Path(f'/proc/{before}').exists() and sha(config) == saved
        if spec['secondLoss']:
            assert report['secondAutomatic'], 'Second loss required an explicit activation'
        report['passed'] = True
    finally:
        report.update(exit=app.poll(), frames=events.read_bytes().count(b'F'))
        (ROOT/'result.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    if sys.argv[1:] == ['--session']:
        with ExitStack() as stack:
            trial(stack)
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('exe', type=Path)
        parser.add_argument('observer', type=Path)
        parser.add_argument('output', type=Path)
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument('--control', action='store_true')
        mode.add_argument('--outage', action='store_true', help='Keep the software driver unavailable for two explicit opens.')
        mode.add_argument('--second-loss', action='store_true',
                          help='Use graphics/paired_submit.py to test two separate losses with a healthy edit in between.')
        mode.add_argument('--import-loss', choices=('complete', 'quit'),
                          help='Lose the device during a confirmed import, then continue or request Quit.')
        args = parser.parse_args()
        isolated(args.exe.resolve(), args.observer.resolve(), args.output.resolve(), args.control,
                 args.import_loss, args.outage, args.second_loss)

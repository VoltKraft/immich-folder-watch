"""Refuse the editor's first Vulkan device on a private software-only GNOME desktop."""
import argparse
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import select
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time

from gnome_ime import EDITOR, WORKER, NAMESPACES, digest, package, write


HERE = Path(__file__).resolve().parent
QA = HERE.parent
ROOT = Path('/qa')
DRIVER = QA/'performance/present.rs'
OLD = {
    EDITOR: 'd17bd573cee09f93eca1e91c6f84932575939091ef812caad38b5dbc49585f2a',
    WORKER: 'cf786657590f7a57fd92153aed735379e4eccc9c005ca4ae857673b1dc18d50e',
}
PROBE = Path('/probe/libvulkan.so.1')


def observer(work):
    """Build only a private presentation observer with a vkCreateDevice boundary."""
    source = work/'source'
    source.mkdir(mode=0o700)
    out = work/'observer'
    out.mkdir(mode=0o700)
    driver = DRIVER.read_text()
    site = '    let actual = unsafe { resolve(instance, name) };'
    assert digest(DRIVER) == '5243874126ffc274aa4c9f5ee1fce6f7079e036e95f347e2bff1d9cce2b3649b'
    assert driver.count(site) == 1
    driver = driver.replace(site, site + '''
    if let Some(proxy) = unsafe { first::resolve_create(instance, *resolve, name, actual) } {
        return proxy;
    }''')
    (source/'driver.rs').write_text(driver+'\nmod first;\n')
    shutil.copyfile(HERE/'gnome_first_device.rs', source/'first.rs')
    toolchain = QA.parents[1]/'artifacts/rust/toolchain'
    cmd = ['bwrap', '--unshare-all', '--die-with-parent', '--new-session', '--clearenv',
           '--dev', '/dev', '--proc', '/proc', '--tmpfs', '/tmp', '--dir', '/home-qa',
           '--ro-bind', '/usr', '/usr', '--ro-bind', str(toolchain), '/toolchain',
           '--ro-bind', str(source), '/source', '--bind', str(out), '/out',
           '--setenv', 'PATH', '/toolchain/bin:/usr/bin', '--setenv', 'HOME', '/home-qa']
    for name in ('/lib', '/lib64', '/bin', '/etc/ld.so.cache', '/etc/alternatives'):
        if Path(name).is_symlink():
            cmd.extend(('--symlink', os.readlink(name), name))
        elif Path(name).exists():
            cmd.extend(('--ro-bind', name, name))
    subprocess.run([*cmd, '--chdir', '/source', '--', '/toolchain/bin/rustc', '--edition', '2024',
                    '--crate-type', 'cdylib', '-O', '-D', 'warnings', '-Clink-arg=-Wl,-z,nodelete',
                    '-Clink-arg=-Wl,-soname,libvulkan.so.1', 'driver.rs', '-o', '/out/libvulkan.so.1'],
                   check=True, timeout=60)
    return out/'libvulkan.so.1'


def verify(mode, events, status):
    if mode in ('expect-no-retry', 'unavailable'):
        attempts = 1 if mode == 'expect-no-retry' else 2
        if events != b'CX' * attempts or status != 1:
            raise ValueError(f'Expected exit 1 after exactly {attempts} refused devices')
        return
    prefix = {'baseline': b'CS', 'retry': b'CXCS'}[mode]
    if status != 0 or not re.fullmatch(prefix + b'RF{2,}', events):
        raise ValueError('Expected exactly one successful llvmpipe device, presentations and clean Quit')


def isolated(exe, output, mode, local):
    from worker_flow import KEY
    sys.path.insert(0, str(QA/'performance'))
    from linux import namespace

    assert exe.name == EDITOR and not (local and mode == 'expect-no-retry')
    inputs = (dict(revision=None, files={f: digest(exe.parent/f) for f in (EDITOR, WORKER)})
              if local else package(exe.parent))
    if mode == 'expect-no-retry' and inputs['files'] != OLD:
        raise ValueError('Use the original 25221fec pair for the negative control')
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='ifw-device-') as name:
        work = Path(name)
        probe = observer(work)
        inputs.update(mode=mode, driverSha256=digest(Path(__file__)), observerSha256=digest(probe),
                      presentationSourceSha256=digest(work/'source/driver.rs'),
                      firstSourceSha256=digest(work/'source/first.rs'),
                      namespaces={k: os.readlink('/proc/self/ns/'+k) for k in NAMESPACES})
        write(output/'inputs.json', inputs)
        write(work/'inputs.json', inputs)
        cmd = namespace(work, exe.parent, None, desktop_spike=True)
        cmd = cmd[:cmd.index('--chdir')]
        app = cmd.index('/app')
        cmd[app-2:app+1] = ['--dir', '/app']
        for filename in inputs['files']:
            cmd += ['--ro-bind', str(exe.parent/filename), '/app/'+filename]
        roots = next(Path(p).resolve() for p in (ssl.get_default_verify_paths().cafile,
                     '/etc/ssl/cert.pem', '/etc/ssl/certs/ca-certificates.crt') if p and Path(p).is_file())
        cmd += ['--ro-bind', str(QA/'gui'), '/gui', '--ro-bind', str(HERE), '/prototype',
                '--ro-bind', str(probe), str(PROBE), '--ro-bind', str(roots), '/trust.pem',
                '--setenv', 'SSL_CERT_FILE', '/trust.pem', '--unsetenv', 'DISPLAY',
                '--setenv', 'XDG_RUNTIME_DIR', '/tmp/runtime', '--setenv', 'WAYLAND_DISPLAY', 'ifw-test',
                '--setenv', 'XDG_CURRENT_DESKTOP', 'GNOME', '--setenv', 'XDG_SESSION_TYPE', 'wayland',
                '--setenv', 'GIO_USE_VFS', 'local', '--setenv', 'GSETTINGS_BACKEND', 'keyfile',
                '--setenv', 'ATSPI_DBUS_IMPLEMENTATION', 'dbus-daemon', '--chdir', '/qa',
                '--', 'python3', '-B', '/prototype/gnome_first_device.py', '--session']
        try:
            with (work/'session.log').open('wb') as log:
                subprocess.run(cmd, check=True, timeout=120, stdout=log, stderr=subprocess.STDOUT)
        finally:
            for filename in ('session.log', 'editor.log', 'events'):
                path = work/filename
                if path.is_file() and not path.is_symlink() and KEY.encode() not in path.read_bytes():
                    shutil.copyfile(path, output/filename)
        result = json.loads((work/'result.json').read_bytes())
        assert result['inputs'] == inputs
        verify(mode, (output/'events').read_bytes(), result['exit'])
        write(output/'result.json', result)
        print((output/'result.json').read_text())


def exercise(stack, display, inputs):
    from desktop_input import Atspi, GLib, nodes
    from gnome_desktop import desktop_worker_pids
    from session import stop, wait_for
    from worker_flow import KEY, PHOTO, Peer

    peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), Peer))
    peer.uploads, peer.rejected_key_requests = [], 0
    thread = threading.Thread(target=peer.serve_forever)
    thread.start()
    stack.callback(thread.join)
    stack.callback(peer.shutdown)
    worker = Path('/app')/WORKER
    args = ['--profile', '/tmp/profile']
    draft = json.loads(subprocess.check_output([worker, *args, 'describe'], timeout=12))
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY, allowInsecureHttp=True,
                 batchIntervalSeconds=1, localization=dict(draft['localization'], language='en'),
                 sources=[dict(path='/tmp/media', mode='uploadAll', albumName='', extensions=['.jpg'])])
    subprocess.run([worker, *args, 'save'], input=json.dumps(draft).encode(), timeout=12,
                   stdout=subprocess.DEVNULL, check=True)
    config = Path('/tmp/profile/active/config.yaml')
    saved = digest(config)
    mode = inputs['mode']
    events = ROOT/'events'
    trace = stack.enter_context(events.open('xb'))
    log = stack.enter_context((ROOT/'editor.log').open('xb'))
    env = dict(os.environ, LD_LIBRARY_PATH='/probe', IFW_QA_RENDER_FD=str(trace.fileno()),
               IFW_QA_FIRST_DEVICE=mode if mode in ('baseline', 'unavailable') else 'refuse')
    app = subprocess.Popen([Path('/app')/EDITOR, *args], env=env, stdout=log, stderr=subprocess.STDOUT,
                           pass_fds=(trace.fileno(),))
    stack.callback(stop, app)
    result = dict(inputs=inputs, editorPid=app.pid, configSha256=saved,
                  desktop=subprocess.check_output(['gnome-shell', '--version'], text=True).strip())
    wait_for(lambda: events.read_bytes().startswith(b'C') or app.poll() is not None, 15, 'No CPU device attempt')
    if mode in ('expect-no-retry', 'unavailable'):
        status = app.wait(timeout=15)
        verify(mode, events.read_bytes(), status)
        assert not peer.uploads and saved == digest(config)
        assert b"Unable to initialize the editor's graphics device" in (ROOT/'editor.log').read_bytes()
        return dict(result, exit=status, firstDeviceRefused=True, frames=0, usable=False)

    def control(label, entry=False):
        assert app.poll() is None, 'The editor exited before the action'
        try:
            return next((n for n in nodes(app.pid) if n.get_name() == label and
                         (not entry or n.get_role_name() in ('entry', 'text'))), None)
        except GLib.Error:
            return None

    def watcher():
        pids = list(desktop_worker_pids(app.pid, (b'watch',)))
        if len(pids) == 1 and Path(f'/proc/{pids[0]}/exe').samefile(worker):
            return pids[0]

    def click(label):
        item = wait_for(lambda: control(label), 10, 'Missing ' + label)
        assert Atspi.Action.do_action(item, 0), label

    def album():
        field = control('Immich album', True)
        if field and field.get_state_set().contains(Atspi.StateType.FOCUSED):
            return Atspi.Text.get_text(field, 0, -1)

    def key(value):
        display.key(value, True)
        display.key(value, False)

    wait_for(lambda: app.poll() is not None or (display.poll() and events.read_bytes().count(b'F') >= 2
             and control('Stop watching')), 30, 'No watching editor after device creation')
    assert app.poll() is None, 'Editor exited instead of recovering'
    before = wait_for(watcher, 10, 'No watcher')
    fd = os.pidfd_open(before)
    stack.callback(os.close, fd)
    display.focus_for_input()
    click('Folders')
    field = wait_for(lambda: control('Immich album', True), 10, 'Missing album editor')
    try:
        Atspi.Component.grab_focus(field)
    except GLib.Error:
        pass
    time.sleep(.25)
    for _ in range(25):
        if album() is not None:
            break
        key(0xff09)
        time.sleep(.15)
    assert album() == ''
    frames = events.read_bytes().count(b'F')
    key(ord('x'))
    wait_for(lambda: album() == 'x' and control('Unsaved changes') and events.read_bytes().count(b'F') > frames,
             8, 'No visible draft after keyboard edit')
    Path('/tmp/media/after.jpg').write_bytes(PHOTO)
    wait_for(lambda: peer.uploads, 25, 'No upload')
    assert watcher() == before and not select.select([fd], [], [], 0)[0] and album() == 'x'
    click('Quit')
    click('Discard and quit')
    status = app.wait(timeout=15)
    raw = events.read_bytes()
    verify(mode, raw, status)
    assert select.select([fd], [], [], 2)[0] and digest(config) == saved and peer.uploads == [PHOTO]
    return dict(result, exit=status, firstDeviceRefused=mode == 'retry', cpuDevice=True,
                frames=raw.count(b'F'), watcherPid=before, uploads=1, keyboardEdit=True, usable=True)


def session():
    if Path(__file__) != Path('/prototype/gnome_first_device.py'):
        raise RuntimeError('Start from the isolated launcher')
    inputs = json.loads((ROOT/'inputs.json').read_bytes())
    if (Path.home() != Path('/tmp/home') or os.environ['XDG_RUNTIME_DIR'] != '/tmp/runtime'
            or os.environ['DBUS_SESSION_BUS_ADDRESS'] != 'unix:path=/tmp/session-bus'
            or 'DISPLAY' in os.environ or {n for _, n in socket.if_nameindex()} != {'lo'}
            or any(os.readlink('/proc/self/ns/'+k) == inputs['namespaces'][k] for k in NAMESPACES)
            or any(digest(Path('/app')/f) != inputs['files'][f] for f in (EDITOR, WORKER))
            or digest(PROBE) != inputs['observerSha256'] or Path('/dev/dri').exists()):
        raise RuntimeError('Expected the verified pair and observer on a private software-only GNOME desktop')
    os.umask(0o077)
    for path in ('/tmp/home', '/tmp/runtime', '/tmp/media'):
        Path(path).mkdir(mode=0o700)
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
    sys.path[:0] = ['/gui', '/driver']
    from desktop_input import Atspi, GLib
    from session import checked_start, wait_for
    from wayland import WaylandObserver
    from wayland_input import prepare_shell
    with ExitStack() as stack:
        checked_start(stack, ['dbus-daemon', '--session', '--nofork', '--nopidfile',
                              '--address=unix:path=/tmp/session-bus'], ROOT/'dbus.log')
        wait_for(lambda: Path('/tmp/session-bus').is_socket(), 5, 'Missing private session bus')
        prepare_shell(stack, False, False, None)
        display = WaylandObserver(stack, shell=True, window_title='Immich Folder Watch')
        wait_for(lambda: 'GNOME Shell started at ' in display.log.read_text(errors='replace'), 20, 'GNOME startup')
        display.bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties',
                              'Set', GLib.Variant('(ssv)', ('org.gnome.Shell', 'OverviewActive', GLib.Variant('b', False))),
                              None, display.flags, 3000, None)
        subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.a11y.Bus', '--object-path', '/org/a11y/bus',
                        '--method', 'org.freedesktop.DBus.Properties.Set', 'org.a11y.Status', 'IsEnabled', '<true>'], check=True)
        Atspi.set_timeout(1500, 2500)
        result = exercise(stack, display, inputs)
    write(ROOT/'result.json', result)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    if sys.argv[1:] == ['--session']:
        session()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--exe', type=Path, required=True)
        parser.add_argument('--output', type=Path, required=True)
        parser.add_argument('--local', action='store_true', help='Use a local development pair without a release receipt')
        mode = parser.add_mutually_exclusive_group()
        mode.add_argument('--baseline', action='store_const', dest='mode', const='baseline')
        mode.add_argument('--expect-no-retry', action='store_const', dest='mode', const='expect-no-retry')
        mode.add_argument('--unavailable', action='store_const', dest='mode', const='unavailable')
        parser.set_defaults(mode='retry')
        args = parser.parse_args()
        isolated(args.exe.resolve(strict=True), args.output.resolve(), args.mode, args.local)

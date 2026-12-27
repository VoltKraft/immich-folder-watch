"""Quit the portable editor while its confirmed GNOME login change is still pending."""
import argparse
from contextlib import ExitStack
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import select
import shutil
import socket
import ssl
import stat
import subprocess
import sys
import tempfile
import threading
import time

from gnome_ime import EDITOR, WORKER, NAMESPACES, digest, write

CONTROL = {
    EDITOR: '37f1e5583d24aa0e6ca91f12a7d8b60ea2f579e712a3d2fb4a1e0a1a39f613cb',
    WORKER: '6187d2bf0c0bc35f99d00d8546a71a125f8f26d8a3251977a2bcfff904ad0120',
}
ROOT = Path('/qa')
CONFIG = Path('/tmp/login-config')
GATE = Path('/tmp/login-gate')
PROFILE = Path('/tmp/profile')
EXE = Path('/app')/EDITOR
ENTRY = CONFIG/'autostart/immich-folder-watch-prototype.desktop'
EXPECTED = (f'[Desktop Entry]\nType=Application\nName=Immich Folder Watch (Rust prototype)\n'
            f'Exec="{EXE}" --background --profile "{PROFILE}"\nTerminal=false\n').encode()


def isolated(exe, output, control):
    from worker_flow import KEY
    qa = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(qa/'performance'))
    from linux import namespace

    files = {f: digest(exe.parent/f) for f in (EDITOR, WORKER)}
    if exe.name != EDITOR or (control and files != CONTROL) or (not control and files[EDITOR] == CONTROL[EDITOR]):
        raise ValueError('Use --control only with the original 5f8f3644 pair and a different candidate editor.')
    source = Path(__file__).with_suffix('.c').resolve()
    spec = dict(control=control, files=files, observerSourceSha256=digest(source),
                driverSha256=digest(Path(__file__)),
                namespaces={key: os.readlink('/proc/self/ns/'+key) for key in NAMESPACES})
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix='ifw-login-quit-') as name:
        work = Path(name)
        probe = work/'login-probe.so'
        subprocess.run(['cc', '-shared', '-fPIC', '-Wall', '-Wextra', '-Werror', '-o', probe, source],
                       check=True, timeout=20, env=dict(os.environ, CCACHE_DISABLE='1'))
        spec['observerSha256'] = digest(probe)
        write(work/'inputs.json', spec)
        write(output/'inputs.json', spec)
        cmd = namespace(work, exe.parent, None, desktop_spike=True)
        cmd = cmd[:cmd.index('--chdir')]
        index = cmd.index('/app')
        cmd[index-2:index+1] = ['--dir', '/app']
        for filename in files:
            cmd += ['--ro-bind', str(exe.parent/filename), '/app/'+filename]
        roots = next(Path(p).resolve() for p in (ssl.get_default_verify_paths().cafile,
                     '/etc/ssl/cert.pem', '/etc/ssl/certs/ca-certificates.crt') if p and Path(p).is_file())
        cmd += ['--ro-bind', str(qa/'gui'), '/gui', '--ro-bind', str(qa/'prototype'), '/prototype',
                '--ro-bind', str(probe), '/login-probe.so', '--ro-bind', str(roots), '/trust.pem',
                '--setenv', 'SSL_CERT_FILE', '/trust.pem', '--unsetenv', 'DISPLAY',
                '--setenv', 'XDG_RUNTIME_DIR', '/tmp/runtime', '--setenv', 'WAYLAND_DISPLAY', 'ifw-test',
                '--setenv', 'XDG_CURRENT_DESKTOP', 'GNOME', '--setenv', 'XDG_SESSION_TYPE', 'wayland',
                '--setenv', 'GIO_USE_VFS', 'local', '--setenv', 'GSETTINGS_BACKEND', 'keyfile',
                '--setenv', 'ATSPI_DBUS_IMPLEMENTATION', 'dbus-daemon', '--chdir', '/qa',
                '--', 'python3', '-B', '/prototype/gnome_login_quit.py', '--session']
        try:
            with (work/'session.log').open('wb') as log:
                subprocess.run(cmd, check=True, timeout=120, stdout=log, stderr=subprocess.STDOUT)
        finally:
            for filename in ('session.log', 'editor.log', 'reopen.log'):
                path = work/filename
                if path.is_file() and not path.is_symlink() and KEY.encode() not in path.read_bytes():
                    shutil.copyfile(path, output/filename)
        result = json.loads((work/'result.json').read_bytes())
        if result['inputs'] != spec or result['published'] == control:
            raise RuntimeError('Unexpected trial receipt')
    write(output/'result.json', result)
    print((output/'result.json').read_text())


def verify_file(path, original=None):
    info = path.lstat()
    identity = [info.st_dev, info.st_ino]
    if (not stat.S_ISREG(info.st_mode) or stat.S_IMODE(info.st_mode) != 0o600 or info.st_nlink != 1
            or info.st_uid != os.geteuid() or path.read_bytes() != EXPECTED
            or (original is not None and identity != original)):
        raise RuntimeError('The login file, selected profile, permissions or staged identity changed')
    return identity


def exercise(stack, display, spec):
    from desktop_input import Atspi, GLib, nodes
    from session import checked_start, wait_for
    from gnome_desktop import DesktopPeer, desktop_worker_pids
    from worker_flow import KEY

    peer = stack.enter_context(ThreadingHTTPServer(('127.0.0.1', 0), DesktopPeer))
    peer.uploads, peer.albums, peer.assignments = [], [], []
    peer.http_log, peer.vanish_after_checks = ROOT/'peer.log', 0
    thread = threading.Thread(target=peer.serve_forever)
    thread.start()
    stack.callback(thread.join)
    stack.callback(peer.shutdown)
    worker = EXE.with_name(WORKER)
    env = dict(os.environ, XDG_CONFIG_HOME=str(CONFIG), HTTPS_PROXY='http://127.0.0.1:9', NO_PROXY='127.0.0.1')

    def invoke(verb, draft=None):
        result = subprocess.run([worker, '--profile', PROFILE, verb], input=json.dumps(draft) if draft else '',
                                env=env, capture_output=True, encoding='utf-8', check=True, timeout=15)
        return json.loads(result.stdout)

    draft = invoke('describe')
    draft.update(serverUrl=f'http://127.0.0.1:{peer.server_port}/api', apiKey=KEY, allowInsecureHttp=True,
                 localization=dict(draft['localization'], language='en'),
                 sources=[dict(path='/tmp/media', mode='uploadAll', albumName='', extensions=['.jpg'])])
    invoke('save', draft)
    yaml = PROFILE/'active/config.yaml'
    saved = digest(yaml)

    def find(label, roles):
        assert app.poll() is None, 'The editor exited before the action'
        try:
            return next((n for n in nodes(app.pid) if n.get_name() == label and n.get_role_name() in roles), None)
        except GLib.Error:
            return None

    def click(label):
        item = wait_for(lambda: find(label, ('button', 'push button', 'toggle button', 'radio button', 'check box')),
                        10, 'Missing '+label)
        assert Atspi.Action.do_action(item, 0), label

    def settings(enabled):
        wait_for(display.poll, 20, 'No mapped editor')
        display.focus_for_input()
        click('Settings')
        box = wait_for(lambda: find('Start in background at login', ('check box',)), 12, 'Missing login checkbox')
        assert box.get_state_set().contains(Atspi.StateType.CHECKED) == enabled
        return box

    args = [EXE, '--profile', PROFILE]
    app = checked_start(stack, args, ROOT/'editor.log', env=dict(env, LD_PRELOAD='/login-probe.so'))
    box = settings(False)
    watcher, = wait_for(lambda: list(desktop_worker_pids(app.pid, (b'watch',))), 15, 'Missing original watcher')
    handle = os.pidfd_open(watcher)
    stack.callback(os.close, handle)
    assert Path(f'/proc/{watcher}/exe').samefile(worker)
    assert not ENTRY.exists() and not any(GATE.iterdir())
    assert Atspi.Action.do_action(box, 0)
    wait_for((GATE/'flushed').is_file, 8, 'The first staged login file did not reach fsync')
    staged = ENTRY.parent/f'.ifw-{app.pid}-1.tmp'
    identity = verify_file(staged)
    checksum = digest(staged)
    assert not ENTRY.exists() and not select.select([handle], [], [], 0)[0]
    start = time.monotonic()
    click('Quit')
    # The original watcher exiting proves the editor consumed Quit before
    # the test releases the login write. No second Quit or forced stop.
    assert select.select([handle], [], [], 10)[0], 'Quit did not stop the original watcher'
    stopped = time.monotonic()
    assert not ENTRY.exists() and verify_file(staged, identity) == identity
    result = dict(inputs=spec, protocol='Wayland', editorPid=app.pid, watcherPid=watcher,
                  desktop=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                  configSha256=saved, entrySha256=checksum, entryIdentity=identity,
                  watcherStoppedBeforeRelease=True, watcherStopSeconds=stopped-start)
    if spec['control']:
        assert app.wait(timeout=10) == 0
        assert not ENTRY.exists() and verify_file(staged, identity) == identity
        result.update(published=False, exitBeforeRelease=True, temporaryFileLeft=True)
    else:
        try:
            app.wait(timeout=0.5)
        except subprocess.TimeoutExpired:
            pass
        else:
            raise AssertionError('The editor quit before the login change finished')
        assert not ENTRY.exists() and verify_file(staged, identity) == identity
        (GATE/'release').touch(exist_ok=False)
        assert app.wait(timeout=12) == 0
        assert list(ENTRY.parent.iterdir()) == [ENTRY] and verify_file(ENTRY, identity) == identity
        result.update(published=True, exitBeforeRelease=False, temporaryFileLeft=False)
    result['quitExit'] = app.returncode
    wait_for(lambda: not display.poll(), 6, 'The original editor did not disappear')
    if not spec['control']:
        app = checked_start(stack, args, ROOT/'reopen.log', env=env)
        settings(True)
        click('Quit')
        assert app.wait(timeout=12) == 0 and verify_file(ENTRY, identity) == identity
        result.update(reopenedChecked=True, secondQuitExit=app.returncode)
    assert digest(yaml) == saved and not peer.uploads
    return result


def session():
    if not __debug__ or Path(__file__) != Path('/prototype/gnome_login_quit.py'):
        raise RuntimeError('Use the isolated launcher with assertions enabled')
    spec = json.loads((ROOT/'inputs.json').read_bytes())
    if (Path.home() != Path('/tmp/home') or os.environ['XDG_RUNTIME_DIR'] != '/tmp/runtime'
            or os.environ['DBUS_SESSION_BUS_ADDRESS'] != 'unix:path=/tmp/session-bus'
            or 'DISPLAY' in os.environ or {n for _, n in socket.if_nameindex()} != {'lo'}
            or any(os.readlink('/proc/self/ns/'+k) == spec['namespaces'][k] for k in NAMESPACES)
            or any(digest(Path('/app')/f) != spec['files'][f] for f in (EDITOR, WORKER))
            or digest(Path('/login-probe.so')) != spec['observerSha256']):
        raise RuntimeError('Expected the verified pair and observer on a private GNOME desktop')
    os.umask(0o077)
    for path in (CONFIG, GATE, Path('/tmp/home'), Path('/tmp/runtime'), Path('/tmp/media')):
        path.mkdir(mode=0o700)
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
        result = exercise(stack, display, spec)
    write(ROOT/'result.json', result)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--exe', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--control', action='store_true', help='Require the lost change on the original 5f8f3644 pair.')
    parser.add_argument('--session', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.session:
        session()
    elif not args.exe or not args.output:
        parser.error('Pass --exe and a new --output directory.')
    else:
        isolated(args.exe.resolve(strict=True), args.output.resolve(), args.control)

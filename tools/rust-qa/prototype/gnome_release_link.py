"""Click the packaged editor's project releases link in a private, offline GNOME session."""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import tempfile
import time

from gnome_ime import EDITOR, WORKER, NAMESPACES, digest, package, write

HERE = Path(__file__).resolve().parent
ROOT = Path('/qa')
PACKAGES = {
    '20c5c34db724969e0a8f744ecb28a091fcebbca8': {
        EDITOR: '246a7f2f75f144dc6b99f56bc762c714e19fdc00cf3f96f3f91f1ee1c58d9bc9',
        WORKER: '1f208db8a1aeeaa679e475846ca97c804740abd38b1dc2e982e9a929f34080c0'},
    'e2845a6cfe4b4f342c2170cfa41317ab2933a243': {
        EDITOR: '269e3df86cfe7b3376d09b3cdfa730ee11d58b339a37037425feeb46797bd53e',
        WORKER: '9b1cef208f68fe0c070483793d03996ea7703dbfba73fc5cb6046068293f679f'},
    '6860e9607a6d1a4e52ca5ead4f8699ad35b927c0': {
        EDITOR: 'b30291e5ad95c4a737f99881969ac6a25855dc0df10133d18db0cf818903a483',
        WORKER: 'e1fe35934accc14da9a20f5f8284e953fbb47939fc8f4dcb767ea7dc6933d2d2'},
    '35097ab0763ca096a4f72f31693caed26507bf6c': {
        EDITOR: '48a565eb26bcd117da42f923893bb0b9c4ba551aeab95bda5526718a6be2a5d7',
        WORKER: '09c7ad5313845671d0adf899dd82d874fa9e4d9f4b1cb79b5cd7f28f484d9007'},
    'c77a5a00379ad3899d7860458a85ad81f07f77d2': {
        EDITOR: '3d1b5d4a2da6cfff0e69db0785aba5dfa95461a942ca299dbe2dd90367d214d7',
        WORKER: 'e0db9126197c80eab6e2ab64784827a6b18e3503c62d3d7d9e653cfe3194b5d2'},
    'af03720db80a6bea63d3183c8def3a8851b4f468': {
        EDITOR: 'cf9da884c1a67f8995765d75cf5617bdb6a193c456351ac3f2f44ed773644a84',
        WORKER: 'dacdd617adbb78b939f6d0eaca11e28cd3499a864ee5f24fd5d24fc4aa95e955'},
    '07e3a7efc245916cccf2236985b6cb91d56fd93c': {
        EDITOR: '71e7f256f51fc938a9948662d924df7b8d70dffc1434909d2368adda9941a4a4',
        WORKER: 'eeb322300b685aff6f16ce06bb6df38fe0f451fc6093be9b0ed6659e1fed7dfb'},
    '6db1b8ece884a478711654c55f791936b1730699': {
        EDITOR: '9eee79350deb6c8bdfa8bb45465d332975173734a1013f4ab7629287655c6305',
        WORKER: 'b2b115bd28012cdf3b8db93e41e1a34eacd0e3397c584b585a752755dccf6a66'},
    '56a250079d0ebbe4f2751c9714648ad801ea706e': {
        EDITOR: '6e7f67b09801df8ef84c99557a53f40a0f9d13ca5da8a11c16f7b7ac0d5fab49',
        WORKER: '4e36270904b2fd8573b6f5b411d11d1534be72ed750c350f36e72014df24cd89'},
    'bcb582c189ec9a4f81e98ce75241614e716cdd5d': {
        EDITOR: '0d21ff3283cbf105fe6e3d12ac0b0bc1aad5554b4ee540ed3a50b07a16c45b8d',
        WORKER: '03040360f0e3e9fdc5649c216c9433f2ba71c2b5a787cdb33dc4cea1a45d2160'},
    'bc7b7918849bf5d16f182fd3b583315599b774b5': {
        EDITOR: '4398db202e7e91740c36ab225be2dc6202762dae6e83e50eb31460754cf73b6c',
        WORKER: '748d18a600ce4c496ec3e1d70e556dd0b9167f9ecfd228848bb33861faf17ec6'},
    'd0e8d92e854256ad7416fcade700aa41049c9293': {
        EDITOR: 'ffb2aea56611d985f9c6d7656503d414b7b7ada0a8e5774b768359ce8195ca6a',
        WORKER: '10b19484070fc75a7ba261fdc0d5f604ad5ef72f25e7835932c4efd0c7f313d8'},
}
LABEL = 'Open project releases'
URL = 'https://github.com/VoltKraft/immich-folder-watch/releases'
RECEIVER = b'''#!/usr/bin/python3 -I
import json, os, sys
from pathlib import Path
with (Path.home() / "opens.jsonl").open("a", encoding="ascii") as output:
    print(json.dumps(dict(parent=os.getppid(), pid=os.getpid(), arguments=sys.argv[1:])), file=output)
'''


def checked_pair(inputs):
    pair = PACKAGES.get(inputs['revision'])
    if not pair or inputs['files'] != pair:
        raise ValueError('Use the original Linux x64 package for the selected revision.')
    return pair


def verify(result, inputs):
    checked_pair(inputs)
    if (result['inputs'] != inputs
            or result['interfaces'] != ['lo'] or result['protocol'] != 'Wayland'
            or not result['desktop'].startswith('GNOME Shell ') or result['label'] != LABEL
            or result['receiverSha256'] != hashlib.sha256(RECEIVER).hexdigest()
            or result['beforeClick'] != 0 or len(result['opens']) != 1):
        raise ValueError('Expected exactly one offline GNOME release handoff.')
    call = result['opens'][0]
    if (call['arguments'] != [URL] or call['parent'] != result['editorPid'] or call['pid'] == call['parent']
            or min(call['pid'], call['parent']) <= 1 or result['exit'] != 0
            or result['settingsBefore'] != result['settingsAfter'] or result['settingsBefore'] != inputs['settings']):
        raise ValueError('Wrong editor, URL, arguments, exit or saved settings.')
    x, y, width, height = result['pointer']['buttonBounds']
    clicks = result['pointer']['clicks']
    if (width <= 4 or height <= 4 or [c['state'] for c in clicks] != [1, 0]
            or any(c['button'] != 0x110 or abs(c['point'][0]-x-width/2) > 2
                   or abs(c['point'][1]-y-height/2) > 2 for c in clicks)):
        raise ValueError('Missing the primary pointer click at the center of the link.')


def isolated(exe, output):
    qa = HERE.parent
    sys.path.insert(0, str(qa/'performance'))
    from linux import namespace

    inputs = package(exe.parent)
    pair = checked_pair(inputs)
    if exe.name != EDITOR:
        raise ValueError('Expected the packaged editor.')
    template = (qa.parents[1]/'rust/tests/fixtures/legacy/linux/config/defaults.written.yaml').read_bytes()
    if b'apiKey: ""' not in template or b'sources: []' not in template or template.count(b'language: auto') != 1:
        raise ValueError('Expected the empty Linux profile fixture.')
    settings = template.replace(b'language: auto', b'language: en').replace(b'target: eventLog', b'target: journald')
    inputs.update(settings=hashlib.sha256(settings).hexdigest(),
                  namespaces={key: os.readlink('/proc/self/ns/'+key) for key in NAMESPACES},
                  drivers={name: digest(qa/name) for name in (
                      'prototype/gnome_release_link.py', 'prototype/gnome_quit_check.py', 'prototype/gnome_ime.py',
                      'gui/wayland.py', 'gui/wayland_input.py', 'gui/desktop_input.py',
                      'performance/linux.py', 'performance/session.py')})
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    write(output/'inputs.json', inputs)
    with tempfile.TemporaryDirectory(prefix='ifw-release-link-') as name:
        work = Path(name)
        write(work/'inputs.json', inputs)
        (work/'settings.yaml').write_bytes(settings)
        cmd = namespace(work, exe.parent, None, desktop_spike=True)
        cmd = cmd[:cmd.index('--chdir')]
        index = cmd.index('/app')
        cmd[index-2:index+1] = ['--dir', '/app']
        for filename in pair:
            cmd += ['--ro-bind', str(exe.parent/filename), '/app/'+filename]
        roots = next(Path(p).resolve() for p in (ssl.get_default_verify_paths().cafile,
                     '/etc/ssl/cert.pem', '/etc/ssl/certs/ca-certificates.crt') if p and Path(p).is_file())
        cmd += ['--ro-bind', str(qa/'gui'), '/gui', '--ro-bind', str(HERE), '/prototype',
                '--ro-bind', str(roots), '/trust.pem', '--setenv', 'SSL_CERT_FILE', '/trust.pem',
                '--unsetenv', 'DISPLAY', '--setenv', 'XDG_RUNTIME_DIR', '/tmp/runtime',
                '--setenv', 'WAYLAND_DISPLAY', 'ifw-test', '--setenv', 'XDG_CURRENT_DESKTOP', 'GNOME',
                '--setenv', 'XDG_SESSION_TYPE', 'wayland', '--setenv', 'GIO_USE_VFS', 'local',
                '--setenv', 'GSETTINGS_BACKEND', 'keyfile', '--setenv', 'ATSPI_DBUS_IMPLEMENTATION', 'dbus-daemon',
                '--chdir', '/qa', '--', 'python3', '-B', '/prototype/gnome_release_link.py', '--session']
        subprocess.run(cmd, check=True, timeout=120)
        result = json.loads((work/'result.json').read_bytes())
        verify(result, inputs)
    if work.exists():
        raise RuntimeError('Private session scratch directory still present.')
    write(output/'result.json', dict(result, scratchRemoved=True))
    print(f"GNOME release link passed on {inputs['revision']}. See {output}")


def exercise(stack, display, inputs):
    from desktop_input import Atspi, GLib, shortcut
    from gnome_quit_check import click_button, pointer_input, TRACE
    from session import checked_start, wait_for

    profile = Path('/tmp/profile')
    args = ['--profile', profile]
    subprocess.run([Path('/app')/WORKER, *args, 'describe'], check=True, stdout=subprocess.DEVNULL, timeout=15)
    config = profile/'active/config.yaml'
    config.write_bytes((ROOT/'settings.yaml').read_bytes())
    saved = digest(config)
    receiver = Path.home()/'bin/xdg-open'
    receiver.parent.mkdir(mode=0o700)
    receiver.write_bytes(RECEIVER)
    receiver.chmod(0o700)
    captures = Path.home()/'opens.jsonl'
    # Only the editor and its descendants see the private helper directory.
    env = dict(os.environ, PATH=str(receiver.parent), WAYLAND_DEBUG='client', HTTPS_PROXY='http://127.0.0.1:9')
    app = checked_start(stack, [Path('/app')/EDITOR, *args], TRACE, env=env)

    def control(label, roles):
        def find():
            if app.poll() is not None:
                raise RuntimeError('The editor exited before ' + label)
            ctx = GLib.MainContext.default()
            while ctx.pending():
                ctx.iteration(False)
            queue = [Atspi.get_desktop(0)]
            try:
                for _ in range(240):
                    if not queue:
                        break
                    node = queue.pop(0)
                    if node is None:
                        continue
                    node.clear_cache()
                    if node.get_role() == Atspi.Role.APPLICATION and node.get_process_id() != app.pid:
                        continue
                    if node.get_role_name() in roles and node.get_name() == label:
                        return node
                    queue.extend(node.get_child_at_index(i) for i in range(min(80, node.get_child_count())))
            except GLib.Error:
                return None
        return wait_for(find, 15, 'Missing ' + label)

    wait_for(display.poll, 20, 'No mapped editor')
    display.focus_for_input()
    shortcut(display, 0xff52, 0xffeb)  # GNOME Super+Up makes room for the bottom Settings row.
    time.sleep(.5)
    pointer = pointer_input(stack, display)
    assert Atspi.Action.do_action(control('Settings', ('toggle button',)), 0)
    link = control(LABEL, ('link',))
    time.sleep(.6)
    if captures.exists():
        raise RuntimeError('Unexpected URL handoff before the click.')
    click = click_button(display, link, pointer)
    wait_for(lambda: captures.is_file() and captures.read_bytes().endswith(b'\n'), 8, 'No xdg-open handoff')
    assert Atspi.Action.do_action(control('Quit', ('button', 'push button')), 0)
    status = app.wait(timeout=15)
    return dict(inputs=inputs, desktop=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(),
                protocol='Wayland', interfaces=[name for _, name in socket.if_nameindex()],
                label=LABEL, editorPid=app.pid, pointer=click, receiverSha256=digest(receiver), beforeClick=0,
                opens=[json.loads(line) for line in captures.read_bytes().splitlines()],
                settingsBefore=saved, settingsAfter=digest(config), exit=status)


def session():
    if not __debug__ or Path(__file__) != Path('/prototype/gnome_release_link.py'):
        raise RuntimeError('Start from the isolated launcher with assertions enabled.')
    inputs = json.loads((ROOT/'inputs.json').read_bytes())
    if (Path.home() != Path('/tmp/home') or os.environ['XDG_RUNTIME_DIR'] != '/tmp/runtime'
            or os.environ['DBUS_SESSION_BUS_ADDRESS'] != 'unix:path=/tmp/session-bus'
            or 'DISPLAY' in os.environ or {n for _, n in socket.if_nameindex()} != {'lo'}
            or any(os.readlink('/proc/self/ns/'+k) == inputs['namespaces'][k] for k in NAMESPACES)
            or any(digest(Path('/app')/f) != value for f, value in checked_pair(inputs).items())):
        raise RuntimeError('Expected the verified pair on a private, offline desktop.')
    os.umask(0o077)
    for path in (Path.home(), Path('/tmp/runtime')):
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
        checked_start(stack, ['pipewire'], ROOT/'pipewire.log')
        wait_for(lambda: Path('/tmp/runtime/pipewire-0').is_socket(), 6, 'PipeWire startup')
        checked_start(stack, ['wireplumber'], ROOT/'wireplumber.log')
        display = WaylandObserver(stack, shell=True, window_title='Immich Folder Watch')
        wait_for(lambda: 'GNOME Shell started at ' in display.log.read_text(errors='replace'), 20, 'GNOME startup')
        display.bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties',
                              'Set', GLib.Variant('(ssv)', ('org.gnome.Shell', 'OverviewActive', GLib.Variant('b', False))),
                              None, display.flags, 3000, None)
        wait_for(lambda: not display.bus.call_sync(
            'org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties',
            'Get', GLib.Variant('(ss)', ('org.gnome.Shell', 'OverviewActive')),
            None, display.flags, 3000, None).unpack()[0], 5, 'GNOME overview remained open')
        subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.a11y.Bus', '--object-path', '/org/a11y/bus',
                        '--method', 'org.freedesktop.DBus.Properties.Set', 'org.a11y.Status', 'IsEnabled', '<true>'], check=True)
        Atspi.set_timeout(1500, 2500)
        result = exercise(stack, display, inputs)
    write(ROOT/'result.json', result)


if __name__ == '__main__':
    if sys.argv[1:] == ['--session']:
        session()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--exe', type=Path, required=True)
        parser.add_argument('--output', type=Path, required=True)
        args = parser.parse_args()
        isolated(args.exe.absolute(), args.output.absolute())

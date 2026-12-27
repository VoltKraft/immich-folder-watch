"""Move one packaged editor between differently scaled outputs of a private GNOME Shell."""

import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import subprocess
import sys
import time


WORK = Path('/qa')
TITLE = 'Immich Folder Watch'
EDITOR = 'immich-folder-watch'
WORKER = EDITOR + '-worker'
FIELD = 'Immich API URL'
STEPS = ((0, 'mmmmmmmm'), (1, 'iiiiiiii'), (0, 'wwwwwwww'))
MONITORS = ((1920, 1080), (2560, 1440))
SPACES = ('ipc', 'mnt', 'net', 'pid', 'user')


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def inputs(package, revision):
    if not re.fullmatch('[a-f0-9]{40}', revision):
        raise ValueError('Provide the full expected package revision')
    names = (EDITOR, WORKER, 'compiler.json', 'REVISION.txt', 'SHA256SUMS')
    if any((package / name).is_symlink() or not (package / name).is_file() for name in names):
        raise ValueError('Expected regular files from an extracted Linux package')
    hashes = {name: digest(package / name) for name in names}
    checksums = (package / 'SHA256SUMS').read_text().splitlines()
    compiler = json.loads((package / 'compiler.json').read_bytes())
    if (compiler['revision'] != revision or (package / 'REVISION.txt').read_text().strip() != revision
            or compiler['target'] != 'x86_64-unknown-linux-gnu' or compiler['profile'] != 'release'
            or any(compiler['executables'][name]['sha256'] != hashes[name] for name in (EDITOR, WORKER))
            or any([line for line in checksums if line.endswith('  ' + name)] != [hashes[name] + '  ' + name]
                   for name in names[:-1])):
        raise ValueError('Package revision, target or digest mismatch')
    return {'revision': revision, 'sha256': hashes}


def namespaces():
    return {key: os.readlink(f'/proc/self/ns/{key}') for key in SPACES}


def isolated(package, output, revision):
    qa = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(qa / 'performance'))
    from linux import namespace

    if platform.machine() != 'x86_64' or output.is_relative_to(package):
        raise ValueError('Use Linux x64 and a fresh output directory outside the package')
    receipt = inputs(package, revision)
    receipt['namespaces'] = namespaces()
    receipt['driverSha256'] = digest(Path(__file__))
    receipt['helpers'] = {name: digest(qa / name) for name in (
        'performance/linux.py', 'performance/session.py', 'gui/desktop_input.py',
        'gui/wayland_input.py', 'gui/wayland.py')}
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    (output / 'inputs.json').write_text(json.dumps(receipt, indent=2) + '\n')
    command = namespace(output, package, None, desktop_spike=True)
    command = command[:command.index('--chdir')]
    command += ['--ro-bind', str(qa / 'gui'), '/gui-qa',
                '--ro-bind', str(Path(__file__).resolve()), '/mixed.py',
                '--unsetenv', 'DISPLAY', '--unsetenv', 'IFW_QA_BENCHMARK',
                '--setenv', 'XDG_RUNTIME_DIR', '/tmp/runtime',
                '--setenv', 'WAYLAND_DISPLAY', 'ifw-test',
                '--setenv', 'XDG_CURRENT_DESKTOP', 'GNOME',
                '--setenv', 'XDG_SESSION_TYPE', 'wayland',
                '--setenv', 'GSETTINGS_BACKEND', 'keyfile',
                '--setenv', 'GIO_USE_VFS', 'local',
                '--setenv', 'ATSPI_DBUS_IMPLEMENTATION', 'dbus-daemon',
                '--setenv', 'LC_ALL', 'C.UTF-8',
                '--chdir', '/qa', '--', 'dbus-run-session', '--', 'python3', '-IB', '/mixed.py', '--session']
    with (output / 'session.log').open('w') as log:
        subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=120)
    report = json.loads((output / 'result.json').read_bytes())
    if report['inputs'] != receipt:
        raise RuntimeError('Guest did not observe the original package')
    validate(report)
    return report


def validate(report):
    steps = report['steps']
    if (len(steps) != len(STEPS) or len(report['connectors']) != 2 or len(set(report['connectors'])) != 2
            or report['exitCode'] != 0
            or report['settingsBefore'] != report['settingsAfter']
            or any(report['namespaces'][name] == report['inputs']['namespaces'][name] for name in SPACES)):
        raise ValueError('Missing steps, isolation, normal exit or settings preservation')
    previous = ''
    for (index, text), step in zip(STEPS, steps):
        scale = index + 1
        pixels = step['frame']['pixels']
        if (step['connector'] != report['connectors'][index] or step['scale_120ths'] != scale * 120
                or tuple(step['monitorPixels']) != MONITORS[index]
                or pixels != [scale * n for n in step['frame']['viewport_logical']]
                or not step['focused_wl_keyboards'] or not step['focusedBefore'] or not step['focusedAfter']
                or step['before'] != previous or step['after'] != text
                or step['pid'] != report['pid'] or step['surface'] != report['surface']
                or step['toplevel'] != report['toplevel'] or step['pixelsBefore'] == step['pixelsAfter']
                or step['changedColumns'] < 12 * scale or step['changedRows'] < 4 * scale):
            raise ValueError('Missing keyboard focus, draft, rendered edit or window identity')
        for actual, initial in ((step['frame']['pixels'], steps[0]['frame']['pixels']),
                                (step['field'][2:], steps[0]['field'][2:])):
            if len(actual) != 2 or any(a <= 0 or abs(a - b * scale) > max(4, b * scale * .025)
                                       for a, b in zip(actual, initial)):
                raise ValueError('Frame or field did not follow output scale')
        previous = text


def toplevel(trace, surface):
    # libwayland may recycle object IDs after destruction. Reject remaps as
    # well as a replacement xdg_toplevel with the same window title.
    tops = re.findall(r'xdg_surface#(\d+)\.get_toplevel\(new id xdg_toplevel#(\d+)\)', trace)
    if len(tops) != 1:
        raise ValueError('Expected one continuous product toplevel')
    xdg, top = tops[0]
    if (f'get_xdg_surface(new id xdg_surface#{xdg}, wl_surface#{surface})' not in trace
            or f'xdg_toplevel#{top}.set_title("{TITLE}")' not in trace
            or any(event in trace for event in (f'xdg_toplevel#{top}.destroy()', f'wl_surface#{surface}.destroy()',
                                                f'wl_surface#{surface}.attach(nil,'))):
        raise ValueError('Unexpected product surface or unmap')
    return top


def layout(display):
    from desktop_input import GLib
    from session import wait_for
    from wayland_input import DISPLAY_CONFIG, display_state, dump

    # Shell may initially place the larger monitor on the left. The editor
    # must fit entirely inside the right-hand logical display at 2x.
    state = display_state(display)
    dump('displays-initial.json', state)
    serial, physical, logical, properties = state
    modes = {tuple(mode[1:3]): (monitor[0][0], mode) for monitor in physical
             for mode in monitor[1] if mode[6].get('is-current')}
    if len(physical) != 2 or len(logical) != 2 or set(modes) != set(MONITORS):
        raise RuntimeError('Expected two distinct GNOME virtual monitors')
    desired = []
    for index, size in enumerate(MONITORS):
        connector, mode = modes[size]
        scale = index + 1
        if scale not in mode[5]:
            raise RuntimeError(f'{connector} does not offer scale {scale}')
        desired.append((index * MONITORS[0][0], 0, float(scale), 0, index == 0, [(connector, mode[0], {})]))
    props = {'layout-mode': GLib.Variant('u', 1)} if properties.get('supports-changing-layout-mode') else {}
    display.bus.call_sync(DISPLAY_CONFIG, '/org/gnome/Mutter/DisplayConfig', DISPLAY_CONFIG, 'ApplyMonitorsConfig',
                          GLib.Variant('(uua(iiduba(ssa{sv}))a{sv})', (serial, 1, desired, props)),
                          None, display.flags, 3000, None)

    def applied():
        after = display_state(display)
        logical = sorted(after[2], key=lambda item: item[0])
        if (len(logical) == 2 and after[3].get('layout-mode') == 1
                and all(group[:5] == expect[:5] and len(group[5]) == 1 and group[5][0][0] == expect[5][0][0]
                        for group, expect in zip(logical, desired))):
            return after

    dump('displays-applied.json', wait_for(applied, 5, 'Mutter rejected the mixed-scale layout'))
    return [modes[size][0] for size in MONITORS]


def pipewire(stack):
    from session import checked_start, check_alive, wait_for

    log = WORK / 'wireplumber.log'
    policy = checked_start(stack, ['wireplumber'], log)

    def ready():
        check_alive(policy, log)
        return 'WirePlumber' in subprocess.check_output(['pw-cli', 'ls', 'Client'], text=True, timeout=3)

    wait_for(ready, 8, 'Private WirePlumber did not start')


def screen_streams(stack, display, connectors):
    from desktop_input import Gio, GLib
    from session import wait_for

    service = 'org.gnome.Mutter.ScreenCast'
    bus = display.bus

    def call(path, interface, method, value=None):
        return bus.call_sync(service, path, interface, method, value, None, display.flags, 3000, None).unpack()

    cap, = call('/org/gnome/Mutter/ScreenCast', service, 'CreateSession', GLib.Variant('(a{sv})', ({},)))
    streams = {}
    ids = {}
    for name in connectors:
        path, = call(cap, service + '.Session', 'RecordMonitor', GLib.Variant('(sa{sv})', (name, {})))
        streams[path] = name

    def announce(_bus, _sender, path, _interface, _signal, payload):
        ids[streams[path]] = payload.unpack()[0]

    sub = bus.signal_subscribe(service, service + '.Stream', 'PipeWireStreamAdded', None, None,
                               Gio.DBusSignalFlags.NONE, announce)
    stack.callback(bus.signal_unsubscribe, sub)
    call(cap, service + '.Session', 'Start')
    stack.callback(call, cap, service + '.Session', 'Stop')

    def ready():
        context = GLib.MainContext.default()
        while context.pending():
            context.iteration(False)
        return len(ids) == len(connectors)

    wait_for(ready, 8, 'Missing PipeWire monitor streams')
    nodes = json.loads(subprocess.check_output(['pw-dump'], timeout=4))
    return {name: next(n['info']['props']['object.serial'] for n in nodes
                       if n['id'] == ids[name] and n['type'] == 'PipeWire:Interface:Node' and
                       n['info']['props'].get('node.name') == 'gnome-shell') for name in connectors}


def capture(serial):
    from PIL import Image

    time.sleep(.25)
    path = Path('/tmp/current.png')
    path.unlink(missing_ok=True)
    subprocess.run(['gst-launch-1.0', '-q', 'pipewiresrc', f'target-object={serial}', 'num-buffers=1',
                    '!', 'videoconvert', '!', 'pngenc', '!', 'filesink', 'location=' + str(path)],
                   check=True, timeout=8)
    with Image.open(path) as image:
        return image.convert('RGB')


def crop(image, step):
    # Locate the opaque egui panel within this monitor's private screenshot.
    # AccessKit supplies physical field coordinates relative to the client.
    width, height = step['frame']['pixels']
    if list(image.size) != step['monitorPixels']:
        raise ValueError(f'Unexpected captured monitor size {image.size}')
    _, color = max(image.getcolors(image.width * image.height), key=lambda pair: pair[0])
    pixels = image.load()
    y = image.height // 2
    left = next(x for x in range(image.width) if pixels[x, y] == color)
    top = next(y for y in range(image.height) if pixels[left + width // 8, y] == color)
    x, y, w, h = step['field']
    bounds = (left + x, top + y, left + x + w, top + y + h)
    if (min(x, y, w, h) <= 0 or x + w > width or y + h > height
            or left + width > image.width or top + height > image.height):
        raise ValueError(f'Field outside the captured client {bounds}')
    return image.crop(bounds), bounds


def changes(first, second):
    from PIL import ImageChops

    if first.size != second.size:
        raise ValueError('Field resized during a stationary edit')
    diff = ImageChops.difference(first, second)
    columns, rows = diff.getprojection()
    return {'changedColumns': sum(columns), 'changedRows': sum(rows),
            'pixelsBefore': hashlib.sha256(first.tobytes()).hexdigest(),
            'pixelsAfter': hashlib.sha256(second.tobytes()).hexdigest()}


def session():
    outer = json.loads((WORK / 'inputs.json').read_bytes())
    private = namespaces()
    if (any(private[key] == outer['namespaces'][key] for key in SPACES)
            or Path.home() != Path('/tmp/home') or os.environ['XDG_RUNTIME_DIR'] != '/tmp/runtime'
            or os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY') != 'ifw-test'
            or os.environ.get('GSETTINGS_BACKEND') != 'keyfile'
            or any(outer[k] != v for k, v in inputs(Path('/app'), outer['revision']).items())
            or digest(Path(__file__)) != outer['driverSha256']):
        raise RuntimeError('Expected the verified product and private desktop namespaces')
    for key in ('XDG_RUNTIME_DIR', 'HOME'):
        Path(os.environ[key]).mkdir(mode=0o700)
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
    subprocess.run(['dbus-update-activation-environment', 'DBUS_SYSTEM_BUS_ADDRESS'], check=True)
    sys.path[:0] = ['/gui-qa', '/driver']
    from desktop_input import Atspi, Gio, GLib, nodes, shortcut, tap
    from session import checked_start, check_alive, wait_for
    from wayland import WaylandObserver, protocol
    from wayland_input import (app_surface, display_state, dump, output_observation,
                               prepare_shell, KEY_RIGHT, KEY_LEFT, SUPER, SHIFT)

    class Display(WaylandObserver):
        def capture(self, stack, gio, glib):
            pipewire(stack)

    with ExitStack() as stack:
        prepare_shell(stack, False, True, None)
        Gio.Settings.new('org.gnome.desktop.interface').set_boolean('toolkit-accessibility', True)
        Gio.Settings.sync()
        display = Display(stack, capture=True, shell=True, two_monitors=True, window_title=TITLE)
        wait_for(lambda: 'GNOME Shell started at ' in display.log.read_text(), 12, 'Private GNOME startup')
        connectors = layout(display)
        streams = screen_streams(stack, display, connectors)
        subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.a11y.Bus', '--object-path', '/org/a11y/bus',
                        '--method', 'org.freedesktop.DBus.Properties.Set', 'org.a11y.Status', 'IsEnabled', '<true>'],
                       check=True, timeout=6)
        exe = Path('/app') / EDITOR
        profile = Path('/tmp/profile')
        config = profile / 'active/config.yaml'
        log = WORK / 'editor.log'
        app = checked_start(stack, [str(exe), '--profile', str(profile)], log, env=dict(os.environ, WAYLAND_DEBUG='client'))
        if not Path(f'/proc/{app.pid}/exe').samefile(exe):
            raise RuntimeError('Unexpected running editor')

        def control(label, roles):
            def find():
                check_alive(app, log)
                try:
                    return next((n for n in nodes(app.pid) if n.get_role_name() in roles and n.get_name() == label), None)
                except GLib.Error:
                    return None
            return wait_for(find, 10, 'Missing ' + label)

        def click(label):
            node = control(label, ('button', 'push button', 'toggle button', 'radio button', 'check box'))
            if not Atspi.Action.do_action(node, 0):
                raise RuntimeError('Failed to activate ' + label)

        def field():
            return control(FIELD, ('text', 'entry'))

        def read(expected):
            node = field()
            if (node.get_state_set().contains(Atspi.StateType.FOCUSED)
                    and Atspi.Text.get_text(node, 0, -1) == expected):
                rect = Atspi.Component.get_extents(node, Atspi.CoordType.WINDOW)
                return [rect.x, rect.y, rect.width, rect.height]

        wait_for(lambda: check_alive(app, log) or display.poll(), 15, 'First native product window')
        for _ in range(4):
            active, = display.bus.call_sync('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties',
                                            'Get', GLib.Variant('(ss)', ('org.gnome.Shell', 'OverviewActive')),
                                            None, display.flags, 3000, None).unpack()
            if not active:
                break
            tap(display, 0xff1b)
            time.sleep(.35)
        display.focus_for_input()
        surface = wait_for(lambda: app_surface(protocol(log.read_text()), TITLE), 5, 'Native product surface')
        click('Connection')
        if not Atspi.Component.grab_focus(field()):
            raise RuntimeError('Unable to request initial URL focus')
        report = {'inputs': outer, 'namespaces': private, 'connectors': connectors, 'surface': surface,
                  'toplevel': toplevel(protocol(log.read_text()), surface),
                  'pid': app.pid, 'settingsBefore': digest(config), 'steps': [],
                  'desktop': subprocess.check_output(['gnome-shell', '--version'], text=True, timeout=5).strip()}
        previous = ''
        for index, value in STEPS:
            steps = report['steps']
            start = len(protocol(log.read_text())) if steps else 0
            server_at = display.log.stat().st_size if steps else 0
            if steps:
                shortcut(display, KEY_RIGHT if index else KEY_LEFT, SUPER, SHIFT)
            connector, scale = connectors[index], (index + 1) * 120
            step = wait_for(lambda: output_observation(log, surface, connector, scale, start, steps[-1] if steps else None),
                            8, f'No committed product frame at {scale}/120 on {connector}')
            with display.log.open('rb') as stream:
                stream.seek(server_at)
                server = protocol(stream.read().decode())
            frame = step['frame']
            created = server.find(frame['create'])
            attach = server.find(frame['attach'], created)
            if (not all(event in server for event in [step['preferred_scale'], *step['surface_membership_events']])
                    or created < 0 or attach < 0 or frame['commit'] not in server[attach:]):
                raise RuntimeError('Mutter did not observe this monitor transition and frame')
            _, physical, logical, _ = display_state(display)
            group = next(g for g in logical if g[5][0][0] == connector)
            modes = next(m[1] for m in physical if m[0][0] == connector)
            mode = next(m for m in modes if m[6].get('is-current'))
            if (step['logical_position'] != list(group[:2]) or group[2] * 120 != scale
                    or step['logical_size'] != [round(d / group[2]) for d in mode[1:3]]):
                raise RuntimeError('Client and Mutter disagree on output geometry')
            display.focus_for_input()
            bounds = wait_for(lambda: read(previous), 5, 'Missing focus or draft on arrival')
            step.update(pid=app.pid, field=bounds, monitorPixels=list(mode[1:3]), before=previous, focusedBefore=True)
            dump('current.json', step)
            first, area = crop(capture(streams[connector]), step)
            shortcut(display, ord('a'), 0xffe3)
            for char in value:
                tap(display, ord(char))
                time.sleep(.045)
            wait_for(lambda: read(value) == bounds, 5, 'Focused edit was missing or the field moved')
            control('Unsaved changes', ('label',))
            second, new_area = crop(capture(streams[connector]), step)
            if new_area != area or read(value) != bounds or digest(config) != report['settingsBefore']:
                raise RuntimeError('Unexpected client movement or saved edit')
            step['toplevel'] = toplevel(protocol(log.read_text()), surface)
            step.update(changes(first, second), after=value, focusedAfter=True, fieldOnMonitor=area)
            steps.append(step)
            previous = value
            dump('steps.json', steps)
        click('Quit')
        click('Discard and quit')
        report.update(exitCode=app.wait(timeout=12), settingsAfter=digest(config))
        validate(report)
    dump('result.json', report)


if __name__ == '__main__':
    if sys.argv[1:] == ['--session']:
        session()
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('package', type=Path)
        parser.add_argument('output', type=Path)
        parser.add_argument('--revision', required=True)
        args = parser.parse_args()
        result = isolated(args.package.resolve(strict=True), args.output.resolve(), args.revision)
        print(json.dumps({'revision': result['inputs']['revision'], 'desktop': result['desktop'],
                          'scales': [step['scale_120ths'] / 120 for step in result['steps']]}))

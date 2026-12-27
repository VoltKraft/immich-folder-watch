"""Use the visible first-import dialog of the packaged GNOME desktop in the private Flatpak fixture."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from import_desktop import Atspi, GLib, check_alive, checked_start, control_in, holds_file, nodes, saved_files, start_shell, wait_for, watcher_pid
from import_pointer import click_dialog_button
from gi.repository import Gio
from run import sha


def visible(app, log, fragment, timeout=22):
    def find():
        check_alive(app, log)
        try:
            return next((item.get_name() for item in nodes(app.pid) if fragment in (item.get_name() or '')), None)
        except GLib.Error:
            return None
    return wait_for(find, timeout, f'Missing visible text {fragment} in {log.name}')


class DesktopInput:
    """Keep the virtual keyboard on the private Mutter seat across every launch."""
    remote = 'org.gnome.Mutter.RemoteDesktop'

    def __init__(self, stack):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION)
        wait_for(lambda: self.call('org.freedesktop.DBus', '/org/freedesktop/DBus', 'org.freedesktop.DBus',
                                   'NameHasOwner', GLib.Variant('(s)', (self.remote,)))[0],
                 8, 'The private GNOME Shell did not acquire the remote input service')
        self.session, = self.call(self.remote, '/org/gnome/Mutter/RemoteDesktop', self.remote, 'CreateSession')
        self.session_call('Start')
        stack.callback(self.session_call, 'Stop')
        self.key(0xffe1, True)
        self.key(0xffe1, False)

    def call(self, service, path, interface, method, params=None):
        return self.bus.call_sync(service, path, interface, method, params, None, Gio.DBusCallFlags.NONE, 3000, None).unpack()

    def session_call(self, method, params=None):
        return self.call(self.remote, self.session, self.remote+'.Session', method, params)

    def key(self, keysym, down):
        self.session_call('NotifyKeyboardKeysym', GLib.Variant('(ub)', (keysym, down)))

    def overview(self):
        return self.call('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties', 'Get',
                         GLib.Variant('(ss)', ('org.gnome.Shell', 'OverviewActive')))[0]

    def uncover(self):
        if self.overview():
            self.key(0xff1b, True)
            self.key(0xff1b, False)
            wait_for(lambda: not self.overview(), 5, 'GNOME Shell overview still covers the import dialog')
            time.sleep(.35)

    def close_window(self):
        self.uncover()
        self.key(0xffe9, True)
        try:
            self.key(0xffc1, True)
            self.key(0xffc1, False)
        finally:
            self.key(0xffe9, False)

    def press(self, app, log, name):
        self.uncover()
        # Error feedback can move the action row. Read the control again
        # after its new layout has reached the accessibility tree.
        control_in(app, log, name, 'button')
        time.sleep(.32)
        node = control_in(app, log, name, 'button')
        rect = Atspi.Component.get_extents(node, Atspi.CoordType.WINDOW)
        print(log.name, name, node.path, 'bounds:', (rect.x, rect.y, rect.width, rect.height), flush=True)
        assert Atspi.Action.do_action(node, 0), name

def run(root, source, base, stage):
    exe = Path('/portable/immich-folder-watch')
    worker = exe.with_name('immich-folder-watch-worker')
    registry = Path.home()/'.local/share/immich-folder-watch-imports/installed-profile-v1.json'
    default = base.with_name('immich-folder-watch-prototype')
    expected = base if stage == 'installed' else base.with_name(base.name + '-2')
    resuming = stage in ('resume', 'resume-previous')
    result = dict(stage=stage, source=str(source), destination=str(expected))
    with ExitStack() as stack:
        pipe_log = root/('guided-pipewire-' + stage + '.log')
        pipe = checked_start(stack, ['pipewire'], pipe_log)
        wait_for(lambda: check_alive(pipe, pipe_log) or (Path(os.environ['XDG_RUNTIME_DIR'])/'pipewire-0').is_socket(),
                 6, 'The private GNOME capture requires PipeWire')
        checked_start(stack, ['wireplumber'], root/('guided-wireplumber-' + stage + '.log'))
        shell_version = subprocess.check_output(['gnome-shell', '--version'], text=True).split()[-1]
        Gio.Settings.new('org.gnome.shell').set_string('welcome-dialog-last-shown-version', shell_version)
        appearance = Gio.Settings.new('org.gnome.desktop.interface')
        appearance.set_boolean('enable-animations', False)
        appearance.set_boolean('enable-hot-corners', False)
        Gio.Settings.sync()
        start_shell(stack, root, 'gnome-guided-' + stage)
        desktop_input = DesktopInput(stack)
        def press(app, log, name):
            if name == 'Quit':
                desktop_input.press(app, log, name)
            else:
                desktop_input.uncover()
                click_dialog_button(app, root/(log.stem + '-' + name.replace(' ', '-') + '-' + stage +
                                               '-' + str(time.monotonic_ns())), name)

        def prompt(label, dest, resume=False):
            log = root / ('guided-' + label + '.log')
            app = checked_start(stack, [exe], log)
            visible(app, log, 'Finish your .NET profile import?' if resume else 'Import your .NET profile?')
            visible(app, log, str(source))
            visible(app, log, str(dest))
            assert watcher_pid(app, worker) is None
            return app, log

        def quit_app(app, log):
            press(app, log, 'Quit')
            try:
                assert app.wait(timeout=15) == 0
            except subprocess.TimeoutExpired:
                proc = Path('/proc', str(app.pid))
                (root/(log.stem + '-timeout.json')).write_text(json.dumps({
                    'mainWait': (proc/'wchan').read_text(),
                    'watcher': watcher_pid(app, worker),
                    'children': [(t.parent.name, t.read_text()) for t in (proc/'task').glob('*/children') if t.read_text().strip()],
                    'visible': [(n.get_role_name(), n.get_name()) for n in nodes(app.pid) if n.get_name()],
                }, indent=2))
                raise

        def quit_offer(app, log, capture):
            desktop_input.uncover()
            click_dialog_button(app, root/capture, 'Quit')
            try:
                status = app.wait(timeout=5)
                method = 'Quit button'
            except subprocess.TimeoutExpired:
                visible(app, log, 'Import your .NET profile?')
                desktop_input.close_window()
                status = app.wait(timeout=8)
                method = 'Alt+F4 after Quit button'
            assert status == 0
            return method

        if stage == 'installed':
            assert not registry.exists() and not expected.exists() and not default.exists()
            clean_home = root/'clean user'
            clean_home.mkdir(mode=0o700)
            data = clean_home/'.local/share'
            clean_env = dict(os.environ, HOME=str(clean_home), XDG_DATA_HOME=str(data),
                             XDG_CONFIG_HOME=str(clean_home/'.config'))
            clean_log = root/'guided-no-donor.log'
            clean = checked_start(stack, [exe], clean_log, env=clean_env)
            control_in(clean, clean_log, 'Profile opened', 'label')
            quit_app(clean, clean_log)
            result['freshProfile'] = saved_files(data/default.name)
            assert result['freshProfile'] and not (data/registry.parent.name).exists()
            app, log = prompt('installed', expected)
            press(app, log, 'Import profile')
            result['refusal'] = visible(app, log, 'uninstall its Flatpak')
            assert not registry.exists() and not expected.exists() and not default.exists() and not watcher_pid(app, worker)
            press(app, log, 'Continue without importing')
            control_in(app, log, 'Profile opened', 'label')
            subprocess.run([exe], capture_output=True, check=True, timeout=12)
            assert app.poll() is None and not registry.exists() and not expected.exists()
            quit_app(app, log)
            result['separateDefault'] = saved_files(default)
            assert result['separateDefault']
        else:
            default_before = saved_files(default)
            assert default_before
            if stage == 'confirm':
                assert not base.exists() and not registry.exists()
                app, log = prompt('cancel', base)
                assert app.poll() is None and not watcher_pid(app, worker) and not registry.exists()
                result['cancelAction'] = quit_offer(app, log, 'cancel-import')
                assert not base.exists() and not registry.exists() and saved_files(default) == default_before
                app, log = prompt('changed-donor', base)
                subprocess.run([exe], capture_output=True, check=True, timeout=12)
                assert app.poll() is None and not watcher_pid(app, worker) and not registry.exists()
                config = source/'config.yaml'
                retained = source.with_name('before-confirmation.yaml')
                config.rename(retained)
                try:
                    config.write_bytes(retained.read_bytes())
                    assert not config.samefile(retained)
                    press(app, log, 'Import profile')
                    result['changedDonor'] = visible(app, log, 'source or destination changed')
                    assert not base.exists() and not registry.exists() and not watcher_pid(app, worker)
                finally:
                    retained.replace(config)
                result['changedDonorExit'] = quit_offer(app, log, 'changed-donor-quit')
                app, log = prompt('occupied', base)
                base.mkdir(mode=0o700)
                witness = base / 'keep.txt'
                witness.write_bytes(b'pre-existing user data')
                original = (witness.stat().st_ino, sha(witness))
                press(app, log, 'Import profile')
                result['occupied'] = visible(app, log, 'Existing profiles are preserved')
                assert not registry.exists() and not expected.exists() and list(base.iterdir()) == [witness]
                desktop_input.uncover()
                click_dialog_button(app, root/'occupied-review', 'Review paths again')
                try:
                    visible(app, log, str(expected), timeout=5)
                    result['reviewAction'] = 'Review paths again'
                except TimeoutError:
                    visible(app, log, 'Existing profiles are preserved')
                    desktop_input.close_window()
                    assert app.wait(timeout=8) == 0
                    assert not expected.exists() and not registry.exists()
                    app, log = prompt('occupied-after-restart', expected)
                    result['reviewAction'] = 'Alt+F4 and ordinary restart after Review paths again'
                visible(app, log, str(source))
                assert original == (witness.stat().st_ino, sha(witness))
            else:
                assert resuming and registry.is_file() and not expected.exists()
                other_log = root/('guided-live-separate-profile-' + stage + '.log')
                other = checked_start(stack, [exe, '--profile', default], other_log)
                control_in(other, other_log, 'Profile opened', 'label')
                app, log = prompt(stage, expected, resume=True)
            assert not expected.exists() and saved_files(default) == default_before
            press(app, log, 'Finish import' if resuming else 'Import profile')
            result['scan'] = control_in(app, log, '0 uploaded  ·  0 downloaded  ·  1 unchanged', 'label').get_name()
            result['clock'] = control_in(app, log, 'Last successful sync:', 'label').get_name()
            watcher = wait_for(lambda: watcher_pid(app, worker), 12, 'Missing watcher in the original editor process')
            assert holds_file(watcher, expected/'active/sync-state.db')
            record = json.loads(registry.read_bytes())
            assert record == json.loads((expected/'legacy-import.json').read_bytes()) and record['destination'] == str(expected)
            subprocess.run([exe], capture_output=True, check=True, timeout=12)
            assert watcher_pid(app, worker) == watcher and saved_files(default) == default_before
            quit_app(app, log)
            if resuming:
                assert other.poll() is None
                quit_app(other, other_log)
                result['separateEditorPid'] = other.pid
            result.update(pid=app.pid, watcher=watcher, receiptSha256=sha(registry), separateDefault=default_before)
    (root / ('guided-' + stage + '.json')).write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    run(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4])

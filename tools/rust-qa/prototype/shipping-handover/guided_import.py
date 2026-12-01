"""Use the visible first-import dialog of the packaged GNOME desktop in the private Flatpak fixture."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys
import time

from import_desktop import Atspi, GLib, check_alive, checked_start, control_in, holds_file, nodes, saved_files, start_shell, wait_for, watcher_pid
from gi.repository import Gio
from run import sha


def visible(app, log, fragment):
    def find():
        check_alive(app, log)
        try:
            return next((item.get_name() for item in nodes(app.pid) if fragment in (item.get_name() or '')), None)
        except GLib.Error:
            return None
    return wait_for(find, 22, f'Missing visible text {fragment} in {log.name}')


def press(app, log, name):
    node = control_in(app, log, name, 'button')
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    def call(dest, path, interface, method, params=None):
        return bus.call_sync(dest, path, interface, method, params, None, Gio.DBusCallFlags.NONE, 3000, None).unpack()
    def overview():
        return call('org.gnome.Shell', '/org/gnome/Shell', 'org.freedesktop.DBus.Properties', 'Get',
                    GLib.Variant('(ss)', ('org.gnome.Shell', 'OverviewActive')))[0]
    covered = overview()
    if covered:
        remote = 'org.gnome.Mutter.RemoteDesktop'
        session, = call(remote, '/org/gnome/Mutter/RemoteDesktop', remote, 'CreateSession')
        try:
            call(remote, session, remote+'.Session', 'Start')
            for down in (True, False):
                call(remote, session, remote+'.Session', 'NotifyKeyboardKeysym', GLib.Variant('(ub)', (0xff1b, down)))
            wait_for(lambda: not overview(), 5, 'GNOME Shell overview still covers the import dialog')
            time.sleep(.35)
        finally:
            call(remote, session, remote+'.Session', 'Stop')
    rect = Atspi.Component.get_extents(node, Atspi.CoordType.WINDOW)
    print(log.name, name, 'overview:', covered, 'bounds:', (rect.x, rect.y, rect.width, rect.height), flush=True)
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
        start_shell(stack, root, 'gnome-guided-' + stage)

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
                quit_app(app, log)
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
                quit_app(app, log)
                app, log = prompt('occupied', base)
                base.mkdir(mode=0o700)
                witness = base / 'keep.txt'
                witness.write_bytes(b'pre-existing user data')
                original = (witness.stat().st_ino, sha(witness))
                press(app, log, 'Import profile')
                result['occupied'] = visible(app, log, 'Existing profiles are preserved')
                assert not registry.exists() and not expected.exists() and list(base.iterdir()) == [witness]
                press(app, log, 'Review paths again')
                visible(app, log, str(expected))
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

"""Open the imported profile twice under GNOME and observe its actual worker through the UI."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path[:0] = ['/gui-qa', '/driver', '/app']
from desktop_input import nodes, Atspi, GLib
from run import sha
from session import checked_start, check_alive, wait_for


def trial(profile, added):
    root = added.parent.parent
    exe = Path('/portable/immich-folder-watch')
    worker = exe.with_name('immich-folder-watch-worker')
    reports = []
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
    os.environ['WAYLAND_DISPLAY'] = 'ifw-import-test'
    socket = Path(os.environ['XDG_RUNTIME_DIR']) / os.environ['WAYLAND_DISPLAY']
    with ExitStack() as stack:
        shell_log = root / 'gnome-shell.log'
        shell = checked_start(stack, ['gnome-shell', '--wayland', '--headless', '--no-x11', '--virtual-monitor=1024x768',
                                      '--wayland-display=' + socket.name], shell_log)
        wait_for(lambda: check_alive(shell, shell_log) or socket.is_socket(), 18, 'GNOME did not open its Wayland socket')
        subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.a11y.Bus', '--object-path', '/org/a11y/bus',
                        '--method', 'org.freedesktop.DBus.Properties.Set', 'org.a11y.Status', 'IsEnabled', '<true>'], check=True)
        for start in range(2):
            log = root / f'rust-desktop-{start + 1}.log'
            app = checked_start(stack, [str(exe), '--profile', str(profile)], log)

            def find_control(name, role):
                check_alive(app, log)
                try:
                    return next((node for node in nodes(app.pid) if node.get_role_name() == role
                                 and node.get_name().startswith(name)), None)
                except GLib.Error:
                    return None

            def control(name, role):
                return wait_for(lambda: find_control(name, role), 22, f'Missing {role} {name} on GNOME start {start + 1}')

            control('Stop watching', 'button')
            unchanged = start + 1
            first_report = control(f'0 uploaded  ·  0 downloaded  ·  {unchanged} unchanged', 'label').get_name()
            def watcher_pid():
                for child_list in Path(f'/proc/{app.pid}/task').glob('*/children'):
                    try:
                        for pid in child_list.read_text().split():
                            proc = Path('/proc', pid)
                            if worker.samefile(proc / 'exe') and b'watch' in (proc / 'cmdline').read_bytes().split(b'\0'):
                                return int(pid)
                    except FileNotFoundError:
                        continue
                return None

            watcher = wait_for(watcher_pid, 8, 'The packaged GUI has no native watch child')
            if start == 0:
                added.write_bytes(b'original uploaded by the Rust desktop after switching\n')
                control('1 uploaded', 'label')
            assert Atspi.Action.do_action(control('Quit', 'button'), 0)
            assert app.wait(timeout=15) == 0 and not Path(f'/proc/{watcher}').exists()
            reports.append(dict(pid=app.pid, watcherPid=watcher, initialScan=first_report, exit=app.returncode))
    result = dict(gnome=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(), protocol='Wayland',
                  guiSha256=sha(exe), workerSha256=sha(worker), sessions=reports)
    (root / 'gnome.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    trial(Path(sys.argv[1]), Path(sys.argv[2]))

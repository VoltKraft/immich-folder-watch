"""Open the imported profile twice under GNOME and observe its actual worker through the UI."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.path[:0] = ['/gui-qa', '/driver', '/app']
from desktop_input import nodes, Atspi, GLib
from run import sha
from session import checked_start, check_alive, wait_for


def holds_file(pid, path):
    expected = path.stat()
    for fd in Path(f'/proc/{pid}/fd').iterdir():
        try:
            if os.path.samestat(expected, fd.stat()):
                return True
        except FileNotFoundError:
            continue
    return False


def control_in(app, log, name, role):
    roles = (role,) if isinstance(role, str) else role
    # Ubuntu 24.04 calls AT-SPI role 43 "push button".
    if 'button' in roles:
        roles = (*roles, 'push button')

    def find():
        check_alive(app, log)
        try:
            return next((node for node in nodes(app.pid) if node.get_role_name() in roles
                         and node.get_name().startswith(name)), None)
        except GLib.Error:
            return None

    return wait_for(find, 22, f'Missing {role} {name} in {log.name}')


def watcher_pid(app, worker):
    for child_list in Path(f'/proc/{app.pid}/task').glob('*/children'):
        try:
            children = child_list.read_text().split()
        except (FileNotFoundError, ProcessLookupError):
            continue
        for pid in children:
            try:
                proc = Path('/proc', pid)
                if worker.samefile(proc / 'exe') and b'watch' in (proc / 'cmdline').read_bytes().split(b'\0'):
                    return int(pid)
            except (FileNotFoundError, ProcessLookupError):
                # Short-lived children can exit between the task listing and either procfs read.
                continue
    return None


def saved_files(profile):
    if not profile.exists():
        return None
    files = [profile/'active'/name for name in ('config.yaml', 'sync-state.db')]
    return {p.name: (p.stat().st_ino, sha(p)) for p in files}


def login_command(app, log, exe, worker, profile):
    from gi.repository import GioUnix
    tabs = ('button', 'toggle button', 'radio button', 'check box')
    settings = control_in(app, log, 'Settings', tabs)
    assert Atspi.Action.do_action(settings, 0)
    control = control_in(app, log, 'Start in background at login', 'check box')
    entry = Path(os.environ.get('XDG_CONFIG_HOME', Path.home()/'.config')) / 'autostart/immich-folder-watch-prototype.desktop'
    assert not entry.exists() and Atspi.Action.do_action(control, 0)
    wait_for(entry.is_file, 10, 'Missing GNOME login entry for the imported profile')
    info = GioUnix.DesktopAppInfo.new_from_filename(str(entry))
    parsed, args = GLib.shell_parse_argv(info.get_commandline())
    selected = json.loads(subprocess.check_output([worker, 'select-profile']))
    assert parsed and args == [str(exe), '--background', '--profile', str(profile), '--expect-profile', selected['selection']]
    assert Atspi.Action.do_action(control_in(app, log, 'Overview', tabs), 0)
    return args


def damaged_selection(stack, exe, worker, root, profile, default, login):
    """Keep the original handles and contents verifiable while the saved path is missing."""
    claim = Path.home() / '.local/share/immich-folder-watch-imports/installed-profile-v1.json'
    receipt = (claim.stat().st_ino, sha(claim))
    default_at_start = saved_files(default)
    selected = json.loads(subprocess.check_output([worker, 'select-profile']))
    assert selected['path'] == str(profile) and len(selected['selection']) == 64
    held = profile.with_name('import temporarily moved')
    profile.rename(held)
    log = root / 'missing-import.log'
    app = checked_start(stack, login, log)
    try:
        retry = control_in(app, log, 'Try again', 'button')
        assert saved_files(default) == default_at_start and not profile.exists() and watcher_pid(app, worker) is None
        # A user can still explicitly open a distinct profile in the same login session.
        other_log = root / 'explicit-default.log'
        other = checked_start(stack, [exe, '--profile', default], other_log)
        control_in(other, other_log, 'Profile opened', 'label')
        assert Atspi.Action.do_action(control_in(other, other_log, 'Quit', 'button'), 0)
        assert other.wait(timeout=15) == 0
        before = saved_files(default)
        assert before and (default_at_start is None or default_at_start == before)
        # A queued worker action must reject another valid profile at the elected path.
        shutil.copytree(default, profile)
        try:
            copied = {p.name: sha(p) for p in (profile/'active').iterdir() if p.is_file()}
            attempt = subprocess.run([worker, '--profile', profile, '--expect-profile', selected['selection'], 'describe'],
                                     capture_output=True, timeout=12)
            assert attempt.returncode != 0 and not attempt.stdout and json.loads(attempt.stderr)['error']
            assert copied == {p.name: sha(p) for p in (profile/'active').iterdir() if p.is_file()}
        finally:
            profile.rename(profile.with_name('retained substituted profile'))
    finally:
        held.rename(profile)
    assert Atspi.Action.do_action(retry, 0)
    control_in(app, log, '0 uploaded  ·  0 downloaded  ·  2 unchanged', 'label')
    watcher = wait_for(lambda: watcher_pid(app, worker), 12, 'Watcher after restoring the imported directory')
    assert holds_file(watcher, profile / 'active/sync-state.db')
    assert Atspi.Action.do_action(control_in(app, log, 'Quit', 'button'), 0) and app.wait(timeout=15) == 0
    assert before == saved_files(default)
    original_claim = claim.with_suffix('.retained')
    claim.rename(original_claim)
    broken = root / 'malformed-claim.log'
    try:
        claim.write_bytes(b'{')
        invalid = checked_start(stack, [exe], broken)
        control_in(invalid, broken, 'Try again', 'button')
        assert watcher_pid(invalid, worker) is None and claim.read_bytes() == b'{'
        assert Atspi.Action.do_action(control_in(invalid, broken, 'Quit', 'button'), 0)
        assert invalid.wait(timeout=15) == 0
    finally:
        original_claim.replace(claim)
    clean_log = root / 'existing-default.log'
    reopened = checked_start(stack, [exe], clean_log)
    control_in(reopened, clean_log, '0 uploaded  ·  0 downloaded  ·  2 unchanged', 'label')
    after = watcher_pid(reopened, worker)
    assert after and holds_file(after, profile / 'active/sync-state.db')
    assert Atspi.Action.do_action(control_in(reopened, clean_log, 'Quit', 'button'), 0)
    assert reopened.wait(timeout=15) == 0
    assert before == saved_files(default)
    assert receipt == (claim.stat().st_ino, sha(claim))
    return dict(missingTargetCreatedNothing=True, refusedSubstitutedProfile=attempt.returncode,
                explicitDefaultPid=other.pid,
                retryPid=app.pid, retryWatcher=watcher, malformedClaimExit=invalid.returncode,
                ordinaryWithExistingDefaultPid=reopened.pid, ordinaryWithExistingDefaultWatcher=after,
                defaultUntouched=before, claimUntouched=receipt)


def start_shell(stack, root, name):
    os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = os.environ['DBUS_SESSION_BUS_ADDRESS']
    os.environ['WAYLAND_DISPLAY'] = 'ifw-import-test'
    socket = Path(os.environ['XDG_RUNTIME_DIR']) / os.environ['WAYLAND_DISPLAY']
    shell_log = root / (name + '.log')
    shell = checked_start(stack, ['gnome-shell', '--wayland', '--headless', '--no-x11', '--virtual-monitor=1024x768',
                                  '--wayland-display=' + socket.name], shell_log)
    wait_for(lambda: check_alive(shell, shell_log) or socket.is_socket(), 18, 'GNOME did not open its Wayland socket')
    subprocess.run(['gdbus', 'call', '--session', '--dest', 'org.a11y.Bus', '--object-path', '/org/a11y/bus',
                    '--method', 'org.freedesktop.DBus.Properties.Set', 'org.a11y.Status', 'IsEnabled', '<true>'], check=True)


def trial(profile, added, ordinary=False, guided=False, disable_login=False):
    root = added.parent.parent
    exe = Path('/portable/immich-folder-watch')
    worker = exe.with_name('immich-folder-watch-worker')
    reports = []
    login = None
    login_entry_before_return = None
    with ExitStack() as stack:
        start_shell(stack, root, 'gnome-shell')
        explicit = ['--profile', str(profile)]
        default = Path(os.environ.get('XDG_DATA_HOME', Path.home() / '.local/share')) / 'immich-folder-watch-prototype'
        default_at_start = saved_files(default)
        if ordinary:
            assert (default_at_start is not None) == guided
        for start in range(2):
            log = root / f'rust-desktop-{start + 1}.log'
            arguments = ([] if start == 0 else ['--background']) if ordinary else explicit
            app = checked_start(stack, [str(exe), *arguments], log)

            def control(name, role):
                return control_in(app, log, name, role)

            def active_or_wrong_profile():
                if ordinary and (default.exists() != (default_at_start is not None)):
                    raise AssertionError('The ordinary editor created the default profile after a confirmed import')
                return watcher_pid(app, worker)

            watcher = wait_for(active_or_wrong_profile, 18, 'The packaged GUI has no native watch child')
            if ordinary:
                # Foreground activations from both spellings must reach the running instance.
                for args in ([], explicit):
                    subprocess.run([exe, *args], check=True, timeout=12, capture_output=True)
                    assert app.poll() is None and watcher_pid(app, worker) == watcher and saved_files(default) == default_at_start
                database = profile / 'active/sync-state.db'
                wait_for(lambda: holds_file(watcher, database), 5, 'The watcher did not hold the imported database')
            control('Stop watching', 'button')
            unchanged = start + 1
            first_report = control(f'0 uploaded  ·  0 downloaded  ·  {unchanged} unchanged', 'label').get_name()
            clock = control('Last successful sync:', 'label').get_name()
            if start == 0:
                added.write_bytes(b'original uploaded by the Rust desktop after switching\n')
                control('1 uploaded', 'label')
                if ordinary:
                    login = login_command(app, log, exe, worker, profile)
            elif disable_login:
                entry = Path(os.environ.get('XDG_CONFIG_HOME', Path.home()/'.config')) / 'autostart/immich-folder-watch-prototype.desktop'
                assert login and entry.is_file()
                login_entry_before_return = entry.read_bytes().decode('utf-8')
                assert Atspi.Action.do_action(control('Settings', ('button', 'toggle button', 'radio button')), 0)
                check = control('Start in background at login', 'check box')
                assert check.get_state_set().contains(Atspi.StateType.CHECKED) and Atspi.Action.do_action(check, 0)
                wait_for(lambda: not entry.exists(), 8, 'The previous Rust login entry still exists')
            assert Atspi.Action.do_action(control('Quit', 'button'), 0)
            assert app.wait(timeout=15) == 0 and not Path(f'/proc/{watcher}').exists()
            reports.append(dict(pid=app.pid, watcherPid=watcher, arguments=arguments,
                                clock=clock, initialScan=first_report, exit=app.returncode))
        recovery = damaged_selection(stack, exe, worker, root, profile, default, login) if ordinary else None
    result = dict(gnome=subprocess.check_output(['gnome-shell', '--version'], text=True).strip(), protocol='Wayland',
                  guiSha256=sha(exe), workerSha256=sha(worker), sessions=reports, launchRecovery=recovery,
                  loginCommand=login, disabledLoginBeforeReturn=disable_login, loginEntryBeforeReturn=login_entry_before_return)
    (root / 'gnome.json').write_text(json.dumps(result, indent=2) + '\n')


if __name__ == '__main__':
    trial(Path(sys.argv[1]), Path(sys.argv[2]), '--ordinary-launch' in sys.argv[3:], '--guided-import' in sys.argv[3:],
          '--disable-login-before-return' in sys.argv[3:])

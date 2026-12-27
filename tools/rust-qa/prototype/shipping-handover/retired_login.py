"""Verify login-entry retirement through Settings in the ordinary GNOME editor."""
import hashlib
import os
from pathlib import Path
import subprocess

from guided_import import visible
from import_desktop import Atspi, GLib, check_alive, checked_start, control_in, holds_file, login_command, nodes, wait_for, watcher_pid


def settings_without(app, log, absent, present):
    stable = 0
    def settled():
        nonlocal stable
        check_alive(app, log)
        try:
            labels = {n.get_name() for n in nodes(app.pid) if n.get_process_id() == app.pid}
        except GLib.Error as error:
            if error.domain != 'atspi_error' or error.message not in (
                    'The application no longer exists', 'Process is defunct',
                    "Unknown interface 'org.a11y.atspi.Accessible'"):
                raise
            stable = 0
            return False
        stable = stable + 1 if present in labels and absent not in labels else 0
        return stable >= 2
    wait_for(settled, 12, f'Settings did not retain {present} and dismiss {absent} in {log.name}')


def observe(root, stack, seat, launch, quit_editor, exe, worker, previous, destination, selection, gui, count):
    entry = Path(os.environ.get('XDG_CONFIG_HOME', Path.home()/'.config')) / 'autostart/immich-folder-watch-prototype.desktop'
    prior = gui['loginEntryBeforeReturn'].encode('utf-8')
    with entry.open('xb') as entry_file:
        entry_file.write(prior)
    entry.chmod(0o600)
    def fingerprint():
        return [entry.stat().st_ino, hashlib.sha256(entry.read_bytes()).hexdigest()]

    def page(app, log, name):
        tab = control_in(app, log, name, ('button', 'toggle button', 'radio button', 'check box'))
        assert Atspi.Action.do_action(tab, 0)

    action = 'Remove previous login entry'
    def prompt(app, log):
        seat.press(app, log, action)
        assert visible(app, log, 'Remove login entry for the previous profile?')
        assert visible(app, log, str(previous)) == str(previous)

    def fresh_entry(data):
        replacement = entry.with_name('replacement.desktop')
        with replacement.open('xb') as stream:
            stream.write(data)
        replacement.chmod(0o600)
        replacement.replace(entry)
        return fingerprint()

    app, log = launch('former-login')
    page(app, log, 'Settings')
    original = fingerprint()
    prompt(app, log)
    seat.press(app, log, 'Keep login entry')
    settings_without(app, log, 'Keep login entry', action)
    assert fingerprint() == original
    prompt(app, log)
    independent = fresh_entry(prior)
    assert independent[0] != original[0] and independent[1] == original[1]
    seat.press(app, log, 'Remove login entry')
    seat.press(app, log, 'Check login startup again')
    assert fingerprint() == independent
    prompt(app, log)
    foreign = fresh_entry(b'[Desktop Entry]\nType=Application\nName=Independent login test\nExec=/usr/bin/false\n')
    assert foreign[0] != independent[0]
    seat.press(app, log, 'Remove login entry')
    control_in(app, log, 'Check login startup again', 'button')
    assert fingerprint() == foreign
    quit_editor(app, log)

    app, log = launch('foreign-login')
    page(app, log, 'Settings')
    control_in(app, log, 'Check login startup again', 'button')
    settings_without(app, log, action, 'Check login startup again')
    assert fingerprint() == foreign
    restored = fresh_entry(prior)
    page(app, log, 'Overview')
    control_in(app, log, 'Stop watching', 'button')
    page(app, log, 'Settings')
    prompt(app, log)
    rechecked = app.pid
    assert restored[1] == original[1]
    seat.press(app, log, 'Remove login entry')
    wait_for(lambda: not entry.exists(), 10, 'Confirmed previous GNOME login entry survived removal')
    control_in(app, log, 'Start in background at login', 'check box')
    current = login_command(app, log, exe, worker, destination)
    assert current[-1] == selection and current != gui['loginCommand']
    registered = fingerprint()
    quit_editor(app, log)

    log = root/'repeat-current-login.log'
    app = checked_start(stack, current, log)
    watcher = wait_for(lambda: watcher_pid(app, worker), 15, 'The newly registered GNOME login did not start its watcher')
    wait_for(lambda: holds_file(watcher, destination/'active/sync-state.db'), 8, 'The login watcher did not open the new database')
    subprocess.run([exe], check=True, timeout=12, capture_output=True)
    scan = control_in(app, log, f'0 uploaded  ·  0 downloaded  ·  {count} unchanged', 'label').get_name()
    page(app, log, 'Settings')
    check = control_in(app, log, 'Start in background at login', 'check box')
    assert check.get_state_set().contains(Atspi.StateType.CHECKED) and fingerprint() == registered
    settings_without(app, log, action, 'Start in background at login')
    assert watcher_pid(app, worker) == watcher
    assert Atspi.Action.do_action(control_in(app, log, 'Start in background at login', 'check box'), 0)
    wait_for(lambda: not entry.exists(), 10, 'Current GNOME login setting stayed enabled')
    quit_editor(app, log)
    return dict(previous=str(previous), cancelled=original, refusedIdenticalCopy=independent, refusedReplacement=foreign, reconfirmed=restored,
                sameEditorRecheckPid=rechecked, current=registered, currentLoginCommand=current, loginScan=scan, watcherPid=watcher)

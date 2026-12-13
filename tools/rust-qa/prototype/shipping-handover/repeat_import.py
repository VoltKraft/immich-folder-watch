"""Import the history written by a returning signed .NET desktop through the ordinary GNOME launcher."""
from contextlib import closing, ExitStack
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys


def stopped_profile(directory):
    paths = [directory / 'config.yaml', *sorted(directory.glob('sync-state.db*'))]
    return {p.name: [p.stat().st_ino, hashlib.sha256(p.read_bytes()).hexdigest()] for p in paths}


def tree_files(root):
    return {p.relative_to(root).as_posix(): [p.stat().st_ino, hashlib.sha256(p.read_bytes()).hexdigest()]
            for p in sorted(root.rglob('*')) if p.is_file()}


def tree_signature(root, files):
    return {'files': len(files), 'rootInode': root.stat().st_ino,
            'sha256': hashlib.sha256(json.dumps(files, sort_keys=True).encode()).hexdigest()}


def verify_login(imported):
    gui, repeated = imported['gnome'], imported['repeatImport']
    login = repeated['retiredLogin']
    old_sha = hashlib.sha256(gui['loginEntryBeforeReturn'].encode()).hexdigest()
    former, copy, foreign, restored, current = [login[k] for k in (
        'cancelled', 'refusedIdenticalCopy', 'refusedReplacement', 'reconfirmed', 'current')]
    assert gui['disabledLoginBeforeReturn'] and repeated['loginDisabledAtReturn']
    assert old_sha == former[1] == copy[1] == restored[1] and former[0] != copy[0] != foreign[0]
    assert len({foreign[1], current[1], old_sha}) == 3 and all(item[0] > 0 for item in (former, copy, foreign, restored, current))
    assert gui['loginCommand'] == ['/portable/immich-folder-watch', '--background', '--profile',
                                  repeated['previousDestination'], '--expect-profile', repeated['previousClaimSha256']]
    assert login['previous'] == repeated['previousDestination']
    assert login['currentLoginCommand'] == [*gui['loginCommand'][:3], repeated['destination'],
                                            '--expect-profile', repeated['successorClaimSha256']]
    assert login['sameEditorRecheckPid'] and login['watcherPid']
    assert login['loginScan'] == repeated['reopenedScan'] and '4 unchanged' in login['loginScan']
    return login


def run(root, donor, previous, fourth, mode, donor_ids):
    from guided_import import DesktopInput, visible
    from import_desktop import check_alive, checked_start, control_in, holds_file, nodes, start_shell, wait_for, watcher_pid
    from import_pointer import click_dialog_button
    from gi.repository import Gio

    exe = Path('/portable/immich-folder-watch')
    worker = exe.with_name('immich-folder-watch-worker')
    registry = Path(os.environ.get('XDG_DATA_HOME', Path.home()/'.local/share')) / 'immich-folder-watch-imports/installed-profile-v1.json'
    old_record = registry.read_bytes()
    old_claim_id = registry.stat().st_ino
    old_token = hashlib.sha256(old_record).hexdigest()
    link = registry.with_name('successor-' + old_token + '.json')
    fence = previous / 'active/settings-transactions'
    old_active = stopped_profile(previous / 'active')
    assert json.loads(old_record)['destination'] == str(previous)
    assert not link.exists() and not fence.exists()
    observed = subprocess.run([worker, 'select-profile', '--offer-import'], capture_output=True, timeout=20)
    report = {'mode': mode, 'previousDestination': str(previous), 'source': str(donor)}
    with ExitStack() as stack:
        log = root / 'repeat-pipewire.log'
        pipe = checked_start(stack, ['pipewire'], log)
        wait_for(lambda: check_alive(pipe, log) or (Path(os.environ['XDG_RUNTIME_DIR'])/'pipewire-0').is_socket(),
                 8, 'The private GNOME capture requires PipeWire')
        checked_start(stack, ['wireplumber'], root / 'repeat-wireplumber.log')
        version = subprocess.check_output(['gnome-shell', '--version'], text=True).split()[-1]
        Gio.Settings.new('org.gnome.shell').set_string('welcome-dialog-last-shown-version', version)
        appearance = Gio.Settings.new('org.gnome.desktop.interface')
        appearance.set_boolean('enable-animations', False)
        appearance.set_boolean('enable-hot-corners', False)
        Gio.Settings.sync()
        start_shell(stack, root, 'gnome-repeat-shell')
        seat = DesktopInput(stack)
        def launch(name):
            log = root / ('repeat-' + name + '.log')
            return checked_start(stack, [exe], log), log

        def quit_editor(app, log):
            seat.press(app, log, 'Quit')
            assert app.wait(timeout=12) == 0

        def unchanged_claim():
            assert registry.read_bytes() == old_record and registry.stat().st_ino == old_claim_id
            assert stopped_profile(previous/'active') == old_active

        if mode == 'blocked-control':
            if observed.returncode:
                report['oldSelection'] = json.loads(observed.stderr)['error']
            else:
                selection = json.loads(observed.stdout)
                assert 'importOffer' not in selection and selection['path'] == str(previous)
                report['oldSelection'] = selection['path']
            app, log = launch('blocked-control')
            report['visibleError'] = visible(app, log, 'changed since handover')
            assert watcher_pid(app, worker) is None
            assert not any(n.get_name() == 'Import updated profile' for n in nodes(app.pid))
            quit_editor(app, log)
            unchanged_claim()
            assert not link.exists() and not fence.exists()
        else:
            assert observed.returncode == 0, observed.stderr
            offer = json.loads(observed.stdout)['importOffer']
            assert offer['source'] == str(donor) and offer['previousDestination'] == str(previous) and not offer['resume']
            destination = Path(offer['destination'])
            assert destination.is_absolute() and destination != previous and not destination.exists()
            report['destination'] = str(destination)
            def prompt(name):
                app, log = launch(name)
                for label in ('Import the updated .NET profile?', 'Previous Rust profile', str(previous), 'Existing .NET profile',
                              str(donor), 'Rust profile destination', str(destination)):
                    assert visible(app, log, label) == label
                assert watcher_pid(app, worker) is None and not destination.exists()
                assert not any(n.get_name() == 'Continue without importing' for n in nodes(app.pid))
                return app, log
            app, log = prompt('cancel')
            seat.uncover()
            click_dialog_button(app, root/'repeat-cancel-click', 'Quit')
            try:
                assert app.wait(timeout=5) == 0
            except subprocess.TimeoutExpired:
                visible(app, log, 'Import the updated .NET profile?')
                seat.close_window()
                assert app.wait(timeout=8) == 0
                report['cancelFallback'] = 'Alt+F4'
            unchanged_claim()
            assert not destination.exists() and not link.exists() and not fence.exists()
            # Simulate interruption between creation of a private directory
            # and the first receipt. Retain the exact directory outside XDG data.
            stage = destination.with_name('ifw-import-42-314')
            stage.mkdir(mode=0o700)
            identity = stage.stat().st_ino
            app, log = launch('unregistered')
            message = 'An unregistered copy interrupted the profile switch.'
            assert visible(app, log, message) == message
            assert visible(app, log, str(stage)) == str(stage)
            advice = visible(app, log, 'Keep the copy.')
            assert 'Quit both applications' in advice and 'outside the data folder' in advice
            assert watcher_pid(app, worker) is None
            quit_editor(app, log)
            unchanged_claim()
            assert not destination.exists() and not link.exists() and not fence.exists()
            held = Path.home() / 'unregistered-copy'
            assert not held.exists() and not any(stage.iterdir())
            stage.rename(held)
            assert held.stat().st_ino == identity != 0
            report['unregisteredCopy'] = dict(path=str(stage), retainedInode=identity, advice=advice)
            app, log = prompt('confirm')
            seat.uncover()
            click_dialog_button(app, root/'repeat-confirm-click', 'Import updated profile')
            report['initialScan'] = control_in(app, log, f'0 uploaded  ·  0 downloaded  ·  {len(donor_ids)} unchanged', 'label').get_name()
            report['initialClock'] = control_in(app, log, 'Last successful sync:', 'label').get_name()
            first = wait_for(lambda: watcher_pid(app, worker), 12, 'Missing watcher in the newly confirmed editor')
            db = destination/'active/sync-state.db'
            assert holds_file(first, db)
            unchanged_claim()
            new_record = link.read_bytes()
            new_claim_id = link.stat().st_ino
            from successor_reservation import offline_trial, reservation_index
            report['indexBefore'] = reservation_index(link)
            claim = json.loads(new_record)
            assert claim == json.loads((destination/'legacy-import.json').read_bytes()) and claim['destination'] == str(destination)
            assert claim['previousSelection'] == old_token and claim['previousDestination'] == str(previous)
            assert claim['retainedDestinations'] == [str(previous)]
            assert claim['sourceGeneration'] != json.loads(old_record)['sourceGeneration']
            assert json.loads(fence.read_bytes()) == {'format': 'ifw-retired-import-v1', 'successor': claim}
            with closing(sqlite3.connect(db.as_uri()+'?mode=ro', uri=True)) as reader:
                persisted = reader.execute('SELECT asset_id FROM sync_entries ORDER BY rowid').fetchall()
            report['beforeNewArrival'] = [row[0] for row in persisted]
            assert report['beforeNewArrival'] == donor_ids
            fourth.write_bytes(b'Fourth original uploaded by Rust after importing again.\n')
            control_in(app, log, '1 uploaded', 'label')
            quit_editor(app, log)
            assert not Path('/proc', str(first)).exists()
            report['offlineReservations'] = offline_trial(worker, link, previous, destination)
            reopened, log = launch('reopened')
            report['reopenedScan'] = control_in(reopened, log, f'0 uploaded  ·  0 downloaded  ·  {len(donor_ids)+1} unchanged', 'label').get_name()
            report['reopenedClock'] = control_in(reopened, log, 'Last successful sync:', 'label').get_name()
            assert held.stat().st_ino == identity and not any(held.iterdir())
            next_worker = wait_for(lambda: watcher_pid(reopened, worker), 12, 'Ordinary launch did not reopen the updated generation')
            assert next_worker != first and holds_file(next_worker, db)
            quit_editor(reopened, log)
            assert not Path('/proc', str(next_worker)).exists()
            gui = json.loads((root/'gnome.json').read_bytes())
            if gui['loginCommand']:
                assert gui['disabledLoginBeforeReturn'] and gui['loginCommand'][-1] == old_token
                stale_log = root/'repeat-stale-login.log'
                stale = checked_start(stack, gui['loginCommand'], stale_log)
                report['staleLoginMessage'] = visible(stale, stale_log, 'reserved for an earlier import')
                assert watcher_pid(stale, worker) is None
                quit_editor(stale, stale_log)
                from retired_login import observe as observe_login
                report['retiredLogin'] = observe_login(root, stack, seat, launch, quit_editor, exe, worker, previous,
                                                       destination, hashlib.sha256(new_record).hexdigest(), gui, len(donor_ids)+1)
            unchanged_claim()
            assert link.stat().st_ino == new_claim_id and link.read_bytes() == new_record
            report['indexAfter'] = reservation_index(link)
            report.update(watcherPids=[first, next_worker], reviewedAgainAfterCancel=True,
                          previousClaimSha256=old_token, successorClaim=link.name,
                          successorClaimSha256=hashlib.sha256(new_record).hexdigest(),
                          retirementFenceSha256=hashlib.sha256(fence.read_bytes()).hexdigest())
    (root/'repeat-import.json').write_text(json.dumps(report, indent=2)+'\n')


if __name__ == '__main__':
    run(*(Path(arg) for arg in sys.argv[1:5]), sys.argv[5], sys.argv[6:])

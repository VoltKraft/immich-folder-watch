"""Export an imported profile from the open GNOME desktop for its signed .NET predecessor."""
from contextlib import closing, ExitStack
import hashlib
import json
from pathlib import Path
import sqlite3
import sys


ORIGINAL = b'New original waiting for the final Rust scan before returning to .NET.\n'
NAME = 'before-return.jpg'


def export_peer(base, root):
    class ReturnPeer(base):
        def accept_original(self, body):
            if body == ORIGINAL and (root / 'refuse-final-upload').exists():
                with (root / 'refused-originals.log').open('a') as log:
                    print(hashlib.sha256(body).hexdigest(), file=log)
                return self.respond(503, {})
            return super().accept_original(body)

    return ReturnPeer


def run(root, profile, media):
    from guided_import import DesktopInput, visible
    from import_desktop import Atspi, GLib, check_alive, checked_start, control_in, nodes, start_shell, wait_for, watcher_pid
    from run import sha

    desktop = Path('/portable/immich-folder-watch')
    worker = desktop.with_name('immich-folder-watch-worker')
    log = root / 'desktop-export.log'
    database = profile / 'active/sync-state.db'
    tabs = ('button', 'toggle button', 'radio button', 'check box')
    start = 'Prepare return to .NET'
    confirm = 'Run final scan and prepare copy'
    with ExitStack() as stack:
        start_shell(stack, root, 'gnome-export-shell')
        keyboard = DesktopInput(stack)
        app = checked_start(stack, [str(desktop)], log)
        control_in(app, log, '0 uploaded  ·  0 downloaded  ·  2 unchanged', 'label')
        initial_clock = control_in(app, log, 'Last successful sync:', 'label').get_name()
        watcher = watcher_pid(app, worker)
        assert watcher is not None
        keyboard.press(app, log, 'Stop watching')
        wait_for(lambda: watcher_pid(app, worker) is None, 12, 'The watcher did not stop')
        copies = set(profile.glob('ifw-restored-*'))
        assert Atspi.Action.do_action(control_in(app, log, 'Settings', tabs), 0)
        gate = root / 'refuse-final-upload'
        gate.touch(exist_ok=False)
        photo = media / NAME
        photo.write_bytes(ORIGINAL)
        file_id = photo.stat().st_ino
        keyboard.press(app, log, start)
        visible(app, log, 'Prepare a verified copy for .NET?')
        scope = visible(app, log, 'The final scan covers only selected files.')
        assert scope == ('The final scan covers only selected files. Back up edits to excluded files '
                         'and inactive folders separately. Cleanup checksums stay in the Rust profile.')
        keyboard.press(app, log, 'Cancel')
        assert set(profile.glob('ifw-restored-*')) == copies and not (root / 'refused-originals.log').exists()
        keyboard.press(app, log, start)
        keyboard.press(app, log, confirm)
        refused = visible(app, log, 'Could not prepare the return copy', timeout=95)
        rejections = (root / 'refused-originals.log').read_text().splitlines()
        assert rejections and set(rejections) == {sha(photo)}
        assert set(profile.glob('ifw-restored-*')) == copies and watcher_pid(app, worker) is None
        with closing(sqlite3.connect(database.as_uri() + '?mode=ro', uri=True)) as db:
            assert db.execute('select count(*) from sync_entries').fetchone() == (2,)
            stamp, = db.execute('select last_successful_sync_utc from sync_account_status').fetchone()
            assert initial_clock.endswith(stamp)
        gate.unlink()
        keyboard.press(app, log, start)
        keyboard.press(app, log, confirm)
        visible(app, log, 'Verified copy for .NET', timeout=95)
        copy, = set(profile.glob('ifw-restored-*')) - copies
        assert visible(app, log, str(copy)) == str(copy)
        assert watcher_pid(app, worker) is None and (photo.stat().st_ino, photo.read_bytes()) == (file_id, ORIGINAL)
        assert {p.name for p in copy.iterdir()} == {'config.yaml', 'sync-state.db'}
        generation = profile / 'backups' / copy.name.replace('ifw-restored-', 'ifw-backup-')
        assert sha(copy / 'config.yaml') == sha(generation / 'config.yaml')
        assert sha(copy / 'sync-state.db') == sha(generation / 'snapshot.db')
        with closing(sqlite3.connect((copy/'sync-state.db').as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
            final_clock, = db.execute('select last_successful_sync_utc from sync_account_status').fetchone()
        assert Atspi.Action.do_action(control_in(app, log, 'Overview', tabs), 0)
        assert control_in(app, log, 'Last successful sync:', 'label').get_name().endswith(final_clock)
        # A saved connection check against a previous revision offers the real reload action.
        with (profile/'active/config.yaml').open('ab') as changed:
            changed.write(b'\n# External edit after the verified return copy.\n')
        assert Atspi.Action.do_action(control_in(app, log, 'Connection', tabs), 0)
        keyboard.press(app, log, 'Check saved connection')
        visible(app, log, 'Saved settings changed before the connection check.')
        keyboard.press(app, log, 'Reload saved profile')
        assert Atspi.Action.do_action(control_in(app, log, 'Settings', tabs), 0)
        def reloaded_settings_visible():
            check_alive(app, log)
            try:
                names = {node.get_name() for node in nodes(app.pid)}
            except GLib.Error:
                return False
            return start in names and str(copy) not in names and 'Verified copy for .NET' not in names
        wait_for(reloaded_settings_visible, 12, 'Reload retained the preceding export instructions')
        keyboard.press(app, log, 'Quit')
        assert app.wait(timeout=15) == 0
    evidence = dict(directory=str(copy), sequence=str(int(copy.name.removeprefix('ifw-restored-'), 16)),
                    configSha256=sha(copy / 'config.yaml'), databaseSha256=sha(copy / 'sync-state.db'),
                    refused=refused, refusedOriginalSha256=rejections, clockBefore=stamp, exportedClock=final_clock,
                    editorPid=app.pid, stoppedWatcherPid=watcher, newFileId=file_id, scanWarning=scope)
    (root / 'desktop-export.json').write_text(json.dumps(evidence, indent=2) + '\n')


if __name__ == '__main__':
    run(*(Path(arg) for arg in sys.argv[1:]))

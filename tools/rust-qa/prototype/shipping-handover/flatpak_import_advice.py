"""Read the installed Rust migration dialog in a private GNOME session with the retained .NET profile."""
from contextlib import ExitStack
import json
from pathlib import Path
import subprocess
import sys

from import_desktop import Atspi, checked_start, start_shell, wait_for
from guided_import import DesktopInput

sys.path.insert(0, '/prototype/flatpak')
from gnome_trial import PROGRAM, REF, app_process, control, sha


def window_buttons(control):
    window = control
    while window.get_role_name() not in ('window', 'frame', 'dialog'):
        window = window.get_parent()
        assert window is not None, 'Quit is outside the import dialog'
    pending = [window]
    names = []
    while pending:
        item = pending.pop()
        if item.get_role_name() in ('button', 'push button'):
            names.append(item.get_name())
        pending.extend(item.get_child_at_index(i) for i in range(item.get_child_count()))
    return sorted(names)


def observe(root, source, commit, default):
    instructions = (
        ('en_US.UTF-8', 'Open your .NET profile in the portable application', 'Quit', 'Continue without importing',
         'Quit Immich Folder Watch in all sessions and uninstall the Flatpak, keeping its app data. Open the portable Rust application and choose Import profile.'),
        ('de_DE.UTF-8', 'Ihr .NET-Profil in der portablen Anwendung öffnen', 'Beenden', 'Ohne Übernahme fortfahren',
         'Beenden Sie Immich Folder Watch in allen Sitzungen. Deinstallieren Sie das Flatpak und behalten Sie die Anwendungsdaten. Öffnen Sie die portable Rust-Anwendung und wählen Sie „Profil übernehmen“.'),
    )
    readings = []
    database = default / 'active/sync-state.db'
    assert not database.exists()
    with ExitStack() as stack:
        start_shell(stack, root, 'installed-import-shell')
        seat = DesktopInput(stack)
        for locale, title, quit_text, skip, advice in instructions:
            log = root / ('installed-import-' + locale + '.log')
            child = checked_start(stack, ['flatpak', 'run', '--user', '--env=LC_ALL=' + locale, REF], log)
            main = wait_for(lambda: app_process(PROGRAM), 20, 'The installed editor did not start')
            assert 'app-commit=' + commit in (main / 'root/.flatpak-info').read_text()
            control(title, ('heading', 'label'))
            control(str(source), ('label',))
            control(advice, ('label',))
            continue_button = control(skip, ('button',))
            assert app_process(PROGRAM + '-worker') is None
            quit_button = control(quit_text, ('button',))
            actions = window_buttons(quit_button)
            assert actions == sorted((skip, quit_text)), actions
            readings.append(dict(locale=locale, source=str(source), guidance=advice, buttons=actions,
                                 desktopSha256=sha(main / 'exe')))
            seat.uncover()
            if locale == 'de_DE.UTF-8':
                assert Atspi.Action.do_action(continue_button, 0)
                control('Profil geöffnet', ('label',))
                assert database.is_file() and not database.samefile(source / database.name)
                readings[-1]['openedDefault'] = str(default)
                quit_button = control(quit_text, ('button',))
            assert Atspi.Action.do_action(quit_button, 0)
            try:
                status = child.wait(timeout=5)
                readings[-1]['exitAction'] = 'Quit'
            except subprocess.TimeoutExpired:
                seat.close_window()
                status = child.wait(timeout=12)
                readings[-1]['exitAction'] = 'window close after Quit'
            assert status == 0
    (root / 'installed-import-dialog.json').write_text(json.dumps(readings, indent=2) + '\n')


if __name__ == '__main__':
    observe(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4]))

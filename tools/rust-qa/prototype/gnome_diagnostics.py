"""Report only known test locations and fixed categories from private GNOME failures."""
from pathlib import Path
import re
import sys


def diagnostics(output):
    # The session log, error messages, screenshots and command lines can
    # contain an ephemeral account credential. Never forward their contents.
    files = ('private-session.log', 'session.log', 'gnome-shell.log', 'direct-folder-desktop.log',
             'direct-folder-restart-desktop.log', 'desktop.log', 'namespace.log', 'gnome-session.log',
             'installed-advice.log', 'portable-handover.log')
    categories = {
        'cannot open display': 'display unavailable',
        'No such interface': 'missing D-Bus interface',
        'Failed to create user namespace': 'user namespace unavailable',
        'bwrap: ': 'namespace error',
        'No usable graphics adapter': 'graphics adapter unavailable',
        'Could not connect to Wayland': 'Wayland connection failed',
        'Traceback (most recent call last)': 'observer exception',
        'TimeoutExpired': 'process timeout',
        'Timed out waiting for': 'observer timeout',
        'AssertionError': 'assertion failed',
    }
    frames = re.compile(
        r'^  File "[^"]*/(gnome_desktop|gnome_trial|gnome_three_modes|three_modes|immich_server|session|'
        r'linux_desktop|installed_flatpak|flatpak_import_advice|deployment_switch|deployment_lock|'
        r'import_profile|import_desktop|import_flush|observe_apphost|flatpak_fixture|observe|handover)'
        r'\.py", line ([1-9][0-9]{0,3}),')
    for name in files:
        file = output / name
        if not file.is_file() or file.is_symlink():
            continue
        found = set()
        with file.open(errors='replace') as source:
            for line in source:
                match = frames.match(line)
                if match:
                    found.add(f'{match[1]}.py line {match[2]}')
                for fragment, classification in categories.items():
                    if fragment in line:
                        found.add(classification)
        yield name, sorted(found)


if __name__ == '__main__':
    for filename, observations in diagnostics(Path(sys.argv[1])):
        print(filename, ', '.join(observations) or 'no classified failure')

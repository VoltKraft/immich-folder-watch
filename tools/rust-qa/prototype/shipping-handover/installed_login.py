"""Start the registered signed donor's writable Rust copy through GNOME's real login entry."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys

from flatpak_import_advice import start_shell
sys.path[:0] = ['/prototype/flatpak', '/portal-fixture']
from flatpak_fixture import LAUNCH_BUS
from login_profiles import BODY, ENTRY, PROGRAM, REF, command, editor, entry, portal_processes, set_current, sha, transfer_at_login


def run(profile, token, photo, output):
    root = output.parent
    assert len(token) == 64 and int(token, 16) and not output.exists() and not photo.exists()
    assert not ENTRY.exists() and profile.is_dir() and photo.parent.is_dir()
    with ExitStack() as stack:
        start_shell(stack, root, 'installed-login-shell')
        os.environ['DBUS_SYSTEM_BUS_ADDRESS'] = LAUNCH_BUS
        command(['dbus-update-activation-environment', 'WAYLAND_DISPLAY', 'XDG_CURRENT_DESKTOP', 'DBUS_SYSTEM_BUS_ADDRESS'])
        command(['gdbus', 'wait', '--session', '--timeout=20', 'org.gnome.Mutter.ServiceChannel'])
        command(['gdbus', 'wait', '--session', '--timeout=25', '--activate=org.freedesktop.portal.Desktop', 'org.freedesktop.portal.Desktop'])
        services = portal_processes()
        location = Path(command(['flatpak', '--user', 'info', '--show-location', REF]))
        build = dict(commit=command(['flatpak', '--user', 'info', '--show-commit', REF]),
                   images={name:sha(location/'files/bin'/name) for name in (PROGRAM, PROGRAM+'-worker')})
        assert location.name == build['commit']
        with editor('installed-login-enable', profile, build, token=token, root=root) as (app, session):
            set_current(app, True)
            registered = entry()
        result = transfer_at_login(profile, build, photo, BODY, token=token)
        with editor('installed-login-disable', profile, build, token=token, root=root) as (app, _):
            set_current(app, False)
        assert not ENTRY.exists()
        result.update(build=build, enabledSession=session, entry=registered, entryRemoved=True, portalProcesses=services)
        output.write_text(json.dumps(result, indent=2)+'\n')


if __name__ == '__main__':
    run(Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]))

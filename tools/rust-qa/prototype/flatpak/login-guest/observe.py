"""Run only as the Fedora Live user. A second session must start the app on its own."""
import hashlib
import json
import os
from pathlib import Path
import sys


SEED = Path("/mnt")
DRIVER = SEED/"drivers/prototype/flatpak"
sys.path[:0] = [str(SEED), str(DRIVER)]
import bundle_install
import activation
import editor_diagnostics
import gnome_trial as trial
from immich_server import Peer, png

HOME = Path("/home/liveuser")
DATA = HOME/".var/app"/trial.APP/"data"
PROFILE = DATA/"immich-folder-watch-prototype"
PHOTO = DATA/"Synthetic camera/menu.png"
PIN = json.loads((SEED/"inputs.json").read_bytes())
BUILD, = PIN["bundles"]


def install():
    for name, pin in PIN["runtime"].items():
        bundle_install.install(name, SEED, HOME)
        assert trial.command(["flatpak", "--user", "info", "--show-commit", pin["ref"]]) == pin["commit"]
        deployed = Path(trial.command(["flatpak", "--user", "info", "--show-location", pin["ref"]]))
        assert trial.sha(deployed/"metadata") == pin["metadata"]
    bundle_install.install("immich-folder-watch", SEED, HOME)
    assert trial.command(["flatpak", "--user", "info", "--show-commit", trial.REF]) == BUILD["commit"]
    current = Path(trial.command(["flatpak", "--user", "info", "--show-location", trial.REF]))
    assert all(trial.sha(current/"files/bin"/name) == sha for name, sha in BUILD["images"].items())


def running_shell():
    from gi.repository import Gio, GLib
    from session import wait_for
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    def query(method):
        value, = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                               method, GLib.Variant("(s)", ("org.gnome.Shell",)), None,
                               Gio.DBusCallFlags.NONE, 5000, None).unpack()
        return value

    wait_for(lambda: query("NameHasOwner"), 12, "No running GNOME Shell")
    pid = query("GetConnectionUnixProcessID")
    assert Path(f"/proc/{pid}/exe").samefile("/usr/bin/gnome-shell")
    return pid


def phase(name, key):
    if name == "photo":
        assert not PHOTO.exists()
        PHOTO.write_bytes(png())
        return dict(sha256=trial.sha(PHOTO), bytes=PHOTO.stat().st_size)
    if name == "logout":
        trial.command(["gdbus", "call", "--session", "--dest", "org.gnome.SessionManager",
                       "--object-path", "/org/gnome/SessionManager", "--method", "org.gnome.SessionManager.Logout", "1"])
        return {}
    if name == "install":
        install()
        return dict(commit=BUILD["commit"], images=BUILD["images"])
    if (SEED/"end_guest.py").is_file():
        import end_guest
        return end_guest.observe(name, key, sys.modules[__name__])
    from session import wait_for
    import login_profiles as login
    shell = running_shell()
    # Match the ordinary GNOME observer. Persist AT-SPI in the disposable
    # account before the second session launches the background editor.
    if name == "enable":
        trial.command(["gsettings", "set", "org.gnome.desktop.interface", "toolkit-accessibility", "true"])
    trial.command(["gdbus", "call", "--session", "--dest", "org.a11y.Bus", "--object-path", "/org/a11y/bus",
                   "--method", "org.freedesktop.DBus.Properties.Set", "org.a11y.Status", "IsEnabled", "<true>"])
    if name == "enable":
        assert not PROFILE.exists() and not login.ENTRY.exists() and not trial.bus_names()
        PHOTO.parent.mkdir(parents=True)
        draft = trial.installed_worker("describe")
        draft.update(serverUrl="http://127.0.0.1:2283/api", apiKey=key, allowInsecureHttp=True, batchIntervalSeconds=1,
                     sources=[dict(path=str(PHOTO.parent), mode="uploadAll", extensions=[".png"])])
        trial.installed_worker("save", draft)
        with login.editor("initial", PROFILE, BUILD, root=HOME) as (app, process):
            login.set_current(app, True)
        assert not trial.bus_names() and login.rows(PROFILE) == []
        return dict(shell=shell, editor=process["editor"], worker=process["worker"], entry=trial.sha(login.ENTRY),
                    database=process["databaseInode"], empty=True)
    assert name == "reopen"
    # No launcher, Activate, Open or window action before this test of the actual login.
    assert login.entry()["arguments"][4:] == ["--portal-login"]
    owner = login.images(PROFILE, BUILD, set(), None)
    main = Path("/proc")/str(owner["editor"])
    assert b"--portal-login" in (main/"cmdline").read_bytes().split(b"\0")
    row, = wait_for(lambda: login.rows(PROFILE), 55, "The login transfer did not complete")
    assert row[0] == 1 and row[1] == "menu.png" and row[3] == PHOTO.stat().st_size
    peer = Peer("127.0.0.1")

    def readback():
        data = peer.call("GET", "/assets/"+row[2]+"/original", headers={"x-api-key":key}, raw=True)
        assert data == PHOTO.read_bytes()
        return hashlib.sha256(data).hexdigest()

    original = readback()
    evidence = activation.reopen(login, trial, PROFILE, BUILD, owner)
    assert login.rows(PROFILE) == [row] and readback() == original
    login.send(owner["name"], "quit")
    login.wait_quit(owner)
    return dict(shell=shell, editor=owner["editor"], worker=owner["worker"], entry=trial.sha(login.ENTRY),
                database=owner["databaseInode"], portalLogin=True, activatedSameOwner=True, activation=evidence,
                asset=row[2], sha256=original, bytes=row[3])


def main():
    assert (__debug__ and Path(__file__) == SEED/"observe.py" and os.getuid() != 0
            and Path.home() == HOME and (SEED/"trial-id").is_file())
    try:
        result = phase(sys.argv[1], sys.stdin.read())
    except Exception as error:
        # Keep worker settings and HTTP contents off both channels.
        frame = error.__traceback__
        while frame.tb_next and frame.tb_next.tb_frame.f_code.co_filename in (__file__, str(SEED/"end_guest.py")):
            frame = frame.tb_next
        details = dict(line=frame.tb_lineno)
        if isinstance(error, bundle_install.InstallFailure):
            details["install"] = error.details
        if sys.argv[1] in ("enable", "reopen", "logout"):
            entry = HOME/".config/autostart"/(trial.APP+".desktop")
            details["editor"] = editor_diagnostics.failure(error, HOME, PROFILE, entry)
        print(json.dumps(details))
        return 1
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())

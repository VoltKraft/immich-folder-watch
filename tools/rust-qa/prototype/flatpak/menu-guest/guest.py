"""Only on the disposable guest overlay. Keep the menu observer and its private buses unchanged."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

SEED = Path("/mnt/ifw")
DESK = Path("/mnt/desktop")
OUT = Path("/report")


def provision():
    from fedora import HOME, PORT, check_account, collect, login_command, login_diagnostics, validate_session
    from relay import serve
    assert os.getuid() == 0 and PORT.is_char_device()
    check_account()
    # Only the provisioning process opens the serial device and the ext4 report.
    # A pipe prevents the login from inheriting even the guest log descriptor.
    try:
        with serve():
            process = subprocess.run(login_command(), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                     stderr=subprocess.STDOUT, timeout=395)
            sys.stdout.buffer.write(process.stdout)
            sys.stdout.flush()
            process.check_returncode()
    except (OSError, subprocess.SubprocessError):
        login_diagnostics()
        raise
    finally:
        collect(HOME, OUT, ("session.json",))
        if (HOME/"qa").is_dir():
            collect(HOME/"qa", OUT, ("result.json", "last-grid.json", "gnome-shell.log"))
    validate_session(json.loads((OUT/"session.json").read_bytes()), json.loads((OUT/"fedora.json").read_bytes()))


def run():
    assert Path(__file__).resolve().parent == SEED and __debug__
    assert sorted(p.name for p in Path("/sys/class/net").iterdir()) == ["lo"]
    assert (SEED/"guest-kind").read_text().strip() == "fedora-cloud"
    if not sys.argv[1:]:
        assert os.getuid() == 0 and Path("/dev/virtio-ports/org.ifw.menu").exists()
        shutil.copyfile(SEED/"inputs.json", OUT/"inputs.json")
        return provision()
    assert sys.argv[1:] == ["--session"]
    os.umask(0o077)
    from fedora import HOME, session_record, validate_login
    session = session_record()
    print(json.dumps(session, sort_keys=True), flush=True)
    (HOME/"session.json").write_text(json.dumps(session, indent=2)+"\n")
    validate_login(session)
    subprocess.run([session["launcher"], "--version"], check=True)
    work = HOME/"qa"
    work.mkdir(mode=0o700)
    cache = HOME/"cache"
    shutil.copyfile(SEED/"inputs.json", work/"inputs.json")
    pins = json.loads((work/"inputs.json").read_bytes())
    assert pins["mode"] == "menu-repair" and pins["bundles"][0]["coldMenu"] is False
    subprocess.run(command(work, cache, pins), check=True, timeout=360)


def command(work, cache, pins):
    from fedora import launcher
    from linux import namespace
    from flatpak_fixture import SYS_DIRS
    cmd = namespace(work, SEED/"drivers", None)
    # Keep the original synthetic identity and use only the Fedora userspace after bwrap.
    for path in ("/etc/fonts", "/etc/localtime", "/etc/ld.so.cache"):
        spec = ["--ro-bind", path, path]
        if path in cmd:
            i = cmd.index(path) - 1
            assert cmd[i:i+3] == spec
            del cmd[i:i+3]
    cmd[cmd.index("/usr")] = str(DESK/"usr")
    cmd[0] = str(launcher())
    cmd.insert(cmd.index("--die-with-parent"), "--share-net")
    cmd[cmd.index("--chdir"):] = [
        "--uid", "0", "--gid", "0", "--cap-add", "CAP_SYS_ADMIN", "--cap-add", "CAP_SETFCAP",
        "--cap-add", "CAP_NET_ADMIN", "--dev-bind", "/dev/fuse", "/dev/fuse", "--tmpfs", "/sys",
        "--dir", "/var/tmp", *(part for path in SYS_DIRS for part in ("--dir", path)),
        "--ro-bind", str(DESK/"etc/fonts"), "/etc/fonts",
        "--ro-bind", str(SEED/"immich-folder-watch.flatpak"), "/app-0.flatpak",
        "--unsetenv", "DISPLAY", "--unsetenv", "DBUS_SESSION_BUS_ADDRESS", "--dir", "/run/user/0"]
    (work/"etc/passwd").write_text("root:x:0:0:Synthetic user:/tmp/home:/bin/false\n")
    (work/"etc/group").write_text("root:x:0:\n")
    system = "/tmp/private-flatpak-system"
    user = "/tmp/home/.local/share/flatpak"
    for name, pin in pins["runtime"].items():
        cmd.extend(["--ro-bind", str(DESK/"runtime"/name), f"{system}/{pin['ref']}/{pin['commit']}"])
    for key, value in dict(XDG_DATA_DIRS=user+"/exports/share:/usr/local/share:/usr/share",
                          XDG_RUNTIME_DIR="/run/user/0", FLATPAK_SYSTEM_DIR=system, FLATPAK_USER_DIR=user,
                          XDG_CURRENT_DESKTOP="GNOME", XDG_SESSION_TYPE="wayland", GSETTINGS_BACKEND="keyfile",
                          HTTPS_PROXY="http://127.0.0.1:9", NO_PROXY="127.0.0.1,localhost").items():
        cmd.extend(["--setenv", key, value])
    # Generate caches from the checked files on the guest overlay, never from host caches.
    for part in ("share/glib-2.0/schemas", "lib64/gio/modules", "lib64/gdk-pixbuf-2.0/2.10.0", "share/mime"):
        scratch = cache/part
        shutil.copytree(DESK/"usr"/part, scratch, symlinks=True)
        cmd.extend(["--bind", str(scratch), "/usr/"+part])
    cmd.extend(["--chdir", "/tmp", "--", "/usr/bin/bash", "-ec", """
export HOME=/tmp/cache-builder
printf 'Private GNOME userspace versions\n'
bwrap --version
flatpak --version
ostree --version
glib-compile-schemas /usr/share/glib-2.0/schemas
gio-querymodules-64 /usr/lib64/gio/modules
gdk-pixbuf-query-loaders-64 --update-cache
update-mime-database /usr/share/mime
export HOME=/tmp/home
exec dbus-run-session -- /usr/bin/python3 -B /app/prototype/flatpak/gnome_trial.py --inside 127.0.0.1
"""])
    return cmd


if __name__ == "__main__":
    sys.path[:0] = [str(SEED), str(SEED/"drivers/performance"), str(SEED/"drivers/portal-dialog")]
    run()

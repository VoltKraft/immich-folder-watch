"""Check only GNOME startup from the checked SquashFS, without a guest or product."""
import argparse
from contextlib import ExitStack
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys


def inside():
    assert Path.home() == Path("/tmp/home") and not Path.home().exists()
    assert os.getuid() == 0 and not os.getenv("DISPLAY") and not os.getenv("WAYLAND_DISPLAY")
    assert [name for _, name in socket.if_nameindex()] == ["lo"]
    Path("/run/user/0").chmod(0o700)
    (Path.home()/".local/share/flatpak/exports/share/applications").mkdir(parents=True)
    sys.path.insert(0, "/driver/prototype/flatpak")
    from gnome_trial import start_shell
    from flatpak_fixture import LAUNCH_BUS, start_launch_bus
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi, Gio, GLib

    subprocess.run(["gjs", "-c", """
        const {Gio, GjsPrivate} = imports.gi;
        if (!GjsPrivate || Gio.File.new_for_path('/tmp').get_path() !== '/tmp')
            throw new Error('GJS Gio overrides failed');
        print('GJS Gio and GjsPrivate loaded');
    """], check=True)
    subprocess.run(["gsettings", "set", "org.gnome.desktop.interface", "toolkit-accessibility", "true"], check=True)
    bus = Gio.bus_get_sync(Gio.BusType.SESSION)
    try:
        with ExitStack() as stack:
            start_launch_bus(stack, bus)
            os.environ["DBUS_SYSTEM_BUS_ADDRESS"] = LAUNCH_BUS
            shell = start_shell(stack)
            pid, = bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                                 "GetConnectionUnixProcessID", GLib.Variant("(s)", ("org.gnome.Shell",)),
                                 None, Gio.DBusCallFlags.NONE, 3000, None).unpack()
            address, = bus.call_sync("org.a11y.Bus", "/org/a11y/bus", "org.a11y.Bus", "GetAddress",
                                     None, None, Gio.DBusCallFlags.NONE, 3000, None).unpack()
            assert address.startswith("unix:") and Atspi.get_desktop(0) is not None
            assert shell.poll() is None and pid == shell.pid
            assert (Path("/run/user/0")/os.environ["WAYLAND_DISPLAY"]).is_socket()
            print("Private GNOME Shell owns the bus name and Wayland socket. AT-SPI is available.")
    finally:
        log = Path("/qa/gnome-shell.log")
        if log.exists():
            print(log.read_text(errors="replace")[:6000])


def namespace(root, driver):
    cmd = ["/usr/bin/bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
           "--uid", "0", "--gid", "0", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
           "--tmpfs", "/sys", "--tmpfs", "/run", "--dir", "/run/user/0", "--dir", "/var/tmp", "--dir", "/qa",
           "--ro-bind", str(root/"usr"), "/usr", "--ro-bind", str(root/"etc"), "/etc",
           "--ro-bind", str(driver), "/driver"]
    for path in ("/sys/block", "/sys/bus", "/sys/class", "/sys/dev", "/sys/devices"):
        cmd += ["--dir", path]
    for path in ("bin", "lib", "lib64"):
        cmd += ["--symlink", "usr/"+path, "/"+path]
    for path in ("share/glib-2.0/schemas", "lib64/gio/modules", "lib64/gdk-pixbuf-2.0/2.10.0", "share/mime"):
        cmd += ["--bind", str(root/"usr"/path), "/usr/"+path]
    for key, value in dict(PATH="/usr/bin:/bin", LANG="C.UTF-8", HOME="/tmp/cache-builder",
                           XDG_DATA_DIRS="/tmp/home/.local/share/flatpak/exports/share:/usr/local/share:/usr/share",
                           XDG_RUNTIME_DIR="/run/user/0", XDG_CURRENT_DESKTOP="GNOME", XDG_SESSION_TYPE="wayland",
                           LIBGL_ALWAYS_SOFTWARE="1", GSETTINGS_BACKEND="keyfile").items():
        cmd += ["--setenv", key, value]
    return cmd + ["--chdir", "/tmp", "--", "/usr/bin/bash", "-ec", """
glib-compile-schemas /usr/share/glib-2.0/schemas
gio-querymodules-64 /usr/lib64/gio/modules
gdk-pixbuf-query-loaders-64 --update-cache
update-mime-database /usr/share/mime
export HOME=/tmp/home
exec dbus-run-session -- /usr/bin/python3 -IB /driver/shell_smoke.py
"""]


def main():
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from run import DRIVERS, source, verify_inputs
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--media-sha256", required=True)
    args = parser.parse_args()
    os.umask(0o077)

    def probe(root):
        driver = root.parent/"driver"
        (root/"etc/passwd").write_text("root:x:0:0:Synthetic user:/tmp/home:/bin/false\n")
        (root/"etc/group").write_text("root:x:0:\n")
        (root/"etc/machine-id").write_text("12a"*10+"12\n")
        for name in DRIVERS:
            if name.startswith(("performance/", "portal-dialog/")) or name == "prototype/flatpak/gnome_trial.py":
                target = driver/name
                target.parent.mkdir(exist_ok=True, parents=True)
                target.write_bytes(source(name))
        shutil.copyfile(__file__, driver/"shell_smoke.py")
        process = subprocess.run(namespace(root, driver), env={"PATH": "/usr/bin", "LANG": "C.UTF-8"},
                                 stdin=subprocess.DEVNULL, timeout=100)
        if process.returncode:
            raise RuntimeError(f"Private GNOME startup failed ({process.returncode}). See the preceding Shell log.")
    verify_inputs(args.media_sha256, consume=probe)
    print("GNOME startup passed for", args.media_sha256)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions for the private Shell check")
    if Path(__file__) == Path("/driver/shell_smoke.py"):
        inside()
    else:
        main()

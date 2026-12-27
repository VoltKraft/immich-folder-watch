"""Pack only checked Fedora desktop files and two pinned local runtime trees."""
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import shutil
import tempfile

HERE = Path(__file__).resolve().parent
QA = HERE.parents[2]
ROOT = QA.parents[1]
REVISION = "00ef48f4fca976135323ff8f360a69aab3244cb1"
CHECKS = ROOT / "artifacts/rust/prototype" / REVISION / "local-1214/checks"
MEDIA = CHECKS / "menu-guest-prepare-01/media-06"
PRIVATE_MEDIUM = "media-08"
CURRENT_MEDIUM = "media-09"
PRIVATE_MEDIA = (PRIVATE_MEDIUM, CURRENT_MEDIUM)
MEDIA_NAMES = (MEDIA.name, "media-07", *PRIVATE_MEDIA)
BUNDLE = CHECKS.parent / "rust-flatpak-x86_64/immich-folder-watch.flatpak"
BUILD = "31736c9361c8d7b0bc877e9f0d0023a45759701b94017b69ca6b0bd6e1e2afe7"
PLATFORM = "org.freedesktop.Platform"
RUNTIMES = {
    PLATFORM: ("55c0997eecae4eeeb6701b6f95c830388eee17280bb4d9e48f5e50368200188b",
               "adc0b2ce0009a58aa0a40dacfa8634889af2881db15018ce0130facbc8d11be3"),
    PLATFORM + ".GL.default": ("6e13eeacd3ed93efc87c7650b7eceae608b0cf9b755508f93fa855604c0e50f1",
                               "11ba9bd838dab3284cb79cbb142625bf61f842d1183289a7c2fc2f884b9b69a3"),
}
FEDORA_KEY = "655a4b02f577861e"
PROGRAMS = set("""bash sh env stdbuf bwrap python3 python3.15 dbus-daemon dbus-run-session
cp update-desktop-database
dbus-update-activation-environment dbus-monitor gdbus gnome-shell flatpak gsettings
xdg-dbus-proxy ostree glib-compile-schemas gio-querymodules-64 gdk-pixbuf-query-loaders-64
update-mime-database fusermount3 fusermount gjs gjs-console readlink dirname uname gapplication gio gnome-session
gtk-update-icon-cache gtk4-update-icon-cache gnome-extensions xdg-open gnome-keyring-daemon
gdk-pixbuf-thumbnailer xkbcomp ldconfig""".split())
PREFIXES = tuple("/" + prefix + "/" for prefix in """
etc/fonts usr/lib/python3.15 usr/lib/locale usr/lib64/python3.15 usr/lib64/gio
usr/lib64/gdk-pixbuf-2.0 usr/lib64/girepository-1.0 usr/lib64/gnome-shell
usr/lib64/gjs/girepository-1.0 usr/lib64/gweather-locations
usr/lib64/dri usr/lib64/gbm usr/lib64/coreutils usr/libexec/coreutils usr/lib64/gconv
usr/lib64/gvfs usr/lib64/pulseaudio usr/lib64/libproxy
usr/lib64/gtk-3.0 usr/lib64/gtk-4.0 usr/lib64/pipewire-0.3 usr/lib64/spa-0.2
usr/share/dbus-1 usr/share/glib-2.0 usr/share/mime/packages usr/share/gir-1.0
usr/share/gnome-shell usr/share/gnome-settings-daemon usr/share/gnome-session
usr/share/gnome usr/share/gtk-3.0 usr/share/gtk-4.0
usr/share/xdg-desktop-portal usr/share/icons/Adwaita usr/share/icons/hicolor
usr/share/fonts usr/share/fontconfig usr/share/X11 usr/share/glvnd usr/share/vulkan/icd.d
usr/share/egl usr/share/themes/Adwaita usr/share/wayland usr/share/locale/en
usr/share/locale/de usr/share/zoneinfo usr/share/gjs-1.0 usr/share/icu
usr/share/pipewire usr/share/glycin-loaders usr/libexec/glycin-loaders
usr/share/xkeyboard-config-2 usr/share/libwacom usr/share/defaults/at-spi2
usr/share/flatpak/triggers usr/share/iso-codes usr/share/xml/iso-codes
""".split())
XKB = "/usr/share/xkeyboard-config-2"
LAUNCHERS = ("libexec/gio-launch-desktop", "bin/gio", "bin/gapplication", "bin/env", "bin/dbus-run-session",
             "bin/bwrap", "bin/flatpak", "libexec/flatpak-portal", "bin/xdg-dbus-proxy")
REQUIRED = (
    *LAUNCHERS, "bin/gnome-shell", "bin/python3", "lib64/ld-linux-x86-64.so.2",
    "lib64/libc.so.6", "lib64/libgio-2.0.so.0",
    "lib64/libgcc_s.so.1", "libexec/xdg-document-portal", "libexec/at-spi-bus-launcher",
    "libexec/at-spi2-registryd", "share/defaults/at-spi2/accessibility.conf",
    "share/dbus-1/accessibility-services/org.a11y.atspi.Registry.service", "libexec/gvfsd",
    "share/libwacom/wacom.stylus", "bin/update-desktop-database", "bin/cp",
    "share/flatpak/triggers/desktop-database.trigger", "share/flatpak/triggers/gtk-icon-cache.trigger",
    "share/flatpak/triggers/mime-database.trigger",
    "bin/gjs", "lib64/gjs/girepository-1.0/GjsPrivate-1.0.typelib",
    "lib64/girepository-1.0/Gio-2.0.typelib", "lib64/girepository-1.0/Atspi-2.0.typelib",
    "lib64/gnome-shell/Shell-51.typelib", "lib64/gnome-shell/St-51.typelib",
    "lib64/mutter-51/Meta-51.typelib", "lib64/mutter-51/Clutter-51.typelib",
    "share/glib-2.0/schemas/org.gnome.shell.gschema.xml",
    "share/gnome-shell/gnome-shell-dbus-interfaces.gresource",
    "share/gnome-shell/gnome-shell-theme.gresource", "share/gnome-shell/gnome-shell-icons.gresource",
    "lib64/gweather-locations/Locations.bin", "share/zoneinfo/zone1970.tab",
)


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require(value, message):
    if not value:
        raise ValueError(message)


def private_root():
    """Keep local packages and guest output in the operator's private build area."""
    root = Path(os.environ.get("IFW_MENU_PACKAGE_ROOT", ""))
    require(root.is_absolute() and root.is_dir() and root.resolve(strict=True) == root
            and not root.is_relative_to(ROOT) and root.stat().st_uid == os.getuid()
            and not root.stat().st_mode & 0o077,
            "Set IFW_MENU_PACKAGE_ROOT to a private build directory outside the checkout")
    area = root/"checks"/MEDIA.parent.name
    require(area.resolve() == area, "Use a private guest directory without symbolic links")
    return root


def medium_directory(name):
    require(name in MEDIA_NAMES, "Unknown desktop medium")
    if name in PRIVATE_MEDIA:
        return private_root()/"checks"/MEDIA.parent.name/name
    return MEDIA.with_name(name)


def accepted(path):
    if path.endswith((".cache", "/gschemas.compiled")):
        return False
    if path.startswith("/usr/bin/"):
        return path[9:] in PROGRAMS
    if path.startswith("/usr/libexec/"):
        if path in ("/usr/libexec/gio-launch-desktop", "/usr/libexec/gvfsd", "/usr/libexec/gvfsd-fuse", "/usr/libexec/gvfsd-metadata",
                    "/usr/libexec/ibus-portal", "/usr/libexec/gnome-control-center-global-shortcuts-provider"):
            return True
        return path[13:].startswith(("at-spi", "flatpak-", "revokefs-fuse", "xdg-", "gnome-shell", "gnome-session", "glycin", "coreutils"))
    return (path == "/usr/lib64/evolution-data-server/libedbus-private.so"
            or path.startswith(("/usr/share/applications/org.gnome.Shell.",
                                "/usr/share/applications/xdg-desktop-portal-",
                                "/usr/share/desktop-directories/X-GNOME-Shell-"))
            or path.startswith(PREFIXES) or re.fullmatch(r"/usr/lib64/[^/]+\.so(?:\.[^/]+)?", path)
            or re.match(r"/usr/(lib64|share)/mutter-\d+/", path))


def desktop_inputs(files):
    for path in REQUIRED:
        require("/usr/"+path in files, path)
    require(list(files.get("/usr/share/X11/xkb", ())) == ["link", "../xkeyboard-config-2", 0],
            "Missing Fedora XKB legacy link")
    for part in ("rules/evdev", "keycodes/evdev", "compat/complete", "types/complete", "symbols/us", "symbols/de"):
        require(XKB+"/"+part in files, "Missing XKB "+part)


def system_files():
    import rpm
    files, packages = {}, {}
    for header in rpm.TransactionSet().dbMatch():
        if header["arch"] not in ("x86_64", "noarch") or not header.sprintf("%{RSAHEADER:pgpsig}").endswith(FEDORA_KEY):
            continue
        name = header.sprintf("%{NEVRA}")
        for item in rpm.files(header):
            # Some RPMs still record the pre-usrmerge library directory.
            path = "/usr"+item.name if item.name.startswith("/lib64/") else item.name
            if not accepted(path) or stat.S_ISDIR(item.mode) or item.fflags & rpm.RPMFILE_GHOST:
                continue
            if stat.S_ISREG(item.mode):
                require(header["filedigestalgo"] == 8 and item.digest, item.name)
                identity = ("file", item.digest, item.size)
            else:
                require(stat.S_ISLNK(item.mode), item.name)
                identity = ("link", item.linkto, 0)
            require(files.setdefault(path, identity) == identity, item.name)
            packages[name] = header["sha256header"]
    for required in ("gnome-shell", "mutter"):
        require(any(n.startswith(required+"-51.") for n in packages), "Need Fedora GNOME 51")
    desktop_inputs(files)
    return files, packages


def runtime(name, commit, deploy_sha):
    ref = f"runtime/{name}/x86_64/26.08"
    path = Path("/var/lib/flatpak") / ref / commit
    require(path.resolve(strict=True) == path and (path.parent/"active").readlink() == Path(commit), name)
    require(sha(path/"deploy") == deploy_sha, name)
    def ostree(*args):
        return subprocess.check_output(["ostree", "--repo=/var/lib/flatpak/repo", *args],
                                       text=True, env={"PATH": "/usr/bin", "LC_ALL": "C", "HOME": "/nonexistent"})
    sig = ostree("show", "--gpg-verify-remote=flathub", commit)
    require("Good signature from" in sig and "4184DD4D907A7CAE" in sig, name)
    additions = {"deploy", "files/.ref"}
    if name == PLATFORM:
        additions.update("files/etc/"+key for key in ("passwd", "group", "machine-id", "resolv.conf"))
        require(os.readlink(path/"files/etc/resolv.conf") == "/run/host/monitor/resolv.conf", name)
    require(all((path/p).lstat().st_size == 0 for p in additions if p not in ("deploy", "files/etc/resolv.conf")), name)
    changes = ostree("diff", "--no-xattrs", commit, path).splitlines()
    require(sorted(r.split() for r in changes) == sorted(["A", p] for p in additions), str(changes[:4]))
    return path, dict(ref=ref, commit=commit, metadata=sha(path/"metadata"))


PACKING = ("-comp", "zstd", "-no-compression", "-no-duplicates", "-no-hardlinks", "-no-fragments",
           "-all-root", "-noappend", "-no-xattrs", "-processors", "1", "-mem", "160M", "-no-progress", "-exit-on-error")
SUPERBLOCK = ("Compression zstd", "Inodes are uncompressed", "Data is uncompressed",
              "Uids/Gids (Id table) are uncompressed", "Fragments are not stored",
              "Xattrs are not stored", "Duplicates are not removed")


def identity(path, *, original=False, rpm_entry=None):
    info = path.lstat()
    if original:
        require(info.st_uid == 0 and path.parent.resolve(strict=True) == path.parent, str(path))
    if stat.S_ISLNK(info.st_mode):
        target = os.readlink(path)
        require(not target.startswith(("/home/", "/root/")), str(path))
        data = os.fsencode(target)
        digest = hashlib.sha256(data).hexdigest()
        result = ("link", digest, len(data), 0o777)
        package = ("link", target, 0)
    elif stat.S_ISDIR(info.st_mode):
        require(rpm_entry is None, str(path))
        return ("dir", "", 0, 0o755 if original else stat.S_IMODE(info.st_mode))
    else:
        require(stat.S_ISREG(info.st_mode) and not info.st_mode & 0o022, str(path))
        mode = info.st_mode & 0o777 if original else stat.S_IMODE(info.st_mode)
        package = ("file", sha(path), info.st_size)
        result = (*package, mode)
    require(rpm_entry is None or package == rpm_entry, str(path))
    return result


def entries(root):
    """Propagate enumeration and stat errors, including errors below empty directories."""
    with os.scandir(root) as stream:
        children = sorted(Path(entry.path) for entry in stream)
    for path in children:
        mode = path.lstat().st_mode
        yield path
        if stat.S_ISDIR(mode):
            yield from entries(path)


def originals(stage=None):
    files, packages = system_files()
    runtimes = {name: runtime(name, *pins) for name, pins in RUNTIMES.items()}
    manifest = {}

    def add(source, name, rpm_entry=None):
        require(name not in manifest, name)
        entry = identity(source, original=True, rpm_entry=rpm_entry)
        manifest[name] = entry
        for parent in Path(name).parents:
            if parent != Path("."):
                manifest.setdefault(parent.as_posix(), ("dir", "", 0, 0o755))
        if stage is None:
            return
        dest = stage/name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if entry[0] == "link":
            dest.symlink_to(os.readlink(source))
        elif entry[0] == "dir":
            dest.mkdir()
        else:
            with source.open("rb") as src, dest.open("xb") as dst:
                shutil.copyfileobj(src, dst, 1024*1024)
            dest.chmod(entry[3])

    for path, entry in sorted(files.items()):
        add(Path(path), path[1:], entry)
    for name, (directory, _) in runtimes.items():
        for path in entries(directory):
            add(path, f"runtime/{name}/"+path.relative_to(directory).as_posix())
    if stage is not None:
        for path, entry in manifest.items():
            if entry[0] == "dir":
                (stage/path).chmod(0o755)
        stage.chmod(0o755)
    return dict(packageHeaders=packages, files=files), {k: v[1] for k, v in runtimes.items()}, manifest


def check_launchers(root):
    for name in LAUNCHERS:
        path = root/"usr"/name
        require(path.resolve(strict=True) == path and path.is_file() and path.stat().st_mode & stat.S_IXOTH,
                f"Expected an executable Fedora launcher: {name}")


def compare_tree(root, expected):
    missing = set(expected)
    totals = {}
    for path in entries(root):
        name = path.relative_to(root).as_posix()
        require(name in missing, f"Unexpected extracted entry {name}")
        entry = identity(path)
        require(entry == expected[name], f"Extracted entry differs from original: {name}")
        missing.remove(name)
        if entry[0] == "dir":
            continue
        category = name.split("/")[1] if name.startswith("runtime/") else "rpm"
        total = totals.setdefault(category, dict(file=0, link=0, bytes=0))
        total[entry[0]] += 1
        if entry[0] == "file":
            total["bytes"] += entry[2]
    if missing:
        raise ValueError(f"{len(missing)} missing entries, first: {min(missing)}")
    return totals


def encoded(value):
    return json.dumps(value, sort_keys=True).encode()


def verify_medium(directory, record, consume=None):
    image = directory/"system.sqfs"
    require(record.get("packing") == list(PACKING), "Legacy media are diagnostic only")
    for path, key in [(image, "system"), (directory/"rpm.json", "rpmInventory"), (directory/"contents.json", "contents")]:
        require(path.is_file() and not path.is_symlink() and sha(path) == record[key], path.name)
    header = subprocess.check_output(["unsquashfs", "-s", image], text=True,
                                     env={"PATH": "/usr/bin", "LC_ALL": "C"}).splitlines()
    require(set(SUPERBLOCK) <= set(header), "Unexpected SquashFS compression or duplicate settings")
    rpm, runtimes, manifest = originals()
    require(record["revision"] == REVISION and record["runtime"] == runtimes
            and record["count"] == len(rpm["files"]), "Different package or runtime source")
    require((directory/"rpm.json").read_bytes() == encoded(rpm), "Installed RPM records changed")
    require((directory/"contents.json").read_bytes() == encoded(manifest), "Original file inventory changed")
    with tempfile.TemporaryDirectory(dir=directory.parent) as temp:
        root = Path(temp)/"unpacked"
        # Preserve source modes inside the private 0700 parent. An inherited
        # 0077 mask makes unprivileged unsquashfs produce 0700 for 0755 files.
        require(stat.S_IMODE(root.parent.stat().st_mode) == 0o700, "Extraction staging must be private")
        subprocess.run(["unsquashfs", "-strict-errors", "-processors", "1", "-mem", "64M",
                        "-quiet", "-no-progress", "-no-xattrs", "-d", root, image], check=True, umask=0o022)
        result = dict(entries=len(manifest), totals=compare_tree(root, manifest), system=sha(image),
                      contents=record["contents"], strict=True)
        require(result["system"] == record["system"], "Image changed during verification")
        if "fullCheck" in record:
            require(result == record["fullCheck"], "Image verification differs from preparation")
        print("Full SquashFS comparison", json.dumps(result, sort_keys=True), flush=True)
        if consume is not None:
            consume(root)
    return result


def prepare(destination):
    destination.mkdir(mode=0o700)
    image = destination / "system.sqfs"
    with tempfile.TemporaryDirectory(dir=destination.parent) as temp:
        stage = Path(temp)/"stage"
        stage.mkdir()
        rpm, runtimes, manifest = originals(stage)
        check_launchers(stage)
        print("Staged originals", len(manifest), compare_tree(stage, manifest), flush=True)
        subprocess.run(["mksquashfs", stage, image, *PACKING], check=True)
    (destination/"rpm.json").write_bytes(encoded(rpm))
    (destination/"contents.json").write_bytes(encoded(manifest))
    finish(destination, runtimes)


def finish(destination, runtimes):
    rpm = json.loads((destination/"rpm.json").read_bytes())
    record = dict(revision=REVISION, rpmInventory=sha(destination/"rpm.json"), count=len(rpm["files"]),
                  contents=sha(destination/"contents.json"), system=sha(destination/"system.sqfs"),
                  runtime=runtimes, packing=list(PACKING))
    record["fullCheck"] = verify_medium(destination, record)
    with (destination/"media.json").open("x") as stream:
        stream.write(json.dumps(record, sort_keys=True, indent=2)+"\n")
    print(record)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--medium", choices=MEDIA_NAMES, default=MEDIA.name)
    os.umask(0o077)
    prepare(medium_directory(parser.parse_args().medium))

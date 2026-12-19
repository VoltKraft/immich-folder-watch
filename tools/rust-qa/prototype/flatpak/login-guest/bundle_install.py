"""Install the offline bundles as the Live user. Keep all command output inside the guest."""
import os
from pathlib import Path
import subprocess


BUNDLES = {"org.freedesktop.Platform": "platform", "org.freedesktop.Platform.GL.default": "gl",
           "immich-folder-watch": "app"}
ERRORS = {
    "space": (b"no space left", b"not enough free space", b"would be exceeded", b"minimum free space"),
    "read-only": (b"read-only file system",),
    "denied": (b"permission denied", b"operation not permitted"),
    "option": (b"unknown option", b"unrecognized option"),
    "terminal": (b"not a tty", b"terminal", b"/dev/tty", b"inappropriate ioctl"),
    "missing": (b"no such file or directory", b"not found"),
    "signature": (b"signature", b"gpg", b"public key"),
    "busy": (b"already installed", b"locked", b"resource busy"),
    "corrupt": (b"invalid checksum", b"checksum mismatch", b"invalid bundle"),
}
FIELDS = {
    "bundle": tuple(BUNDLES.values()),
    "reason": (*ERRORS, "timeout", "spawn", "signal"),
    "store": ("unmounted", "wrong-owner", "inaccessible", "writable"),
    "free": ("empty", "below-128MiB", "below-512MiB", "at-least-512MiB"),
    **{field: ("yes", "no") for field in ("inputReadable", "keyReadable", "repoTmp", "tmp", "varTmp",
                                          "tmpMentioned", "gpgMentioned")},
}


def filtered(data):
    """Only allow predefined field names and values across the serial boundary."""
    if not isinstance(data, dict):
        return {}
    return {k: data[k] if data.get(k) in allowed else "other" for k, allowed in FIELDS.items()}


def storage(path):
    """Check the mounted ext4 volume from the installer's account after a failure."""
    if not path.is_mount():
        return {"store": "unmounted"}
    if path.stat().st_uid != os.getuid():
        return {"store": "wrong-owner"}
    if not os.access(path, os.W_OK | os.X_OK):
        return {"store": "inaccessible"}
    usage = os.statvfs(path)
    remaining = usage.f_bavail * usage.f_frsize
    free = ("empty" if not remaining or not usage.f_favail else "below-128MiB" if remaining < 128*1024**2
            else "below-512MiB" if remaining < 512*1024**2 else "at-least-512MiB")
    return {"store": "writable", "free": free}


class InstallFailure(RuntimeError):
    def __init__(self, details):
        self.details = filtered(details)
        super().__init__("Offline installation failed")


def install(name, seed, home):
    role = BUNDLES[name]
    bundle, key = seed/(name+".flatpak"), seed/"flathub.gpg"
    args = ["flatpak", "--user", "install", "--bundle", "--noninteractive", "--no-related", "--no-deps"]
    if role != "app":
        args.append("--gpg-file="+str(key))
    output = b""
    try:
        result = subprocess.run([*args, str(bundle)], timeout=60 if role == "app" else 160,
                                stdin=subprocess.DEVNULL, capture_output=True)
        if result.returncode == 0:
            return
        output = (result.stdout + b"\n" + result.stderr).lower()
        reason = "signal" if result.returncode < 0 else next(
            (label for label, fragments in ERRORS.items() if any(fragment in output for fragment in fragments)),
            "other")
    except subprocess.TimeoutExpired:
        reason = "timeout"
    except OSError:
        reason = "spawn"

    def yes(value):
        return "yes" if value else "no"

    store = home/".local/share/flatpak"
    details = dict(bundle=role, reason=reason, tmpMentioned=yes(b"tmp" in output), gpgMentioned=yes(b"gpg" in output),
                   inputReadable=yes(os.access(bundle, os.R_OK)), keyReadable=yes(os.access(key, os.R_OK)),
                   repoTmp=yes(os.access(store/"repo/tmp", os.W_OK | os.X_OK)),
                   tmp=yes(os.access("/tmp", os.W_OK | os.X_OK)), varTmp=yes(os.access("/var/tmp", os.W_OK | os.X_OK)))
    try:
        details.update(storage(store))
    except OSError:
        details.update(store="inaccessible")
    raise InstallFailure(details)

"""Verify the official Fedora Cloud image and record the ordinary guest environment."""
import hashlib
import json
import os
import pwd
import stat
from pathlib import Path
import platform
import re
import struct
import subprocess
import tempfile

IMAGE = "Fedora-Cloud-Base-Generic-45-1.4.x86_64.qcow2"
CHECKSUM = "Fedora-Cloud-45-1.4-x86_64-CHECKSUM"
IMAGE_SHA = "50bdc5e70f6a24f540932d15411c1c6ae9fcfa40fb990d876d83c5cc823b2ad0"
CHECKSUM_SHA = "8c897c38df16817db8834882bebb81597808779cdde5b691e8e3aa620327aed2"
KEY_SHA = "ecf2e6d384554b1ddd2b221d90dc1d5c96b351c2e16204c798f63d1213bdb414"
FINGERPRINT = "4F50A6114CD5C6976A7F1179655A4B02F577861E"
BYTES = 606732288
VIRTUAL = 5 * 1024**3


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def validate_header(header):
    magic, version, offset, length, _, size = struct.unpack(">IIQIIQ", header)
    if (magic, version, offset, length, size) != (0x514649fb, 3, 0, 0, VIRTUAL):
        raise ValueError("Unexpected Fedora Cloud base format, backing file or virtual size")


def authenticate(directory):
    image, sums, key = directory/IMAGE, directory/CHECKSUM, directory/"fedora45.gpg"
    for path in (image, sums, key):
        if not path.is_file() or path.resolve(strict=True) != path:
            raise ValueError("Expected fixed Fedora Cloud inputs")
    if digest(sums) != CHECKSUM_SHA or digest(key) != KEY_SHA:
        raise ValueError("Unexpected Fedora 45 release files")
    with tempfile.TemporaryDirectory(dir=directory.parent) as temp:
        signature = subprocess.check_output(["gpgv", "--homedir", temp, "--keyring", key, "--status-fd", "1", sums],
                                            text=True)
    records = re.findall(r"^SHA256 \(" + re.escape(IMAGE) + r"\) = ([a-f0-9]{64})$", sums.read_text(), re.M)
    if (f"[GNUPG:] VALIDSIG {FINGERPRINT} " not in signature or records != [IMAGE_SHA]
            or image.stat().st_size != BYTES or digest(image) != IMAGE_SHA):
        raise ValueError("The base image differs from the signed Fedora 45 release")
    with image.open("rb") as stream:
        validate_header(stream.read(32))
    return dict(image=IMAGE, sha256=IMAGE_SHA, checksumSha256=CHECKSUM_SHA, keyringSha256=KEY_SHA,
                fingerprint=FINGERPRINT, bytes=BYTES, virtualBytes=VIRTUAL)


def launcher():
    native = Path("/usr/bin/bwrap")
    return native if native.is_file() else Path("/mnt/desktop/usr/bin/bwrap")


def validate_guest(data, trial):
    if (data["trial"] != trial or data["distribution"] != "fedora" or data["version"] != "45"
            or data["architecture"] != "x86_64" or not re.fullmatch(r"[0-9.]+-[0-9.]+fc45\.x86_64", data["kernel"])
            or data["enforcing"] is not True or data["launcher"] not in ("/usr/bin/bwrap", "/mnt/desktop/usr/bin/bwrap")
            or not re.fullmatch(r"[a-f0-9]{64}", data["launcherSha256"])):
        raise ValueError("Unexpected Fedora guest, kernel, launcher or SELinux mode")


def record_guest():
    root = Path("/mnt/ifw")
    if Path(__file__).resolve() != root/"fedora.py" or Path.cwd() != root:
        raise RuntimeError("Only the disposable Fedora Cloud guest may record a boot")
    trial = (root/"trial-id").read_text().strip()
    if (Path("/sys/class/dmi/id/product_name").read_text().strip() != "IFW-Menu-QA"
            or Path("/sys/class/dmi/id/product_serial").read_text().strip() != trial):
        raise RuntimeError("Wrong Fedora guest identity")
    release = platform.freedesktop_os_release()
    outer = launcher()
    data = dict(trial=trial, distribution=release["ID"], version=release["VERSION_ID"],
                architecture=platform.machine(), kernel=platform.release(), launcher=str(outer),
                launcherSha256=digest(outer), enforcing=Path("/sys/fs/selinux/enforce").read_text().strip() == "1")
    print(json.dumps(data, sort_keys=True), flush=True)
    validate_guest(data, trial)
    Path("/report/fedora.json").write_text(json.dumps(data, indent=2)+"\n")


USER = "ifwmenu"
UID = 1801
HOME = Path("/home")/USER
USERS = f"""users:
  - name: {USER}
    uid: {UID}
    lock_passwd: true
    shell: /bin/bash"""
SEED = Path("/mnt/ifw")
DESK = Path("/mnt/desktop")
REPORT = Path("/report")
PORT = Path("/dev/virtio-ports/org.ifw.menu")
FUSE = Path("/dev/fuse")


def login_command():
    # Fedora's runuser-l PAM stack includes pam_systemd. The fixed command
    # retains the earlier time and file-mode limits after the login shell.
    return ["/usr/bin/runuser", "--login", "--command",
            "umask 077; exec /usr/bin/timeout --kill-after=5s 375s /usr/bin/python3 -IB /mnt/ifw/guest.py --session",
            USER]


def login_diagnostics():
    try:
        subprocess.run(["journalctl", "--boot", "--no-pager", "--quiet", "--lines=12", "--output=cat",
                        "_COMM=runuser", "+", "_SYSTEMD_UNIT=systemd-logind.service"], timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        print("Guest login journal unavailable", flush=True)


def validate_session(data, boot):
    if (data["trial"] != boot["trial"] or data["launcher"] != boot["launcher"]
            or data["launcherSha256"] != boot["launcherSha256"]):
        raise ValueError("Fedora login does not match the boot")
    validate_login(data)


def validate_login(data):
    if (data["uid"] != UID or data["user"] != USER or type(data["gid"]) is not int or data["gid"] < 1
            or data["service"] != "runuser-l" or not re.fullmatch(r"[a-z]?[0-9]+", data["session"])
            or data["runtime"] != f"/run/user/{UID}" or not data["context"]
            or any(data[key] is not True for key in ("enforcing", "private", "readOnly", "fuse", "loopback"))):
        raise ValueError("Unexpected Fedora login session or desktop inputs")


def check_account():
    user = pwd.getpwnam(USER)
    if (user.pw_uid != UID or not user.pw_gid or user.pw_dir != str(HOME)
            or set(os.getgrouplist(USER, user.pw_gid)) != {user.pw_gid}
            or HOME.resolve(strict=True) != HOME or HOME.stat().st_uid != UID):
        raise RuntimeError("Expected the dedicated Fedora user without additional groups")
    return user


def session_record():
    user = check_account()
    if (os.getresuid() != (UID,)*3 or os.getresgid() != (user.pw_gid,)*3
            or set(os.getgroups()) - {user.pw_gid} or Path.cwd() != HOME or Path.home() != HOME):
        raise RuntimeError("Expected the ordinary Fedora user session")
    status = dict(line.split(":", 1) for line in Path("/proc/self/status").read_text().splitlines() if ":" in line)
    if any(int(status[k], 16) for k in ("CapEff", "CapPrm", "CapAmb")):
        raise RuntimeError("Unexpected capabilities before Bubblewrap")
    print(f"Login UID={os.getuid()} GID={os.getgid()} privateRuntime="
          f"{os.environ.get('XDG_RUNTIME_DIR') == f'/run/user/{UID}'}", flush=True)
    login = subprocess.check_output(["loginctl", "show-session", "self", "-p", "Id", "-p", "User",
                                     "-p", "Name", "-p", "Service", "-p", "Remote"], text=True, timeout=10)
    info = dict(line.split("=", 1) for line in login.splitlines())
    print("logind", json.dumps(info, sort_keys=True), flush=True)
    runtime = Path(os.environ["XDG_RUNTIME_DIR"])
    if (info["User"] != str(UID) or info["Name"] != USER or info["Remote"] != "no"
            or runtime.stat().st_uid != UID or stat.S_IMODE(runtime.stat().st_mode) != 0o700):
        raise RuntimeError("Missing local Fedora login or private runtime")
    outer = launcher()
    if not os.access(outer, os.X_OK) or not os.access(SEED/"immich-folder-watch.flatpak", os.R_OK):
        raise RuntimeError("Required desktop input is inaccessible")
    return dict(trial=(SEED/"trial-id").read_text().strip(), launcher=str(outer), launcherSha256=digest(outer),
                uid=os.getuid(), gid=os.getgid(), user=USER, context=Path("/proc/self/attr/current").read_text().strip("\x00\n"),
                session=info["Id"], service=info["Service"], runtime=str(runtime),
                enforcing=Path("/sys/fs/selinux/enforce").read_text().strip() == "1",
                private=not any(os.access(p, mode) for p in (REPORT, PORT) for mode in (os.R_OK, os.W_OK, os.X_OK)),
                readOnly=all(bool(os.statvfs(p).f_flag & os.ST_RDONLY) for p in (SEED, DESK)),
                fuse=FUSE.is_char_device() and os.access(FUSE, os.R_OK | os.W_OK),
                loopback=sorted(p.name for p in Path("/sys/class/net").iterdir()) == ["lo"])


def collect(directory, output, names, uid=UID):
    # The login may supply only its own bounded regular files. Never follow a link as root.
    flags = os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open(directory, flags | os.O_DIRECTORY)
    try:
        for name in names:
            try:
                source = os.open(name, flags | os.O_NONBLOCK, dir_fd=fd)
            except FileNotFoundError:
                continue
            with os.fdopen(source, "rb") as stream:
                info = os.fstat(source)
                if not stat.S_ISREG(info.st_mode) or info.st_uid != uid or info.st_nlink != 1:
                    raise ValueError("Unexpected guest report file")
                data = stream.read(8 * 1024**2 + 1)
                if len(data) > 8 * 1024**2:
                    raise ValueError("Guest report too large")
                with (output/name).open("xb") as target:
                    target.write(data)
    finally:
        os.close(fd)


if __name__ == "__main__":
    record_guest()

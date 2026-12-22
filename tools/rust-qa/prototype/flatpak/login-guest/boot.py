"""One-shot Workstation Live supervisor. No account, GDM, portal or policy edits."""
import json
import os
from pathlib import Path
import platform
import pwd
import subprocess
import sys
import time

SEED = Path("/mnt")
USER = "liveuser"
HOME = Path("/home/liveuser")
UNITS = ("livesys.service", "livesys-late.service", "systemd-logind.service", "gdm.service",
         "multi-user.target", "graphical.target")
UNIT_FIELDS = {
    "LoadState": ("loaded", "not-found", "error", "bad-setting", "masked"),
    "ActiveState": ("active", "activating", "inactive", "failed", "deactivating", "reloading"),
    "SubState": ("dead", "failed", "exited", "running", "start", "start-pre", "start-post", "active"),
    "Result": ("success", "resources", "timeout", "exit-code", "signal", "core-dump", "start-limit-hit"),
}
SESSION_FIELDS = {
    "Service": ("gdm-autologin", "gdm-password", "gdm-launch-environment", "runuser", "runuser-l"),
    "Seat": ("seat0",), "Class": ("user", "greeter", "manager", "background"),
    "Type": ("tty", "x11", "wayland", "unspecified"), "State": ("opening", "active", "online", "closing"),
    "Active": ("yes", "no"), "LockedHint": ("yes", "no"),
}


def capture(*args):
    return subprocess.check_output(args, timeout=15, text=True, stderr=subprocess.DEVNULL).strip()


def active():
    records = {}
    for line in capture("loginctl", "list-sessions", "--no-legend", "--no-pager").splitlines():
        sid = line.split()[0]
        try:
            values = capture("loginctl", "show-session", sid, "-p", "Id", "-p", "User", "-p", "Name", "-p", "Class",
                             "-p", "Service", "-p", "State", "-p", "Remote", "-p", "Type", "-p", "Seat",
                             "-p", "Active", "-p", "LockedHint")
        except subprocess.CalledProcessError:
            continue
        records[sid] = dict(row.split("=", 1) for row in values.splitlines())
    return records


def diagnostics():
    """Return bounded enum fields only. Never copy journal, state text, environment or account names."""
    def filtered(values, fields):
        return {key: values[key] if values.get(key) in allowed else "other" for key, allowed in fields.items()}

    units, sessions = {}, []
    try:
        fields = ",".join(("Id", *UNIT_FIELDS, "ExecMainStatus"))
        raw = capture("systemctl", "show", "--no-pager", "-p", fields, *UNITS)
        for block in raw.split("\n\n"):
            record = dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
            if record.get("Id") not in UNITS:
                continue
            item = filtered(record, UNIT_FIELDS)
            status = record.get("ExecMainStatus", "")
            if status.isascii() and status.isdigit() and len(status) <= 3 and int(status) <= 255:
                item["exit"] = int(status)
            units[record["Id"]] = item
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    try:
        sessions = [filtered(row, SESSION_FIELDS) for row in list(active().values())[:8]]
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return dict(units=units, sessions=sessions)


def wait(probe, seconds=100):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        ready = probe()
        if ready:
            return ready
        time.sleep(1)
    raise TimeoutError()


def marker(stage, **data):
    message = json.dumps(dict(trial=TRIAL, stage=stage, **data), separators=(",", ":"))
    with open("/dev/ttyS0", "wb", buffering=0) as port:
        port.write(b"\nIFW-LOGIN "+message.encode()+b"\n")


def live_session(session, sid):
    return (sid.isascii() and sid.isdecimal() and session.get("Id") == sid
            and session.get("Name") == USER and session.get("User") == str(UID)
            and session.get("Class") == "user" and session.get("Type") == "wayland"
            and session.get("Seat") == "seat0" and session.get("Remote") == "no"
            and session.get("Service") in ("gdm-autologin", "gdm-password"))


def foreground(name, expected):
    """Recheck the original seat before each desktop operation. Never unlock a session."""
    sid = expected["Id"]
    requested = False

    def report(reason):
        marker(name, session=sid, foreground=reason == "active", activation=requested, sessionCheck=reason)
        if reason != "active":
            raise RuntimeError()

    if not (live_session(expected, sid) and expected.get("State") == "active"
            and expected.get("Active") == "yes" and expected.get("LockedHint") == "no"):
        report("invalid-original")

    def check():
        records = active()
        current = records.get(sid)
        if not current:
            report("missing")
        if current.get("LockedHint") != "no":
            report("locked" if current.get("LockedHint") == "yes" else "unknown-lock")
        if current not in (expected, dict(expected, State="online", Active="no")):
            report("changed")
        others = [s for key, s in records.items() if key != sid and s.get("Seat") == "seat0"]
        if any(s.get("Class") != "greeter" for s in others):
            report("other-session")
        if current == expected:
            if any(s.get("Active") == "yes" or s.get("State") == "active" for s in others):
                if requested:
                    return False
                report("ambiguous-seat")
            return True
        if not requested:
            if len(others) != 1 or not all(others[0].get(k) == v for k, v in (
                    ("Service", "gdm-launch-environment"), ("Type", "wayland"), ("Remote", "no"),
                    ("State", "active"), ("Active", "yes"))):
                report("unexpected-greeter")
        return False

    try:
        if not check():
            if name != "enable" or expected["Service"] != "gdm-autologin":
                report("inactive")
            requested = True
            subprocess.run(["loginctl", "--no-ask-password", "activate", sid], check=True, timeout=10,
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            wait(check, 15)
    except subprocess.CalledProcessError:
        report("command-failed")
    except (TimeoutError, subprocess.TimeoutExpired):
        report("timeout")
    except (OSError, ValueError):
        report("unavailable")
    report("active")


def user(name, key="", *, session=None):
    desktop = name in ("enable", "logout", "reopen", "held-file", "late-file", "verify")
    if not desktop:
        marker(name)
    runtime = Path("/run/user")/str(UID)
    env = [f"HOME={HOME}", "LANG=C.UTF-8", "PATH=/usr/bin:/bin", "XDG_CURRENT_DESKTOP=GNOME",
           "XDG_SESSION_TYPE=wayland", f"XDG_RUNTIME_DIR={runtime}", f"DBUS_SESSION_BUS_ADDRESS=unix:path={runtime}/bus"]
    if desktop:
        def wayland():
            candidates = [s for s in runtime.glob("wayland-*") if s.is_socket() and s.stat().st_uid == UID]
            if len(candidates) == 1 and (runtime/"bus").is_socket():
                return candidates[0]
        env.append("WAYLAND_DISPLAY="+wait(wayland, 45).name)
        foreground(name, session)
    result = subprocess.run(["runuser", "-u", USER, "--", "env", "-i", *env,
                             "/usr/bin/python3", "-IB", "/mnt/observe.py", name], cwd=HOME, input=key,
                            text=True, capture_output=True, timeout=420 if name=="install" else 115)
    if result.returncode:
        # Keep raw output inside this disposable guest, including Flatpak diagnostics.
        details = {}
        try:
            record = json.loads(result.stdout)
            line = int(record["line"])
            if name == "install" and "install" in record:
                from bundle_install import filtered
                details["install"] = filtered(record["install"])
            if desktop and "editor" in record:
                from editor_diagnostics import filtered
                details["editor"] = filtered(record["editor"])
        except (ValueError, KeyError, TypeError):
            line = 0
        marker("observer-failure", status=result.returncode, line=line, **details)
        raise RuntimeError()
    return json.loads(result.stdout)


def graphical(previous=None):
    records = active()
    if previous in records:
        return
    for sid, session in records.items():
        if (live_session(session, sid) and session.get("State") == "active"
                and session.get("Active") == "yes" and session.get("LockedHint") == "no"):
            return session


def prepare():
    global UID
    assert (platform.freedesktop_os_release()["ID"] == "fedora" and platform.freedesktop_os_release()["VERSION_ID"] == "45"
            and Path("/sys/fs/selinux/enforce").read_text().strip() == "1"
            and [p.name for p in Path("/sys/class/net").iterdir()] == ["lo"])
    assert capture("findmnt", "-n", "-o", "LABEL", "-T", "/mnt") == "IFWLOGIN"
    capture("sha256sum", "--strict", "-c", "inputs.sha256")
    marker("live")
    capture("systemctl", "start", "--no-block", "multi-user.target")

    def account():
        try:
            identity = pwd.getpwnam(USER)
            if HOME.is_dir() and HOME.stat().st_uid == identity.pw_uid:
                return identity
        except KeyError:
            return None

    userinfo = wait(account, 90)
    UID = userinfo.pw_uid
    assert UID >= 1000 and userinfo.pw_dir == str(HOME)
    marker("live-account")
    assert capture("blkid", "-s", "LABEL", "-o", "value", "/dev/vdb") == "IFWSTORE"
    storage = HOME/".local/share/flatpak"
    capture("runuser", "-u", USER, "--", "mkdir", "-p", str(storage))
    assert storage.resolve(strict=True) == storage and not any(storage.iterdir())
    capture("mount", "-o", "nosuid,nodev", "/dev/vdb", str(storage))
    os.chown(storage, UID, userinfo.pw_gid)
    storage.chmod(0o700)
    capture("restorecon", str(storage))
    capture("modprobe", "fuse")
    assert Path("/dev/fuse").is_char_device()
    marker("graphical")
    capture("systemctl", "start", "--no-block", "graphical.target")
    first = wait(graphical, 135)
    wait(lambda: any(p.is_socket() for p in (Path("/run/user")/str(UID)).glob("wayland-*")), 45)
    shell = capture("gnome-shell", "--version")
    assert shell.startswith("GNOME Shell 51.")
    return first, shell


def ready_greeter(records, previous):
    """Only direct Return to an unambiguous local GDM seat after sign-out."""
    seat = [s for s in records.values() if s.get("Seat") == "seat0"]
    if previous in records or len(seat) != 1:
        return None
    session = seat[0]
    if all(session.get(key) == value for key, value in (
            ("Class", "greeter"), ("Service", "gdm-launch-environment"), ("Type", "wayland"),
            ("Remote", "no"), ("State", "active"), ("Active", "yes"), ("LockedHint", "no"))):
        return session.get("Id")


def next_graphical(previous):
    # logind can report an active seat before the Live user tile accepts keys.
    delays = (4, 15, 25)
    presses = 0
    greeter = due = None

    def next_session():
        nonlocal presses, greeter, due
        now = graphical(previous)
        if now or presses == len(delays):
            return now
        current = ready_greeter(active(), previous)
        if current != greeter:
            greeter = current
            due = time.monotonic() + delays[presses]
        elif greeter and time.monotonic() >= due:
            marker("greeter")
            presses += 1
            if presses < len(delays):
                due = time.monotonic() + delays[presses]
        return None

    return wait(next_session, 125)


def main():
    marker("supervisor")
    sys.path[:0] = [str(SEED), str(SEED/"drivers/prototype")]
    from relay import serve
    from immich_server import Peer, PERMISSIONS, create_api_keys

    first, shell = prepare()
    marker("first-session", session=first["Id"])
    install = user("install")
    if (SEED/"end_guest.py").is_file():
        import end_guest
        return end_guest.run(sys.modules[__name__], first, shell, install)
    with serve():
        marker("peer")
        _, (key,) = create_api_keys(Peer("127.0.0.1"), PERMISSIONS)
        enabled = user("enable", key, session=first)
        user("logout", session=first)
        wait(lambda: first["Id"] not in active() and not Path(f"/proc/{enabled['shell']}").exists())
        marker("signed-out")
        assert not any(s.get("Class") == "user" and s.get("Seat") == "seat0" for s in active().values())
        media = user("photo")
        second = next_graphical(first["Id"])
        marker("second-session", session=second["Id"])
        reopened = user("reopen", key, session=second)
    assert (Path("/sys/fs/selinux/enforce").read_text().strip() == "1"
            and [p.name for p in Path("/sys/class/net").iterdir()] == ["lo"])
    marker("complete", first=first, second=second, gnome=shell, installed=install, enabled=enabled,
           media=media, reopened=reopened, enforcing=True, loopback=True)


if __name__ == "__main__":
    assert __debug__ and Path(__file__) == SEED/"boot.py" and os.getuid() == 0
    os.chdir(SEED)
    TRIAL = (SEED/"trial-id").read_text().strip()
    assert Path("/sys/class/dmi/id/product_name").read_text().strip() == "IFW-Login-QA"
    assert Path("/sys/class/dmi/id/product_serial").read_text().strip() == TRIAL
    try:
        main()
    except Exception as error:
        frame = error.__traceback__
        while frame.tb_next and frame.tb_next.tb_frame.f_code.co_filename in (__file__, str(SEED/"end_guest.py")):
            frame = frame.tb_next
        marker("failed", error=type(error).__name__, line=frame.tb_lineno, diagnostics=diagnostics())
        sys.exit(1)

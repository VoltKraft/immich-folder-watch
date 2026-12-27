"""Offline validation for the separate, synthetic three-session upload trial."""
from datetime import datetime
import runpy
import shutil
import socket
import subprocess

from sources import DISCONNECT_REVISION, HERE, LOGOUT_REVISIONS, checked, menu, require, sha


FIXTURE = {
    "product_ime.py": "0eba261ecc0b7ae43a1d00a44aaa76b141af55783ebe7518cdb5a73fd118447e",
    "editor_disconnect.py": "36472ac8d44f1fdd705bfaef31c31a77e2e88afc67db6ae9d4e833211f30668a",
    "connection_stop.py": "98147a83957445bf09c56fc787619fe723b8463ef348e66846d9cbcca0ff5644",
    "connection_status.py": "6bb43bf569dcb2421ea6b7ed749be2f003f387879243cb4147f3c12bc871cde0",
}
FILES = {
    "existing.png": "eaa4a94ea300e0d2c775968cbe42f0b5b51ceafdeb73d64e9efddf6d4e880865",
    "held.png": "faf1e400128414c2065ca85c94b5c0809c4bdd0c48fbe52f94bf093efaacd4f5",
    "late.png": "46b1e30ff6748163eecba520c8d6625244e789786da19a6c7f39cdba96d0481b",
}
ROWS = [[1, "held.png", "5120d648-c202-45ac-8f83-f48d3aa90f16", 67, 0, 0],
        [2, "late.png", "b6927be8-2dd4-471d-a77b-a5aed51f4fc2", 67, 0, 0]]
STAGES = ("supervisor", "live", "live-account", "graphical", "first-session", "install", "peer",
          "enable", "logout", "signed-out", "second-session", "held-file", "late-file", "held",
          "logout", "release", "signed-out", "snapshot", "saved", "third-session", "verify", "complete")


def seed_files(seed, revision):
    require(revision in LOGOUT_REVISIONS, "Expected a reviewed session-end package")
    shutil.copyfile(HERE/"end_guest.py", seed/"end_guest.py")
    for filename, pin in FIXTURE.items():
        path = seed/filename
        folder = "prototype/shipping-handover/windows/" if filename == "product_ime.py" else "prototype/"
        original = menu.source(folder+filename, DISCONNECT_REVISION)
        candidate = subprocess.check_output(
            ["git", "show", f"{revision}:tools/rust-qa/{folder}{filename}"], cwd=menu.ROOT)
        require(candidate == original, "Review changes to the candidate upload observer")
        path.write_bytes(candidate)
        checked(path, pin)


def stage(events, event):
    """Allow at most three greeter presses at each confirmed signed-out boundary."""
    name = event["stage"]
    if name in ("failed", "observer-failure"):
        return
    index = sum(e["stage"] != "greeter" for e in events)
    require(index < len(STAGES) and all(e["stage"] not in ("failed", "observer-failure") for e in events),
            "Event after the end of the guest cycle")
    if name == "greeter":
        require(STAGES[index] in ("second-session", "third-session")
                and not (len(events) >= 3 and all(e["stage"] == "greeter" for e in events[-3:])),
                "Unexpected greeter")
    else:
        require(name == STAGES[index], "Wrong upload trial stage")


def permission_control():
    path = HERE.parents[1]/"shipping-handover/windows/product_ime.py"
    checked(path, FIXTURE["product_ime.py"])
    return runpy.run_path(str(path))


def validate(events, report):
    pin = report["package"]
    require(report.get("logoutUpload") is True and report["revision"] == pin["revision"] in LOGOUT_REVISIONS,
            "Expected the reviewed upload case")
    for i, event in enumerate(events):
        require(event["trial"] == report["trial"], "Wrong trial")
        stage(events[:i], event)
    ordered = [e for e in events if e["stage"] != "greeter"]
    require(tuple(e["stage"] for e in ordered) == STAGES, "Incomplete session-end trial")
    data = ordered[-1]
    control = permission_control()
    control["verify_peer"](data["access"])
    require(len(data["access"]["permissionProbes"]) >= 2 * len(control["PROBES"])
            and type(data["initialPings"]) is int and data["initialPings"] >= 2
            and data["baseline"] == "0 uploaded  ·  0 downloaded  ·  1 unchanged  ·  0 pending  ·  0 failed",
            "The original inventory or initial connection checks were incomplete")
    require(data["enforcing"] is True and data["loopback"] is True and data["gnome"].startswith("GNOME Shell 51.")
            and data["installed"] == dict(commit=pin["commit"], images=pin["images"]), "Guest or Flatpak mismatch")
    sessions = [data[k] for k in ("first", "second", "third")]
    ids = [s["Id"] for s in sessions]
    require(len(set(ids)) == 3 and len({s["User"] for s in sessions}) == 1, "New sessions for the same user required")
    for s, mark in zip(sessions, (4, 10, 19)):
        require(s["Name"] == "liveuser" and int(s["User"]) >= 1000 and s["Class"] == "user"
                and s["Id"] == ordered[mark]["session"] and s["Id"].isascii() and s["Id"].isdecimal()
                and s["Type"] == "wayland" and s["Seat"] == "seat0" and s["Remote"] == "no"
                and s["Service"] in ("gdm-autologin", "gdm-password") and s["State"] == "active"
                and s["Active"] == "yes" and s["LockedHint"] == "no", "Expected an unlocked Live session")
    for i, sid in ((7, ids[0]), (8, ids[0]), (11, ids[1]), (12, ids[1]), (14, ids[1]), (20, ids[2])):
        item = ordered[i]
        require(item["session"] == sid and item["sessionCheck"] == "active" and item["foreground"] is True
                and (item["activation"] is False or (item["activation"] is True and i == 7
                     and sessions[0]["Service"] == "gdm-autologin")), "Wrong foreground session")
    require(ordered[9]["session"] == ids[0] and ordered[13]["session"] == ordered[16]["session"] == ids[1],
            "Different logout owner")
    release = ordered[15]
    require(release["stopBeforeReply"] in ("EOF", "TCP reset") and release["workerPresent"] is True
            and type(release["logoutMs"]) is int and 0 <= release["logoutMs"] < 45000, "Missing held response")
    require(release["worker"]["state"] in ("R","S","D") and release["socketReadable"] is False
            and ordered[18]["reply"] == "sent", "Upload connection or worker already closed")
    require(ordered[18]["posts"] == ["held.png"] and ordered[18]["mappings"] == 1
            and data["posts"] == ["held.png", "late.png"], "Unexpected uploads")
    initial, owner, last = data["enabled"], data["owner"], data["reopened"]
    pids = [o[r] for o in (initial, owner, last) for r in ("editor", "worker", "shell")]
    require(len(set(pids)) == 9 and all(map(menu.positive, pids)) and initial["empty"] is True
            and owner["portalLogin"] is True and last["portalLogin"] is True and menu.digest(owner["entry"])
            and initial["entry"] == owner["entry"] == last["entry"] and menu.positive(owner["database"])
            and initial["database"] == owner["database"] == last["database"], "Changed login or profile")
    media = data["originals"]
    require(set(media) == set(FILES) and len({f["inode"] for f in media.values()}) == 3
            and all(menu.positive(media[n]["inode"]) and media[n]["sha256"] == digest
                    for n, digest in FILES.items()), "Changed originals")
    before, after = data["afterExit"], last["firstRestart"]
    for state, rows in ((before, ROWS[:1]), (after, ROWS)):
        require(state["originals"] == media and state["database"] == owner["database"]
                and state["rows"] == rows and len(state["clocks"]) == 1, "Changed saved rows or originals")
    require(datetime.fromisoformat(before["clocks"][0]) < datetime.fromisoformat(after["clocks"][0])
            and last["secondRestart"] == after and last["scan"] == dict(uploaded=0, downloaded=0, pending=0, failed=0),
            "Wrong account clock or repeat transfer")


def launch(build, out, report, command, consume):
    # No Immich server, Docker, serial relay, or guest network adapter.
    events = []
    keys, monitor = socket.socketpair()
    with keys, monitor, (out/"events.jsonl").open("x") as log:
        args = command(report["trial"], None, monitor.fileno())
        with menu.SLOT["_locked_args"](args, menu.SLOT["SLOT"]) as (cmd, slot), \
                subprocess.Popen(cmd, cwd=build, pass_fds=(slot, monitor.fileno()),
                                 stdin=subprocess.DEVNULL, stdout=subprocess.PIPE) as guest:
            monitor.close()
            try:
                consume(guest, keys, report["trial"], log, events, upload=True)
            finally:
                if guest.poll() is None:
                    guest.kill()
                    guest.wait()
    validate(events, report)
    report.update(events=sha(out/"events.jsonl"), uploads=events[-1]["posts"], restartUploads=[1, 0])

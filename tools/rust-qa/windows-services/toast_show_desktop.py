"""Bracket one public Show Desktop action on the dedicated, disposable Windows ARM64 console."""
import argparse
from contextlib import ExitStack
import ctypes as c
from ctypes import wintypes as w
import json
import os
from pathlib import Path, PureWindowsPath
import subprocess
import sys
import time

import toast_eligibility as e
from notification_host import HOST_FIELDS, ShellWitness


def location():
    return e.ART / ("toast-show-desktop-" + e.ARM) / "transition.json"


def save(path, report):
    tmp = path.with_suffix(".tmp")
    e.write(tmp, report)
    tmp.replace(path)


def host_key(row):
    shell = row["shell"]
    return tuple(shell[key] for key in HOST_FIELDS) if shell.get("verified") is True else None


def identity(window):
    return tuple(window.get(k) for k in ("hwnd", "pid", "tid", "class", "executable")) if window else None


def surface(row, original):
    # Match the same two physical points, Explorer process creation, Windows application and screen geometry.
    shell, app = row["shell"], row["application"]
    if (not host_key(original) or host_key(row) != host_key(original) or not row["stable"] or not original["stable"]
            or not app or identity(app) != identity(original["application"])
            or row["appCreation"] != original["appCreation"] or not row["appCreation"]
            or row["screen"] != original["screen"] or original["screen"] != original["application"]["rect"]
            or row["shell"]["context"] != original["shell"]["context"] or not row["systemApp"]
            or row["appSession"] != shell["taskbar_session"] or type(row["appIconic"]) is not bool
            or row["points"] != original["points"] or len(row["hits"]) != 2):
        return None
    center, bar = row["hits"]
    taskbar_hit = bool(bar and bar["hwnd"] == hex(shell["taskbar_hwnd"]) and bar["pid"] == shell["taskbar_pid"]
                       and bar["class"] == "Shell_TrayWnd")
    if (identity(center) == identity(app) and identity(row["foreground"]) == identity(app)
            and not row["appIconic"] and app["rect"] == row["screen"]
            and (taskbar_hit or identity(bar) == identity(app))):
        return "covered"
    foreground = row["foreground"]
    rect = app["rect"]
    if (not isinstance(rect, list) or len(rect) != 4 or rect != row["screen"] and not row["appIconic"]):
        return None
    if (center and center["pid"] == shell["shell_pid"] and center["class"] in ("Progman", "WorkerW")
            and foreground and foreground["pid"] == shell["shell_pid"]
            and foreground["class"] in ("Progman", "WorkerW", "Shell_TrayWnd") and taskbar_hit):
        return "desktop"
    return None


def original_foreground(row, session):
    app, shell = row["application"], row["shell"]
    return bool(shell.get("verified") is True and e.ordinary_console(shell["context"], "Default")
                and shell["taskbar_session"] == shell["context"]["session"] == session
                and app and app["class"] == "Windows.UI.Core.CoreWindow" and isinstance(app["executable"], str)
                and app["executable"].casefold() == "wwahost.exe" and row["systemApp"] and row["appSession"] == session
                and row["state"]["hresult"] == 0 and row["state"]["state"] == e.APP and surface(row, row) == "covered")


def snapshot(desk, state, original=None):
    with ExitStack() as held:
        api = e.Win32()
        context = desk.context()
        witness = ShellWitness(api, desk, context["session"], os.environ["SystemRoot"], held)
        shell = witness.sample()
        row = dict(shell=shell, stable=False, state=state.sample(), application=None, appCreation=None, appSession=None,
                   systemApp=False, appIconic=None, screen=None, foreground=None, points=[], hits=[])
        if not shell["verified"]:
            return row
        foreground = desk.foreground()
        hwnd = int(original["application"]["hwnd"], 16) if original else foreground
        app = desk.window(hwnd)
        root = desk.window(shell["shell_hwnd"])
        bar = desk.window(shell["taskbar_hwnd"])
        if not (app and root and bar):
            return row
        process = api.open(0x101000, False, app["pid"])
        if not process:
            return row
        held.callback(api.close, process)
        size, path = w.DWORD(32768), c.create_unicode_buffer(32768)
        if not desk.image(process, 0, path, c.byref(size)):
            return row
        row.update(application=app, appCreation=api.process_identity(process), appSession=desk.pid_session(app["pid"]),
                   systemApp=PureWindowsPath(path.value) == PureWindowsPath(os.environ["SystemRoot"], "System32", "WWAHost.exe"),
                   appIconic=bool(desk.iconic(hwnd)), screen=root["rect"], foreground=desk.window(foreground))
        for rect in (root["rect"], bar["rect"]):
            if not isinstance(rect, list) or len(rect) != 4 or rect[0] >= rect[2] or rect[1] >= rect[3]:
                return row
            x, y = (rect[0] + rect[2]) // 2, (rect[1] + rect[3]) // 2
            row["points"].append([x, y])
            hit = desk.point_window(w.POINT(x, y))
            row["hits"].append(desk.window(desk.ancestor(hit, 2)) if hit else None)
        repeat_hits = [desk.window(desk.ancestor(desk.point_window(w.POINT(x, y)), 2)) for x, y in row["points"]]
        row["stable"] = bool(repeat_hits == row["hits"] and witness.wait_process(process, 0) == 258 and desk.window(hwnd) == app
                             and row["appIconic"] == bool(desk.iconic(hwnd)) and shell == witness.sample()
                             and desk.foreground() == foreground and row["systemApp"]
                             and row["appSession"] == context["session"])
        return row


def poll(read, classify, timeout=6, stable_for=.75):
    deadline = time.monotonic() + timeout
    previous, since = None, 0
    while True:
        row = read()
        now, state = time.monotonic(), classify(row)
        if state != previous:
            previous, since = state, now
        if state and now - since >= stable_for:
            return row
        if now >= deadline:
            return {**row, "stable": False}
        time.sleep(.15)


def venue():
    if e.dedicated() != e.SHOW_MODE:
        raise ValueError("Show Desktop requires its own hosted ARM64 job")
    desk, state = e.Desktop(), e.NotificationState()
    native = e.identity(desk.context())
    return native, lambda original=None: snapshot(desk, state, original)


def load_current(path, native):
    report = json.loads(path.read_bytes())
    if report["venue"] != native or not original_foreground(report["before"], native["session"]):
        raise ValueError("Show Desktop receipt belongs to another job, session or foreground")
    return report


def invoke(action):
    # The hidden native PowerShell host prepares COM before asking for its final physical/identity read.
    powershell = Path(os.environ["SystemRoot"], "System32/WindowsPowerShell/v1.0/powershell.exe")
    subprocess.run([powershell, "-NoProfile", "-NoLogo", "-NonInteractive", "-STA", "-ExecutionPolicy", "Bypass",
                    "-File", e.HERE / "toast_show_desktop.ps1", "-Action", action,
                    "-Python", sys.executable], check=True, timeout=30,
                   creationflags=subprocess.CREATE_NO_WINDOW)


def arm(action):
    native, read = venue()
    path = location()
    report = load_current(path, native)
    original = report["before"]
    expected = "covered" if action == "show" else "desktop"
    key = action + "Intent"
    current = read(original)
    if (key in report or surface(current, original) != expected or action == "restore" and "showIntent" not in report
            or action == "show" and not original_foreground(current, native["session"])):
        raise ValueError("The original Shell and visible desktop no longer qualify for this single action")
    # Only the process that reserves this run's action may deliver the toggle.
    with path.with_name(action + ".permit").open("x", encoding="ascii") as permit:
        permit.write(native["head"] + "\n")
    report[key] = current
    save(path, report)


def show():
    native, read = venue()
    path = location()
    path.parent.mkdir(exist_ok=False)
    prior = json.loads((e.ART / ("toast-eligibility-" + e.ARM) / "wait.json").read_bytes())
    if not e.completed_wait(prior, e.SHOW_MODE) or any(prior[key] != val for key, val in native.items()):
        raise ValueError("Missing this console's original transition from quiet time to app state")
    before = read()
    report = dict(venue=native, before=before)
    save(path, report)
    if not original_foreground(before, native["session"]) or not from_wait(before, prior):
        raise ValueError("Expected the waiting trial's full-screen Windows app over its original Explorer")
    invoke("show")
    report = load_current(path, native)
    after = poll(lambda: read(before), lambda row: surface(row, before) == "desktop")
    report["afterShow"] = after
    save(path, report)
    if surface(after, before) != "desktop":
        raise ValueError("The original Explorer desktop did not become visible")
    permit = after if eligible(after, before) else poll(lambda: read(before), lambda row: eligible(row, before))
    report["senderEligibility"] = permit
    save(path, report)
    if not eligible(permit, before):
        raise ValueError("The exposed Explorer did not reach the notification eligibility state")


def from_wait(row, prior):
    last = prior["samples"][-1]["windows"]
    for role in ("foreground", "shell"):
        item = last[role]
        if item["sameOwner"] is not True or item["session"] != prior["session"] or not item["window"]:
            return False
    shell = last["shell"]["window"]
    return (row["application"] == last["foreground"]["window"]
            and shell["hwnd"] == hex(row["shell"]["shell_hwnd"]) and shell["pid"] == row["shell"]["shell_pid"]
            and shell["tid"] == row["shell"]["shell_tid"])


def eligible(row, original):
    return surface(row, original) == "desktop" and row["state"]["hresult"] == 0 and row["state"]["state"] == e.ACCEPTS


def guard(native, desk, state):
    report = load_current(location(), native)
    original = report["before"]
    if not (surface(report["afterShow"], original) == "desktop" and eligible(report["senderEligibility"], original)
            and "restoreIntent" not in report):
        raise ValueError("Missing the active Show Desktop observation")
    row = snapshot(desk, state, original)
    if not eligible(row, original):
        raise ValueError("The actual Explorer surface changed before launching the sender")
    return row


def restore():
    native, read = venue()
    path = location()
    if not path.exists():
        return
    report = json.loads(path.read_bytes())
    if report["venue"] != native:
        raise ValueError("The desktop receipt belongs to another job or console")
    if "showIntent" not in report:
        return
    original = load_current(path, native)["before"]
    # A timed-out COM call can already have switched. Read the screen again before authorizing an inverse.
    current = poll(lambda: read(original), lambda row: surface(row, original))
    state = surface(current, original)
    report["beforeRestore"] = current
    save(path, report)
    if state == "desktop":
        if "restoreIntent" in report:
            raise ValueError("The previous restore request has no confirmed physical readback")
        invoke("restore")
    elif state != "covered":
        raise ValueError("Cannot attribute the current surface to the recorded switch")
    report = load_current(path, native)
    result = poll(lambda: read(original), lambda row: surface(row, original) == "covered")
    report["afterRestore"] = result
    save(path, report)
    if surface(result, original) != "covered":
        raise ValueError("The original full-screen foreground and physical hits were not restored")


def verify(path, native, launch_rows, wait, timing):
    report = json.loads(path.read_bytes())
    before = report["before"]
    restore_from = surface(report["beforeRestore"], before)
    if (report["venue"] != native or not original_foreground(before, native["session"]) or not from_wait(before, wait)
            or restore_from not in ("desktop", "covered") or (restore_from == "desktop") != ("restoreIntent" in report)
            or surface(report["showIntent"], before) != "covered" or not original_foreground(report["showIntent"], native["session"])
            or surface(report["afterShow"], before) != "desktop" or not eligible(report["senderEligibility"], before) or not launch_rows
            or any(not eligible(row, before) for row in launch_rows)
            or "restoreIntent" in report and surface(report["restoreIntent"], before) != "desktop"
            or surface(report["afterRestore"], before) != "covered"):
        raise ValueError("The original foreground, exposed Shell, sender launch and restoration do not agree")
    # All snapshots come from the same native counter. A restore cannot precede the qualified send.
    ordered = [before, report["showIntent"], report["afterShow"]]
    if report["senderEligibility"] != report["afterShow"]:
        ordered.append(report["senderEligibility"])
    ordered.extend([*launch_rows, report["beforeRestore"]])
    if "restoreIntent" in report:
        ordered.append(report["restoreIntent"])
    ordered.append(report["afterRestore"])
    rollback = report["beforeRestore"]["state"]
    if (wait["samples"][-1]["windows"]["endQpc"] > before["state"]["beginQpc"] or rollback["beginQpc"] < timing[2]
            or any(left["state"]["endQpc"] > right["state"]["beginQpc"] for left, right in zip(ordered, ordered[1:]))):
        raise ValueError("The Show Desktop observations do not follow the original sender order")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    args = parser.add_mutually_exclusive_group(required=True)
    args.add_argument("--arm", choices=("show", "restore"))
    args.add_argument("--show", action="store_true")
    args.add_argument("--restore", action="store_true")
    command = parser.parse_args()
    if command.arm:
        arm(command.arm)
    elif command.show:
        show()
    else:
        restore()

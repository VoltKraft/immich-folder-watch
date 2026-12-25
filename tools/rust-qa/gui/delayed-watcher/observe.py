"""Observe registration calls and their replies, then reopen the original X11 window."""
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import select
import sys
import time

from gi.repository import Gio, GLib

sys.path[:0] = ["/gui", "/driver"]
from native import BUS_NAME, X11Observer, action, desktop_owner
from session import check_alive, checked_start, fresh_profile, private_session, stop, wait_for

WORK = Path("/qa")
WATCHER = "org.kde.StatusNotifierWatcher"
DBUS = "org.freedesktop.DBus"
CONTROL = "org.example.IfwDelayedWatcher"


def registrations(trace, gui, watcher):
    lines = trace.read_text().splitlines()
    requests = {}
    for index, line in enumerate(lines):
        request = re.fullmatch(r"method call time=([\d.]+) sender=" + re.escape(gui) + " -> destination=" +
                               re.escape(watcher) + r" serial=(\d+) path=/StatusNotifierWatcher; interface=" +
                               re.escape(WATCHER) + "; member=RegisterStatusNotifierItem", line)
        if request and index + 1 < len(lines):
            if lines[index + 1].strip() != f'string "{BUS_NAME}"':
                raise ValueError("Registration did not advertise the primary's own name")
            requests[int(request[2])] = {"requestLine": index + 1, "requestTime": float(request[1])}
            continue
        reply = re.fullmatch(r"(error|method return) time=[\d.]+ sender=" + re.escape(watcher) +
                             " -> destination=" + re.escape(gui) +
                             r" (?:error_name=([\w.]+)|serial=\d+) reply_serial=(\d+)", line)
        if reply and int(reply[3]) in requests:
            requests[int(reply[3])].update(replyLine=index + 1, outcome=reply[2] or reply[1])
    return requests


def menu_event_serials(trace_lines, watcher, gui):
    """Bind the live menu selections to accepted calls from the registered watcher."""
    serials = {}
    for index, line in enumerate(trace_lines):
        event = re.fullmatch(r"method call time=[\d.]+ sender=" + re.escape(watcher) + " -> destination=" +
                             re.escape(gui) + r" serial=(\d+) path=/StatusNotifierItem/Menu; "
                             r"interface=com\.canonical\.dbusmenu; member=Event", line)
        if event:
            body = [s.strip() for s in trace_lines[index + 1:index + 5]]
            if body[1:] != ['string "clicked"', 'variant       string ""', 'uint32 0']:
                raise ValueError(f"Unexpected menu event body: {body}")
            serial = int(event[1])
            reply = re.compile(r"method return time=[\d.]+ sender=" + re.escape(gui) + " -> destination=" +
                               re.escape(watcher) + rf" serial=\d+ reply_serial={serial}")
            if not any(reply.fullmatch(response) for response in trace_lines[index + 1:]):
                raise ValueError(f"The GUI did not acknowledge the watcher's menu call {serial}")
            serials[serial] = body[0]
    return serials


def observe():
    inputs = json.loads((WORK / "inputs.json").read_bytes())
    if (Path.home() != Path("/tmp/home") or os.environ.get("DBUS_SESSION_BUS_ADDRESS") != "unix:path=/tmp/session-bus"
            or any(os.readlink(f"/proc/self/ns/{n}") == old for n, old in inputs["namespaces"].items())):
        raise RuntimeError("Use the isolated delayed-watcher launcher")
    os.umask(0o077)
    Path.home().mkdir()
    Path("/tmp/runtime").mkdir()
    media = WORK / "files"
    media.mkdir()
    (media / "first.jpg").write_bytes(b"one")
    env = fresh_profile(WORK / "profile", media)
    env.update(HOME="/tmp/home", XDG_RUNTIME_DIR="/tmp/runtime", LC_ALL="C.UTF-8")
    log, peer_log, trace = (WORK / name for name in ("gui.log", "watcher.log", "bus.log"))
    historical = inputs["historicalControl"]
    with ExitStack() as stack:
        display, server = private_session(stack)
        x = X11Observer(display)
        bus = Gio.bus_get_sync(Gio.BusType.SESSION)

        def call(name, path, interface, method, args=None):
            return bus.call_sync(name, path, interface, method, args, None,
                                 Gio.DBusCallFlags.NO_AUTO_START, 4000, None).unpack()

        def query(method, name):
            value, = call(DBUS, "/org/freedesktop/DBus", DBUS, method, GLib.Variant("(s)", (name,)))
            return value

        monitor = checked_start(stack, ["stdbuf", "-oL", "dbus-monitor", "--session",
            f"type='signal',interface='{DBUS}',member='NameOwnerChanged',arg0='{WATCHER}'",
            f"type='method_call',interface='{WATCHER}'", f"type='method_call',interface='{CONTROL}'",
            "type='method_call',interface='com.canonical.dbusmenu'", "type='method_return'", "type='error'"], trace)
        wait_for(lambda: check_alive(monitor, trace) or "member=NameLost" in trace.read_text(),
                 5, "The bus monitor did not begin recording")
        primary = checked_start(stack, ["/app/native-gui-assessment"], log, env=env)
        window = wait_for(lambda: check_alive(primary, log) or x.poll(), 12, "The initial editor did not appear")
        wait_for(lambda: check_alive(primary, log) or "INVENTORY_COMPLETE files=1 changed=0 pass=1" in log.read_text(),
                 8, "The original worker did not inventory the synthetic folder")
        owner = desktop_owner()
        if (owner["pid"] != primary.pid or not Path(f"/proc/{primary.pid}/exe").samefile("/app/native-gui-assessment")
                or "READY Visible Unavailable" not in log.read_text().splitlines()):
            raise ValueError("Expected the elected visible GUI without a tray")
        worker, = re.findall(r"^INVENTORY_WORKER pid=(\d+)$", log.read_text(), re.M)
        proc = Path("/proc") / worker
        fd = os.pidfd_open(int(worker))
        stack.callback(os.close, fd)
        exited = select.poll()
        exited.register(fd, select.POLLIN)
        if (not (proc / "exe").samefile("/app/ifw-performance-worker")
                or int((proc / "stat").read_text().rsplit(")", 1)[1].split()[1]) != primary.pid):
            raise ValueError("Unexpected inventory child or executable")
        x.close()
        wait_for(lambda: check_alive(primary, log) or (not x.poll() and "WINDOW_HIDDEN" in log.read_text()),
                 5, "The initial X11 editor did not hide")
        peer = checked_start(stack, [sys.executable, "-B", "/gui/delayed-watcher/peer.py"], peer_log)
        wait_for(lambda: check_alive(peer, peer_log) or "OWNED :" in peer_log.read_text(), 4, "No watcher owner")
        watcher = query("GetNameOwner", WATCHER)
        if query("GetConnectionUnixProcessID", watcher) != peer.pid:
            raise ValueError("The fixture peer did not acquire the watcher name")
        gui = owner["busName"]

        def hidden():
            check_alive(primary, log)
            check_alive(peer, peer_log)
            if x.poll() or exited.poll(0):
                raise ValueError("The hidden editor or its original worker changed before tray activation")

        transient = {DBUS + ".Error." + name for name in ("UnknownMethod", "UnknownObject", "UnknownInterface")}
        def saw_missing_export():
            hidden()
            return any(row.get("outcome") in transient for row in registrations(trace, gui, watcher).values())

        wait_for(saw_missing_export, 5, "Missing wire error from the unique owner before SNI export")
        first_error = time.monotonic()
        def ready_to_export():
            hidden()
            if time.monotonic() - first_error < 2:
                return False
            errors = [r for r in registrations(trace, gui, watcher).values() if r.get("outcome") in transient]
            return errors if historical or len(errors) >= 2 else None

        wait_for(ready_to_export, 5, "Expected multiple unanswered export attempts during the two-second hold")
        call(watcher, "/Observer", CONTROL, "Export")
        if f"EXPORTED {watcher}" not in peer_log.read_text().splitlines():
            raise ValueError("The original peer did not finish exporting its watcher")
        registration = f"REGISTERED {BUS_NAME} {gui}"
        ack = f"TRAY_REGISTRATION owner={watcher} confirmed={watcher} available=true"

        def recovered():
            hidden()
            return registration in peer_log.read_text().splitlines() and ack in log.read_text().splitlines()

        if historical:
            until = time.monotonic() + 5
            while time.monotonic() < until:
                if recovered():
                    raise ValueError("The historical GUI unexpectedly recovered the same owner")
                time.sleep(.04)
        else:
            wait_for(recovered, 8, "The same watcher owner did not receive and acknowledge a new registration")
        (media / "hidden.jpg").write_bytes(b"two")
        scan = wait_for(lambda: hidden() or re.search(r"^INVENTORY_COMPLETE files=2 changed=1 pass=\d+$",
                        log.read_text(), re.M), 8, "The original hidden worker missed the new file")
        if query("GetNameOwner", WATCHER) != watcher or desktop_owner() != owner:
            raise ValueError("The watcher or original GUI owner changed")
        if historical:
            action("quit")
        else:
            call(watcher, "/Observer", CONTROL, "Open")
            wait_for(lambda: check_alive(primary, log) or x.poll() == window, 6, "Tray Open did not remap the original XID")
            if desktop_owner() != owner or exited.poll(0):
                raise ValueError("Tray Open changed the original GUI or worker identity")
            call(watcher, "/Observer", CONTROL, "Quit")
        if primary.wait(timeout=10) != 0:
            raise ValueError("The GUI did not exit cleanly")
        lines = log.read_text().splitlines()
        drained = lines[-1]
        if (not re.fullmatch(r"DRAINED passes=[1-9]\d*", drained) or not exited.poll(0) or x.poll()
                or query("NameHasOwner", BUS_NAME) or query("GetNameOwner", WATCHER) != watcher
                or lines.count(f"WORKER_EXIT pid={worker} reason=quit success=true") != 1
                or [line for line in lines if line.startswith("INVENTORY_WORKER ")] != [f"INVENTORY_WORKER pid={worker}"]):
            raise ValueError("Quit did not release the original GUI and drain its sole worker")
        stop(monitor)
        wire = registrations(trace, gui, watcher)
        outcomes = [row.get("outcome") for row in wire.values()]
        success = [] if historical else ["method return"]
        if (not outcomes or outcomes[0] not in transient or [val for val in outcomes if val not in transient] != success
                or outcomes[-1] not in (transient if historical else success)
                or (historical and len(outcomes) != 1)
                or peer_log.read_text().splitlines().count(registration) != len(success)
                or lines.count(ack) != len(success)):
            raise ValueError(f"Unexpected wire, peer or GUI registration outcomes: {wire}")
        trace_lines = trace.read_text().splitlines()
        changes = [i for i, line in enumerate(trace_lines) if line.endswith("member=NameOwnerChanged")]
        if (len(changes) != 1 or [s.strip() for s in trace_lines[changes[0] + 1:changes[0] + 4]] !=
                [f'string "{WATCHER}"', 'string ""', f'string "{watcher}"']):
            raise ValueError("Expected exactly one watcher ownership transition on the wire")
        export, = [line for line in trace_lines if line.endswith(f"path=/Observer; interface={CONTROL}; member=Export")
                   and f"-> destination={watcher} " in line]
        export_time = float(export.split("time=", 1)[1].split()[0])
        first_request = next(iter(wire.values()))["requestTime"]
        if export_time - first_request < 2 or (not historical and list(wire.values())[-1]["requestTime"] < export_time):
            raise ValueError("Expected controlled SNI export after the two-second hold and before the accepted retry")
        clicks = [line for line in peer_log.read_text().splitlines() if line.startswith("CLICKED ")]
        expected_clicks = [] if historical else [f"CLICKED 1 Open GUI {gui}", f"CLICKED 3 Quit {gui}"]
        menu_serials = menu_event_serials(trace_lines, watcher, gui)
        if clicks != expected_clicks or list(menu_serials.values()) != ([] if historical else ["int32 1", "int32 3"]):
            raise ValueError("The registered watcher did not deliver the expected menu events")
        return {"display": server, "gui": owner, "watcher": {"owner": watcher, "pid": peer.pid},
                "registrations": wire, "exportAfterFirstCallSeconds": round(export_time - first_request, 6),
                "historicalControl": historical, "sameOwnerRecovered": not historical,
                "originalWindow": window, "reopenedWindow": None if historical else window,
                "worker": int(worker), "hiddenScan": scan[0], "menuEvents": clicks,
                "menuEventSerials": menu_serials, "drained": drained,
                "workerPidfdExited": True, "guiExit": primary.returncode, "guiNameReleased": True}


if __name__ == "__main__":
    (WORK / "result.json").write_text(json.dumps(observe(), indent=2) + "\n")

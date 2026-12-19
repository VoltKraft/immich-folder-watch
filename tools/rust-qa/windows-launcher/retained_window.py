"""Observe the lifetime, renderer and focus of the one retained Windows GUI root."""
import ctypes as c
from ctypes import wintypes as w
from pathlib import Path
import re
import runpy
import time

from win32 import bind
from window_readback import desktop_windows, visible_surface

ARM64_PROFILE = "ordinary-arm64-dx12"
RETAINED_SUBJECTS = ("retained", ARM64_PROFILE)
LIFETIME = Path(__file__).resolve().parents[1] / "windows-warm-window/window_lifetime.py"
WindowLifetime = runpy.run_path(str(LIFETIME), run_name="ifw_launcher_window_lifetime")["WindowLifetime"]


class ShowOrderUnavailable(Exception):
    """The two Windows uptime samples do not establish the order of activation and SHOW."""


def event_uptime(tick, near):
    # The observation is bounded to 35 seconds. Use the closest DWORD epoch, including a preceding tick.
    if not 0 <= tick <= 0xffffffff:
        return None
    delta = ((tick - near + 0x80000000) & 0xffffffff) - 0x80000000
    return near + delta


def check_keyboard_resume(cycle):
    """Bind the passive query to the original desktop root and the F24 handler's suspended child."""
    retained = cycle["retainedWindow"]
    probe = retained["afterKeyboardResume"]
    root = probe["root"]
    start = cycle["suspendedSecondary"]
    child = cycle["inputGesture"]["created"]
    events = retained["reopened"]["events"]
    if (root["pid"] != cycle["primaryPid"] or root["hwnd"] != cycle["reopenedWindow"]
            or root["hwnd"] != cycle["initialWindow"] or root["tid"] <= 0
            or any(retained[phase][key] != root[key] for phase in ("first", "hidden", "reopened")
                   for key in ("hwnd", "pid", "tid"))
            or [(e["event"], e["hwnd"], e["root"]) for e in events] != [
                ("hide", root["hwnd"], True), ("show", root["hwnd"], True)]
            or [item[:2] for item in retained["lifetimeBeforeQuit"]] != [[root["hwnd"], "create"]]
            or probe["primaryCreation100ns"] != cycle["primaryCreation100ns"]
            or (probe["secondaryPid"], probe["secondaryCreation100ns"]) != (child["pid"], child["creation100ns"])
            or (child["pid"], child["creation100ns"]) != (start["pid"], start["creation100ns"])
            or (start["pid"], start["creation100ns"]) != (cycle["secondaryPid"], cycle["secondaryCreation100ns"])
            or not 0 < min(probe["primaryCreation100ns"], probe["secondaryCreation100ns"])
            or probe["secondaryPid"] == root["pid"]):
        raise ValueError("The F24 resume query identified a different process or root")
    if (probe["state"] not in ("visible", "retainedRootHidden")
            or not 0 <= child["tick"] <= start["tick"] <= probe["resumeReturnedMs"]
            or not probe["resumeReturnedMs"] <= probe["queryBeganMs"] <= start["resumeReturnedMs"]
            or not 0 < probe["queryBeganQpc"] <= probe["queryEndedQpc"] or probe["qpcFrequency"] <= 0
            or not 0 <= start["events"] <= probe["cursorBeforeQuery"] <= probe["eventCursor"]):
        raise ValueError("The F24 visibility query did not follow the successful secondary resume")


def check_keyboard_show(cycle):
    """Recompute the ordering of the external root SHOW from the recorded F24 observations."""
    retained = cycle["retainedWindow"]
    show = retained["secondaryShow"]
    start = cycle["suspendedSecondary"]
    hwnd = cycle["reopenedWindow"]
    original = retained["first"]
    if (original["hwnd"] != hwnd or original["pid"] != cycle["primaryPid"] or original["tid"] <= 0
            or any(retained[phase][k] != original[k] for phase in ("hidden", "reopened")
                   for k in ("pid", "tid", "hwnd", "title", "desktop"))):
        raise ValueError("The original keyboard launch window changed during reopening")
    if "keyboardHook" in retained:
        count = retained["keyboardHook"]["count"]
        captured = retained["keyboardHook"]["rootEvents"]
    else:
        # The original snapshot saved the last sixteen events without their absolute offsets.
        recent = cycle["windowReadbacks"]["reopen"]["recentPrimaryEvents"]
        if len(recent) >= 16:
            raise ValueError("The original F24 receipt lacks an absolute hook cursor")
        count = len(recent)
        captured = [{"index": i, "event": e} for i, e in enumerate(recent) if e["hwnd"] == hwnd]
    events = [r["event"] for r in captured]
    if (events != [retained["first"]["showEvent"], retained["hidden"]["hideEvent"], show["showEvent"]]
            or events[1:] != retained["reopened"]["events"]
            or [(e["hwnd"], e["event"], e["root"]) for e in events] != [
                (hwnd, "show", True), (hwnd, "hide", True), (hwnd, "show", True)]):
        raise ValueError("The keyboard launcher did not observe exactly one original root reopen")
    first, hidden, reopened = [r["index"] for r in captured]
    earliest, release, observed = show["earliestMs"], show["releasedByMs"], show["observedMs"]
    stamp = event_uptime(events[-1]["winEventTimeMs"], earliest)
    if (not 0 <= first < hidden < start["events"] <= reopened < count
            or (earliest, release) != (start["tick"], start["resumeReturnedMs"])
            or not 0 <= earliest <= release <= observed <= earliest + 35_000
            or stamp is None or not earliest <= stamp <= observed or stamp != show["showMs"]
            or show["distinctTicks"] is not (stamp > release)):
        raise ValueError("The root SHOW lies outside the recorded secondary or hook interval")

    expected = "distinctTicks" if stamp > release else None
    resume = retained.get("afterKeyboardResume")
    if resume is not None:
        check_keyboard_resume(cycle)
        if resume["eventCursor"] > count:
            raise ValueError("The post-resume cursor exceeds the original hook stream")
        if resume["state"] == "retainedRootHidden":
            if resume["eventCursor"] > reopened or resume["queryBeganMs"] > stamp:
                raise ValueError("The root SHOW predates the post-resume hidden observation")
            if stamp == release and resume["cursorBeforeQuery"] == resume["eventCursor"]:
                expected = "hiddenAfterSecondaryResume"

    acknowledged = retained.get("afterTrigger")
    if acknowledged is not None:
        if (acknowledged["field"] != "secondaryShow" or acknowledged["pid"] != cycle["primaryPid"]
                or acknowledged["trigger"] != {"secondaryPid": cycle["secondaryPid"]}):
            raise ValueError("The post-IPC observation belongs to another launcher")
        if acknowledged["state"] == "retainedRootHidden":
            root = acknowledged["root"]
            if (any(root[k] != retained["reopened"][k] for k in ("pid", "tid", "hwnd", "title", "desktop"))
                    or not release <= acknowledged["queryBeganMs"] <= stamp
                    or not start["events"] <= acknowledged["eventCursor"] <= reopened):
                raise ValueError("The root SHOW predates or differs from the post-IPC hidden observation")
            expected = "observedHiddenAfterTrigger"
        elif acknowledged["state"] != "visible":
            raise ValueError("The post-IPC observation did not identify the retained keyboard root")
    if show["status"] != "ordered" or expected is None or show.get("basis") != expected:
        raise ValueError("The original keyboard SHOW is not ordered by the claimed observation")
    if expected == "hiddenAfterSecondaryResume" and show["rootEventsAfterResumeQuery"] != [events[-1]]:
        raise ValueError("The post-resume cursor did not precede this original root SHOW")


class GuiThreadInfo(c.Structure):
    _fields_ = [("size", w.DWORD), ("flags", w.DWORD), ("active", w.HWND), ("focus", w.HWND),
                ("capture", w.HWND), ("menu", w.HWND), ("moveSize", w.HWND), ("caret", w.HWND), ("rect", w.RECT)]


def focus_sample(desk, windows, hwnd):
    """Query the owned GUI thread without activating or attaching to an input queue."""
    owner = w.DWORD()
    tid = windows.owner(hwnd, c.byref(owner))
    if not tid or owner.value != windows.pid:
        raise ValueError("The window for the passive focus observation changed owners")
    get = bind(c.WinDLL("user32", use_last_error=True), "GetGUIThreadInfo", w.BOOL, w.DWORD, c.POINTER(GuiThreadInfo))
    info = GuiThreadInfo(size=c.sizeof(GuiThreadInfo))
    foreground = desk.foreground() == hwnd
    if not get(tid, c.byref(info)):
        return dict(thread=tid, foreground=foreground, active=False, focused=False, queryError=c.get_last_error())
    child_pid = w.DWORD()
    own_focus = bool(info.focus and windows.owner(info.focus, c.byref(child_pid)) == tid
                     and child_pid.value == windows.pid and windows.ancestor(info.focus, 2) == hwnd)
    return dict(thread=tid, foreground=foreground and desk.foreground() == hwnd, active=info.active == hwnd,
                focused=own_focus, queryError=0)


def observe_focus(desk, windows, hwnd, record, *, required=True):
    """Wait up to two seconds for foreground, active window and owned keyboard focus on this root."""
    end = time.monotonic() + 2
    record.update(applicable=True, observed=False, samples=0)
    while True:
        record["sameWindowVisible"] = windows.visible() == hwnd
        if not record["sameWindowVisible"]:
            break
        sample = focus_sample(desk, windows, hwnd)
        record.update(samples=record["samples"] + 1, lastSample=sample)
        if sample["foreground"] and sample["active"] and sample["focused"]:
            record["observed"] = True
            return
        if time.monotonic() >= end:
            break
        time.sleep(.05)
    if required:
        raise ValueError("The retained GUI did not acquire foreground and keyboard focus on its original input desktop")


def arm64_presentation(fields, rows, before_quit):
    wait = [line for line in rows if line.startswith("GRAPHICS_DX12_WAIT ")]
    if wait != ["GRAPHICS_DX12_WAIT generation=1 policy=Wait"]:
        raise ValueError("The ordinary ARM64 build must retain its selected DX12 wait policy")
    fields["GRAPHICS_DX12_WAIT"] = wait
    caps, active = fields["GRAPHICS_SURFACE"], fields["GRAPHICS_PRESENT"]
    adapter = re.fullmatch(r"ADAPTER Dx12 (Other|IntegratedGpu|DiscreteGpu|VirtualGpu|Cpu) (.+)", fields["ADAPTER"][0])
    if adapter is None:
        raise ValueError("Missing the native ARM64 DX12 adapter type and name")
    if adapter[1] != "Cpu":
        if caps or active:
            raise ValueError("The CPU presentation policy was applied to another native adapter")
        return
    match = (re.fullmatch(r"GRAPHICS_SURFACE generation=1 desktop=WindowsDx12Cpu offered=\[([A-Za-z0-9, ]*)\]", caps[0])
             if len(caps) == 1 else None)
    if match is None:
        raise ValueError("Missing the ordinary DX12 CPU surface's native presentation modes")
    modes = match[1].split(", ") if match[1] else []
    if any(not re.fullmatch(r"[A-Za-z][A-Za-z0-9]*", mode) for mode in modes) or len(set(modes)) != len(modes):
        raise ValueError("Malformed native DX12 CPU surface capabilities")
    mailbox = ["GRAPHICS_PRESENT generation=1 desktop=WindowsDx12Cpu mode=Mailbox latency=Some(1)"]
    if "Mailbox" in modes:
        if active != mailbox and not (before_quit and not active):
            raise ValueError("The offered ARM64 CPU Mailbox was not applied with a single queued frame")
    elif active:
        raise ValueError("The ARM64 DX12 CPU surface did not offer the applied Mailbox mode")


def graphics(log, record, *, before_quit=True, subject="retained"):
    rows = log.splitlines()
    fields = {name: [line for line in rows if line.startswith(name + " ")]
              for name in ("GRAPHICS_ATTEMPT", "GRAPHICS_MEMORY", "GRAPHICS_READY", "ADAPTER",
                           "GRAPHICS_SURFACE", "GRAPHICS_PRESENT")}
    record["renderer"] = fields
    if (fields["GRAPHICS_ATTEMPT"] != ["GRAPHICS_ATTEMPT generation=1 policy=preferred"]
            or fields["GRAPHICS_MEMORY"] != ["GRAPHICS_MEMORY generation=1 hint=MemoryUsage"]
            or fields["GRAPHICS_READY"] != ["GRAPHICS_READY generation=1"] or len(fields["ADAPTER"]) != 1
            or not fields["ADAPTER"][0].startswith("ADAPTER Dx12 ")
            or any(line.startswith(("DISPATCH", "WINDOW_WAKE ", "WINDOW_HIDDEN_PAINT ", "WGPU_ALLOCATOR ",
                                    "GRAPHICS_ERROR ", "GRAPHICS_LOST ", "GRAPHICS_RETRY ")) for line in rows)
            or before_quit and any(line.startswith("WINDOW_RELEASED ") for line in rows)):
        raise ValueError("The retained GUI must use exactly its first ordinary DX12 device")
    if subject == ARM64_PROFILE:
        arm64_presentation(fields, rows, before_quit)
    if not before_quit:
        releases = [line for line in rows if line.startswith("WINDOW_RELEASED ")]
        drained = [line for line in rows if line.startswith("DRAINED ")]
        if (len(releases) != 1 or not re.fullmatch(r"WINDOW_RELEASED passes=[1-9]\d*", releases[0])
                or drained != [releases[0].replace("WINDOW_RELEASED ", "DRAINED ", 1)]):
            raise ValueError("The single retained renderer must complete real UI passes and drain during quit")
        if "reopened" in record:
            # The observer can see a shown HWND while ShowWindow is still returning.
            # Use the complete primary log for the path that actually finished the reopen.
            lifetime = rows[:rows.index(releases[0])]
            if lifetime.count("WINDOW_HIDDEN") != 1:
                raise ValueError("Expected a single observed close before the retained root reopened")
            hidden = record["hidden"]
            reopened = record["reopened"]
            close = lifetime.index("WINDOW_HIDDEN")
            before = [line for line in lifetime[:close] if line.startswith("RETAINED_VISIBILITY ")]
            after = [line for line in lifetime[close + 1:] if line.startswith("RETAINED_VISIBILITY ")]
            hide = f"RETAINED_VISIBILITY first=hide hwnd={hidden['hwnd']}"
            show = f"RETAINED_VISIBILITY first=show hwnd={reopened['hwnd']}"
            if (hidden["hwnd"] != reopened["hwnd"] or before != ([hide] if hidden["winitVisibilityShortcut"] else [])
                    or after and (after != [show] or not before)):
                raise ValueError("The retained visibility markers do not match the observed close and reopen")
            reopened["winitVisibilityShortcut"] = bool(after)


class RetainedWindow:
    """Watch this primary before releasing its barrier and until the ordinary quit request."""

    def __init__(self, desk, windows, title, desktop_name, record, private=None, *, subject="retained"):
        self.desk, self.windows, self.title, self.name = desk, windows, title, desktop_name
        self.record, self.private, self.subject = record, private, subject
        self.lifetime = WindowLifetime(windows.pid)
        self.hwnd = None
        self.start = 0

    def close(self):
        self.lifetime.close()

    def events(self, start=0):
        return [e for e in self.windows.events[start:] if e["hwnd"] == self.hwnd]

    def surface(self, row, phase):
        options = {"private": self.private, "membership_stage": "retained." + phase + ".surface"} if self.private else {}
        visible_surface(self.desk, self.name, self.windows.pid, self.hwnd, row, "surface", **options)

    def identity(self, phase, visible=None):
        owner = w.DWORD()
        caption = c.create_unicode_buffer(256)
        hwnd = self.hwnd
        tid = self.windows.owner(hwnd, c.byref(owner))
        if self.private is not None:
            self.private.verify(hwnd, "retained." + phase, visible=visible, tid=tid)
        if (not tid or owner.value != self.windows.pid
                or (self.private is None and self.desk.name(self.desk.thread_desktop(tid)) != self.name)
                or self.windows.ancestor(hwnd, 2) != hwnd
                or not self.windows.caption(hwnd, caption, len(caption)) or caption.value != self.title):
            raise ValueError("The retained root lost its native title, owner or desktop")
        lifetime = [list(row) for row in self.lifetime.events if row[0] == hwnd]
        self.record["lifetimeBeforeQuit"] = lifetime
        if [row[1] for row in lifetime] != ["create"]:
            raise ValueError("The retained root was created again or destroyed during its observed lifetime")
        return dict(hwnd=hwnd, pid=owner.value, tid=tid, title=caption.value, desktop=self.name)

    def first(self, hwnd, log, wait):
        self.hwnd = hwnd
        wait(lambda: self.events() and any(r[0] == hwnd for r in self.lifetime.events),
             "No native show and creation events for the first retained GUI window")
        if [e["event"] for e in self.events()] != ["show"] or self.windows.visible() != hwnd:
            raise ValueError("The first retained HWND did not have one visible startup")
        self.record["first"] = self.identity("first", True)
        self.record["first"]["showEvent"] = self.events()[0]
        self.surface(self.record["first"], "first")
        text = log()
        if "WINDOW_HIDDEN" in text.splitlines():
            raise ValueError("The retained GUI had already been closed before its first visible observation")
        graphics(text, self.record["first"], subject=self.subject)

    def close_window(self):
        self.windows.pump()
        self.start = len(self.windows.events)
        self.windows.close_window(self.hwnd)

    def hidden(self, log):
        if self.windows.visible() is not None or not self.events(self.start) or "WINDOW_HIDDEN" not in log.splitlines():
            return False
        if (self.windows.is_visible(self.hwnd) or [e["event"] for e in self.events(self.start)] != ["hide"]
                or log.splitlines().count("WINDOW_HIDDEN") != 1):
            raise ValueError("The retained HWND did not remain hidden after its genuine close")
        row = self.record["hidden"] = self.identity("hidden", False)
        row["hideEvent"] = self.events(self.start)[0]
        # An ordinary HWND can legitimately use winit's original path. Attribute the
        # shortcut only when the compiled library identifies this same externally observed HWND.
        markers = [line for line in log.splitlines() if line.startswith("RETAINED_VISIBILITY ")]
        row["winitVisibilityShortcut"] = markers == [f"RETAINED_VISIBILITY first=hide hwnd={self.hwnd}"]
        if markers and not row["winitVisibilityShortcut"]:
            raise ValueError("The retained visibility marker does not identify this single observed root")
        graphics(log, row, subject=self.subject)
        return True

    def opened(self, hwnd, log, wait):
        if hwnd != self.hwnd:
            raise ValueError("Opening the retained GUI replaced its HWND")
        wait(lambda: any(e["event"] == "show" for e in self.events(self.start)),
             "No native show of the retained HWND after activation")
        self.check_visible(log, "reopened")

    def check_visible(self, log, phase):
        if self.windows.visible() != self.hwnd:
            raise ValueError("The observed retained GUI is no longer visible")
        events = self.events(self.start)
        expected = ["hide", "show"] if "hidden" in self.record else ["show"]
        if [e["event"] for e in events] != expected:
            raise ValueError("Unexpected native visibility events for the retained root")
        row = self.record[phase] = {**self.identity(phase, True), "events": events}
        self.surface(row, phase)
        text = log()
        if text.splitlines().count("WINDOW_HIDDEN") != int("hidden" in self.record):
            raise ValueError("The retained GUI reported another close during activation")
        graphics(text, row, subject=self.subject)

    def sample_after_trigger(self, field, trigger, clock):
        """Query the owned GUI state only after its exact launcher or Shell Open was acknowledged."""
        row = self.record["afterTrigger"] = dict(field=field, trigger=trigger, pid=self.windows.pid, state="unconfirmed")
        if self.windows.visible() is not None:
            row["state"] = "visible"
            return
        if self.hwnd is not None:
            row["root"] = self.identity("afterTrigger")
            row["queryBeganMs"] = clock()
            if self.windows.is_visible(self.hwnd):
                row["state"] = "visible"
                return
            row["state"] = "retainedRootHidden"
        else:
            # Background startup has no known root yet. Verify the complete set of owned top-level windows.
            try:
                row["queryBeganMs"] = clock()
                scan = desktop_windows(self.desk, self.windows, self.windows.desktop, None)
            except OSError as exc:
                row["readError"] = str(exc)
                return
            row["desktopWindows"] = scan
            if (scan["desktop"] != self.name or len(scan["windows"]) != scan["ownedCount"]
                    or any(w["pid"] != self.windows.pid or w["desktop"] != self.name or w["titleAtLimit"]
                           or w["titleError"] or w["title"] == self.title for w in scan["windows"])):
                return
            row["state"] = "noGuiRoot"
            row["lifetimeCursor"] = len(self.lifetime.events)
        row["eventCursor"] = len(self.windows.events)

    def sample_keyboard_resume(self, api, primary, secondary, clock):
        # Read WS_VISIBLE before a message pump, desktop enumeration or log read can delay the sample.
        resumed = clock()
        cursor = len(self.windows.events)
        tick = clock()
        begin = api.clock()
        visible = self.windows.is_visible(self.hwnd)
        end = api.clock()
        after = len(self.windows.events)
        owner = w.DWORD()
        tid = self.windows.owner(self.hwnd, c.byref(owner))
        if not tid or owner.value != primary.pid or self.windows.ancestor(self.hwnd, 2) != self.hwnd:
            raise ValueError("The sampled keyboard-launch window lost its primary owner or root")
        self.record["afterKeyboardResume"] = dict(
            state="visible" if visible else "retainedRootHidden", resumeReturnedMs=resumed, queryBeganMs=tick, queryBeganQpc=begin,
            queryEndedQpc=end, qpcFrequency=api.frequency, cursorBeforeQuery=cursor, eventCursor=after,
            root=dict(hwnd=self.hwnd, pid=owner.value, tid=tid), primaryCreation100ns=api.process_identity(int(primary._handle)),
            secondaryPid=secondary.pid, secondaryCreation100ns=api.process_identity(int(secondary._handle)))

    def confirm_probe(self, probe, row, start):
        """An out-of-context hook may deliver an old event after a newer native window query."""
        trigger_observed = (probe["trigger"].get("observedMs") if probe.get("field") == "callbackShow"
                            else row["releasedByMs"])
        query = probe.get("queryBeganMs")
        cursor = probe["eventCursor"]
        if (not isinstance(query, int) or not isinstance(trigger_observed, int)
                or not row["releasedByMs"] <= trigger_observed <= query <= row["observedMs"]):
            return "The native window query was outside the confirmed trigger interval"
        if row["showMs"] < query:
            return "The native SHOW was generated before the post-trigger window query"
        if cursor < start or [e for e in self.events(cursor) if e["event"] == "show"] != [row["showEvent"]]:
            return "The expected native SHOW was not delivered after the post-trigger window query"
        if probe["state"] == "noGuiRoot":
            life = [(kind, tick) for hwnd, kind, tick in self.lifetime.events[probe["lifetimeCursor"]:] if hwnd == self.hwnd]
            row["lifetimeAfterQuery"] = life
            if len(life) != 1 or life[0][0] != "create":
                return "The expected native CREATE was not delivered after the root-free window query"
            created = row["createMs"] = event_uptime(life[0][1], query)
            if created is None or not query <= created <= row["showMs"]:
                return "The native CREATE was not generated between the root-free query and SHOW"
        return None

    def activated_show(self, start, earliest, observed, field, *, released_by=None):
        """Return False when the native observations cannot establish strict causal order."""
        shows = [e for e in self.events(start) if e["event"] == "show"]
        if len(shows) != 1:
            raise ValueError("Expected exactly one native show of the original GUI after activation")
        latest = earliest if released_by is None else released_by
        event = shows[0]
        tick = event["winEventTimeMs"]
        row = self.record[field] = dict(earliestMs=earliest, releasedByMs=latest, observedMs=observed,
                                        showEvent=event, status="outsideInterval")
        # The event was already received when the observer sampled the upper endpoint.
        # A 32-bit event tick equal to a GetTickCount64 lower endpoint cannot establish which came first.
        show = row["showMs"] = event_uptime(tick, earliest)
        if (show is None or show > observed or not 0 <= earliest <= latest <= observed
                or observed - earliest > 35_000):
            raise ValueError("The retained window show was outside its native activation interval")
        row["distinctTicks"] = show > latest
        probe = self.record.get("afterTrigger", {})
        own_root = probe.get("state") == "retainedRootHidden" and probe["root"]["hwnd"] == self.hwnd
        if probe.get("state") == "noGuiRoot":
            own_root = all(w["hwnd"] != self.hwnd for w in probe["desktopWindows"]["windows"])
        acknowledged = own_root and probe["field"] == field and probe["pid"] == self.windows.pid
        if acknowledged:
            contradiction = self.confirm_probe(probe, row, start)
            if contradiction is not None:
                row.update(status="inconclusive", reason=contradiction)
                return False
        if show < earliest:
            raise ValueError("The retained window show was outside its native activation interval")
        root = self.record.get("rootAtTrayOpen") if field == "callbackShow" else None
        if root and (root["visible"] or root["tick"] > show):
            row.update(status="inconclusive", reason="The original root was not observed hidden before its native SHOW")
            return False
        resume = self.record.get("afterKeyboardResume") if field == "secondaryShow" else None
        if resume:
            self.record["keyboardHook"] = dict(count=len(self.windows.events), rootEvents=[
                {"index": i, "event": e} for i, e in enumerate(self.windows.events) if e["hwnd"] == self.hwnd])
        if resume and resume["state"] == "retainedRootHidden":
            contradiction = self.confirm_probe(resume, {**row, "releasedByMs": resume["resumeReturnedMs"]}, start)
            if contradiction:
                row.update(status="inconclusive", reason=contradiction)
                return False
            subsequent = self.events(resume["eventCursor"])
            if (not acknowledged and show == latest and resume["cursorBeforeQuery"] == resume["eventCursor"]
                    and subsequent == [event] and event["root"]):
                row["rootEventsAfterResumeQuery"] = subsequent
                row.update(status="ordered", basis="hiddenAfterSecondaryResume")
                return True
        if acknowledged:
            row.update(status="ordered", basis="observedHiddenAfterTrigger")
            return True
        if row["distinctTicks"]:
            row.update(status="ordered", basis="distinctTicks")
            return True
        # The GUI consumed this exact Shell Open on the root's own thread while it was still hidden.
        # The independent hook must show its original hide and a single subsequent root SHOW.
        if root and root["tick"] == show == latest:
            hidden = self.record["hidden"]
            if (event["root"] and self.events(start) == [event]
                    and self.events(self.start) == [hidden["hideEvent"], event]
                    and self.record["reopened"]["events"] == [hidden["hideEvent"], event]):
                row.update(status="ordered", basis="hiddenOnGuiThreadBeforeTrayOpen")
                return True
        row.update(status="inconclusive", reason="The SHOW and activation could not be ordered within the Windows timer tick")
        return False

    def focus(self, record, *, named_input=False, required=True):
        if self.name != "Default" and not named_input:
            record.update(applicable=False, reason="Private non-input desktop")
            return
        observe_focus(self.desk, self.windows, self.hwnd, record, required=required)

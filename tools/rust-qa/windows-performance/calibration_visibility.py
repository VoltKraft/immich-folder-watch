"""Sample the retained HWND directly during the two deliberate x64 reopen controls."""
from contextlib import contextmanager
import ctypes as c
from ctypes import wintypes as w
import os
from threading import Event, Thread, get_native_id
from time import monotonic


def owner(windows, hwnd):
    pid = w.DWORD()
    tid = windows.owner(hwnd, c.byref(pid))
    return dict(hwnd=int(hwnd), pid=pid.value, tid=int(tid), root=windows.ancestor(hwnd, 2) == hwnd)


@contextmanager
def observe(api, windows, root):
    """Arm on a confirmed hidden root, then timestamp the return from its first positive read."""
    hwnd = root["hwnd"]
    record = dict(method="IsWindowVisible", observerPid=os.getpid(), callerTid=get_native_id())
    armed, stop = Event(), Event()

    def watch():
        try:
            record["observerTid"] = get_native_id()
            record["ownerBefore"] = owner(windows, hwnd)
            if record["ownerBefore"] != dict(hwnd=hwnd, pid=root["pid"], tid=root["tid"], root=True):
                raise ValueError("The reopen control started on a different native root")
            low = api.clock()
            visible = bool(windows.is_visible(hwnd))
            record["hiddenRead"] = dict(qpc=[low, api.clock()], visible=visible)
            if visible:
                raise ValueError("The original HWND was already visible before the reopen request")
            armed.set()
            end = monotonic() + 5
            while not stop.is_set() and monotonic() < end:
                low = api.clock()
                if windows.is_visible(hwnd):
                    record["shownRead"] = dict(qpc=[low, api.clock()], visible=True)
                    record["ownerAfter"] = owner(windows, hwnd)
                    return
            raise TimeoutError("No positive IsWindowVisible sample during the reopen control")
        except Exception as exc:
            record["error"] = f"{type(exc).__name__}: {exc}"
        finally:
            armed.set()

    thread = Thread(target=watch, name="retained HWND visibility")
    thread.start()
    try:
        if not armed.wait(5):
            raise TimeoutError("The retained HWND observer did not arm")
        yield record
        thread.join(5)
    finally:
        stop.set()
        thread.join(2)
        if thread.is_alive():
            raise RuntimeError("The retained HWND observer did not stop")


def confirmed_tick(sample, root, closed, issued, end):
    expected = {k: root[k] for k in ("pid", "tid", "hwnd")}
    expected["root"] = True
    if ("error" in sample or sample.get("method") != "IsWindowVisible"
            or sample.get("ownerBefore") != expected or sample.get("ownerAfter") != expected
            or any(type(sample.get(k)) is not int or sample[k] <= 0 for k in ("observerPid", "observerTid", "callerTid"))
            or sample["observerPid"] == root["pid"] or len({sample["observerTid"], sample["callerTid"], root["tid"]}) != 3):
        raise ValueError("Invalid independent HWND visibility observer or owner")
    intervals = []
    for name, expected_visibility in (("hiddenRead", False), ("shownRead", True)):
        read = sample.get(name)
        if not isinstance(read, dict) or read.get("visible") is not expected_visibility:
            raise ValueError("Missing independent HWND visibility read")
        stamps = read.get("qpc")
        if (not isinstance(stamps, list) or len(stamps) != 2
                or any(type(q) is not int or q <= 0 for q in stamps)):
            raise ValueError("Invalid independent HWND visibility QPC sample")
        intervals.append(stamps)
    (a, b), (c, d) = intervals
    if not closed <= a <= b <= issued <= d < end or not b <= c <= d:
        raise ValueError("Invalid independent HWND visibility read or QPC interval")
    return d

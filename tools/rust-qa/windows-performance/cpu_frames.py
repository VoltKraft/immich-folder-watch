"""Read CPU/GDI presentation on the ordinary editor's successive native Windows roots."""
from functools import cache
import importlib.util
from pathlib import Path
import re
import sys

from metrics import IDLE_SECONDS, SWITCHES
import calibration_visibility

MODE = "CPU_PAINT_MODE backend=Dx12 device=Cpu selection=adapter"
ADAPTER = "ADAPTER Dx12 Cpu Microsoft Basic Render Driver"


@cache
def measured_reader():
    # Reuse the measured presenter's wire formats and native HWND observer. The retained
    # trial's single-window lifetime checks do not apply to this ordinary editor.
    directory = Path(__file__).resolve().parents[1] / "windows-cpu-paint"
    spec = importlib.util.spec_from_file_location("ifw_measured_cpu_frames", directory / "measure.py")
    module = importlib.util.module_from_spec(spec)
    earlier = sys.path.copy()
    try:
        # The local guest launcher also has a standalone storage.py. The original
        # observation helpers import the QA storage package.
        sys.path[:] = [entry for entry in earlier if Path(entry).resolve() != directory.parent / "windows-local"]
        sys.path.insert(0, str(directory))
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = earlier
    return module


@cache
def _root_observer():
    return measured_reader().gdi.native_root()


def root_snapshot(hwnd, pid):
    return _root_observer()(hwnd, pid)


def interval(pair):
    if (not isinstance(pair, (list, tuple)) or len(pair) != 2
            or any(type(tick) is not int or tick <= 0 for tick in pair) or pair[0] > pair[1]):
        raise ValueError("Invalid native clock interval")
    return pair


def roots(witness):
    """Match every independent reopen and close snapshot, even if Windows recycles a numeric HWND."""
    pid, hz = witness["pid"], witness["frequency"]
    opened = witness["initial"]
    start, visible = interval(witness["startupQpc"])
    if type(pid) != int or pid <= 0 or type(hz) != int or hz <= 0:
        raise ValueError("Missing the native process or startup clock")
    requests = witness["requests"]
    if len(requests) != 4 + 2 * SWITCHES:
        raise ValueError("Missing ordinary idle visibility transitions")
    result = []
    issued, previous = start, visible
    for i, request in enumerate(requests):
        window = request["root"]
        if (window["pid"] != pid or window["tid"] != opened["tid"]
                or any(type(window[k]) != int or window[k] <= 0 for k in ("pid", "hwnd", "tid", "width", "height"))):
            raise ValueError("Different native process, UI thread or client geometry")
        lo, hi = interval((request["issuedQpc"], request["responseQpc"]))
        if previous >= lo or request["action"] != ("close", "reopen")[i % 2]:
            raise ValueError("Invalid independently observed ordinary visibility requests")
        if i % 2 == 0:
            if opened != window:
                raise ValueError("The observed closing root differs from the visible one")
            result.append((opened, issued, visible, lo, hi))
        else:
            opened, issued, visible = window, lo, hi
        previous = hi
    result.append((opened, issued, visible, None, None))
    return result


def segments(text):
    """Split the process log only where the ordinary supervisor acquired and released a device."""
    result, current, drained = [], None, False
    tags = ("GRAPHICS_", "GDI_", "CPU_", "ADAPTER ", "STAGING_", "DEFERRED_FRAME", "FRAME_READY_")
    for line in text.splitlines():
        if line.startswith("GRAPHICS_ATTEMPT"):
            if current is not None or drained or line != f"GRAPHICS_ATTEMPT generation={len(result)+1} policy=preferred":
                raise ValueError("Unexpected graphics generation or recovery during the idle measurement")
            current = []
        elif line.startswith("WINDOW_RELEASED"):
            if current is None or not re.fullmatch(r"WINDOW_RELEASED passes=\d+", line):
                raise ValueError("Unmatched native window release")
            result.append(current)
            current = None
        elif line.startswith("DRAINED"):
            if current is not None or drained or not re.fullmatch(r"DRAINED passes=\d+", line):
                raise ValueError("Unexpected ordinary process drain")
            drained = True
        elif line.startswith(tags):
            if current is None:
                raise ValueError("Renderer record outside its native device lifetime")
            current.append(line)
    if not drained or not result:
        raise ValueError("The ordinary CPU painter did not release its generations and drain")
    return result


def transfers(lines, gen, root):
    reader = measured_reader()
    markers = [s for s in lines if not s.startswith(("GDI_", "CPU_FRAME "))]
    if markers != [MODE, f"GRAPHICS_READY generation={gen}", ADAPTER]:
        raise ValueError("Missing the ordinary WARP root or unexpected graphics fallback")
    if not re.fullmatch(r"GDI_PRESENT_END frames=\d+ partial=\d+", lines[-1]):
        raise ValueError("Missing the CPU presenter's final transfer counts")
    # In particular, the native root is not reusable until its predecessor was released.
    if lines[:3] != markers:
        raise ValueError("Transfer before ordinary graphics initialization")
    pairs = lines[3:-1]
    if len(pairs) % 2:
        raise ValueError("A CPU paint or GDI return has no matching record")
    frames, full, partial, previous = [], 0, 0, 0
    for i in range(0, len(pairs), 2):
        gdi, cpu = reader.gdi.FRAME.fullmatch(pairs[i]), reader.CPU.fullmatch(pairs[i+1])
        if not gdi or not cpu:
            raise ValueError("Missing an original GDI transfer or flushed CPU frame")
        full_frame = gdi[1] == "PRESENT"
        n, hwnd, tid, start, end, width, height, count = map(int, gdi.groups()[1:])
        seq, pid, cpu_hwnd, cpu_tid, begin, raster, blit, flushed, w, h, meshes, vertices, indices, _, _, rows = map(int, cpu.groups())
        if (n != (full if full_frame else partial) + 1 or seq != len(frames) + 1
                or (pid, hwnd, tid, width, height) != tuple(root[k] for k in ("pid", "hwnd", "tid", "width", "height"))
                or (hwnd, tid, start, end, width, height, count) != (cpu_hwnd, cpu_tid, blit, flushed, w, h, rows)
                or not 0 < begin <= raster <= start <= end or begin < previous or count > height
                or (full_frame and count != height) or (not meshes and (vertices or indices)) or indices % 3
                or (indices and vertices < 3)):
            raise ValueError("Mismatched HWND, CPU mesh, client extent, transfer count or native clock")
        frames.append((start, end, full_frame and bool(meshes and indices), count))
        full += int(full_frame)
        partial += int(not full_frame)
        previous = end
    if lines[-1] != f"GDI_PRESENT_END frames={full} partial={partial}":
        raise ValueError("The ordinary presenter's final GDI counts differ")
    return frames


def idle_intervals(frame_windows):
    hz = frame_windows["frequency"]
    controls = [interval(pair) for pair in frame_windows["controls"]]
    spans = {name: interval(pair) for name, pair in frame_windows["spans"].items()}
    requests = frame_windows["requests"]
    if (len(controls) != 2 or set(spans) != {"visible", "hidden"}
            or any(end - start < IDLE_SECONDS * hz for start, end in spans.values())
            or any(lo != requests[i]["issuedQpc"] or not requests[i]["responseQpc"] < hi
                   for (lo, hi), i in zip(controls, (1, 3), strict=True))
            or not (controls[0][1] <= spans["visible"][0] < spans["visible"][1] <= requests[2]["issuedQpc"]
                    <= requests[2]["responseQpc"] <= spans["hidden"][0] < spans["hidden"][1]
                    <= controls[1][0] < controls[1][1] <= requests[4]["issuedQpc"])):
        raise ValueError("Missing the original idle intervals or two deliberate reopen controls")
    return controls, spans


def retained_frames(text, lifetimes, groups, frame_windows, controls, spans):
    root = lifetimes[0][0]
    if len(groups) != 1 or any(window != root for window, *_ in lifetimes):
        raise ValueError("Retained ordinary editor replaced its original HWND or graphics generation")
    lines = groups[0]
    raw = text.splitlines()
    reader = measured_reader()
    reader.check_device_lifetime(raw)
    if (lines.count(MODE) != 1 or lines.count(ADAPTER) != 1
            or not lines[-1].startswith("GDI_PRESENT_END ")
            or any(line.startswith(("STAGING_", "FRAME_READY_", "DEFERRED_FRAME", "GRAPHICS_RENDER_INTERRUPTED"))
                   for line in lines)):
        raise ValueError("Incomplete or unexpected retained ordinary renderer and visibility records")
    first_blit = next((i for i, s in enumerate(lines) if s.startswith(("GDI_PRESENT ", "GDI_PARTIAL "))), -1)
    if not lines.index(MODE) < lines.index("GRAPHICS_READY generation=1") < lines.index(ADAPTER) < first_blit:
        raise ValueError("Retained transfers require a ready WARP device and its original adapter")
    hidden_at = [i for i, line in enumerate(raw) if line == "WINDOW_HIDDEN"]
    if (len(hidden_at) != len(lifetimes) - 1
            or not raw.index(ADAPTER) < hidden_at[0] <= hidden_at[-1] < raw.index(lines[-1])):
        raise ValueError("Incomplete retained root hide records inside the device lifetime")
    hz = frame_windows["frequency"]
    series, costs = reader.frames(text, root, hz)
    attempts = series.attempts
    requests = [{**row, "hwnd": row["root"]["hwnd"]} for row in frame_windows["requests"]]
    hidden = reader.gdi.check_requests(requests, root, attempts)
    if attempts[0][0] < lifetimes[0][1]:
        raise ValueError("CPU transfer before the independently observed process startup")
    openings, positives = [], []
    samples = frame_windows.get("visibilityControls")
    if "visibilityControls" in frame_windows and (not isinstance(samples, list) or len(samples) != 2):
        raise ValueError("Missing one of the two retained HWND visibility controls")
    for index, (_, issued, visible, close, _) in enumerate(lifetimes):
        full = [(lo, hi) for lo, hi in series.complete if issued <= lo and (close is None or hi < close)]
        if index == 0 and not full:
            raise ValueError("No complete mesh-bearing frame on initial display")
        if index in (1, 2):
            end = controls[index-1][1]
            confirmed = visible
            if samples is not None:
                tick = calibration_visibility.confirmed_tick(samples[index-1], root, lifetimes[index-1][4], issued, end)
                confirmed = min(visible, tick)
            count = reader.gdi.inside(full, [confirmed, end])
            if not count:
                raise ValueError("No full editor frame after the deliberate reopen became visible")
            positives.append(count)
        first = full[0] if full else None
        openings.append(dict(issuedQpc=issued, visibleQpc=visible, nextCloseIssuedQpc=close,
                             firstFullBlitQpc=list(first) if first else None,
                             requestToFirstFullBlitMs=(first[1]-issued)*1000/hz if first else None))
        if samples is not None and index in (1, 2):
            openings[-1]["confirmedVisibleQpc"] = confirmed
    return dict(generations=[dict(generation=1, root=root, transfers=costs["transfers"])],
                visibility=openings, hiddenIntervals=hidden, reopenControls=positives,
                idleGdiCalls={name: sum(lo <= end < hi for _, end in attempts) for name, (lo, hi) in spans.items()},
                idlePositiveTransfers={name: sum(lo <= end < hi for _, end in series.positive)
                                       for name, (lo, hi) in spans.items()})


def teardown_frames(lifetimes, groups, hz, controls, spans):
    if len(groups) != len(lifetimes):
        raise ValueError("Different numbers of observed root windows and WARP devices")
    observed, all_frames, positives = [], [], []
    for gen, (lines, (window, issued, visible, close, hidden)) in enumerate(zip(groups, lifetimes, strict=True), 1):
        frames = transfers(lines, gen, window)
        if any(begin < issued or (hidden is not None and end > hidden) for begin, end, _, _ in frames):
            raise ValueError("CPU transfer outside the independently observed lifetime of its root")
        before_close = [f for f in frames if f[2] and (close is None or f[1] < close)]
        if gen == 1 and not before_close:
            raise ValueError("No complete mesh-bearing frame on initial display")
        if gen in (2, 3):
            count = sum(visible <= start and end < controls[gen-2][1] for start, end, _, _ in before_close)
            if not count:
                raise ValueError("No full editor frame after the deliberate reopen became visible")
            positives.append(count)
        first = before_close[0] if before_close else None
        observed.append(dict(generation=gen, root=window, issuedQpc=issued, visibleQpc=visible,
                             nextCloseIssuedQpc=close, nextHiddenQpc=hidden, transfers=len(frames),
                             fullEditorFrames=len(before_close), firstFullBlitQpc=list(first[:2]) if first else None,
                             requestToFirstFullBlitMs=(first[1]-issued)*1000/hz if first else None))
        all_frames.extend(frames)
    counts = {name: sum(lo <= end < hi for _, end, _, _ in all_frames) for name, (lo, hi) in spans.items()}
    positive = {name: sum(lo <= end < hi and rows > 0 for _, end, _, rows in all_frames)
                for name, (lo, hi) in spans.items()}
    return dict(generations=observed, idleGdiCalls=counts, idlePositiveTransfers=positive, reopenControls=positives)


def idle_counts(text, frame_windows, present_text, *, lifetime="teardown"):
    """Measure only the two present rates for the ordinary executable's verified window policy."""
    lifetimes = roots(frame_windows)
    groups = segments(text)
    controls, spans = idle_intervals(frame_windows)
    hz = frame_windows["frequency"]
    if lifetime == "retained":
        coverage = retained_frames(text, lifetimes, groups, frame_windows, controls, spans)
    elif lifetime == "teardown":
        coverage = teardown_frames(lifetimes, groups, hz, controls, spans)
    else:
        raise ValueError("Unknown ordinary window lifetime")
    etw = present_text.splitlines()
    if etw != ["READY", f"QPC {frame_windows['pid']} {hz}", "COMPLETE"]:
        if etw and etw[-1] == "COMPLETE":
            raise ValueError("A different ETW clock, target process or presentation route was recorded")
        return {}, {**coverage, "etwComplete": False, "reason": "The DXGI/D3D9 observer did not complete"}
    rates = {name + "_present_per_second": coverage["idleGdiCalls"][name]*hz/(hi-lo) for name, (lo, hi) in spans.items()}
    return rates, {**coverage, "etwComplete": True}

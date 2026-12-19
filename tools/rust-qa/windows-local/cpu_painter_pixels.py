"""Capture and replay normal editor pixels and WARP transfers in a separate native observer."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
# The local storage guest and the shared storage evidence package have the same name.
original_path = sys.path.copy()
sys.path[:] = [p for p in sys.path if Path(p).resolve() != HERE]
sys.path.insert(0, str(HERE.parent / "windows-cpu-paint"))
import measure
from frame_latency import visible_fields
from observe import capture_field
sys.path[:] = original_path


WARP = "ADAPTER Dx12 Cpu Microsoft Basic Render Driver"


def capture(folder, program, trial, pid, hwnd):
    import os
    from inputs import recorder

    api = recorder.Win32()
    native_root = measure.gdi.native_root()
    root = native_root(hwnd, pid)
    record = {"root": root, "frequency": api.frequency, "edits": {}}
    for phase in ("before", "after"):
        start = api.clock()
        digest = capture_field(program, trial, os.environ, folder, hwnd, pid, folder / "gui.log", phase)
        record["edits"][phase] = {"interval": [start, api.clock()], "receipt": digest}
        if native_root(hwnd, pid) != root:
            raise ValueError("The original visible editor changed during the native input observation")
    (folder / "edits.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def routes(text, route, root, frequency, spans):
    lines = text.splitlines()
    lifetime = [line for line in lines if line.startswith(("GRAPHICS_ATTEMPT ", "GRAPHICS_READY ", "GRAPHICS_LOST ",
                                                           "GRAPHICS_ERROR ", "GRAPHICS_RETRY ", "GRAPHICS_UNAVAILABLE "))]
    if ([line for line in lines if line.startswith("ADAPTER ")] != [WARP]
            or lifetime != ["GRAPHICS_ATTEMPT generation=1 policy=preferred", "GRAPHICS_READY generation=1"]
            or any(line.startswith(("STAGING_", "GDI_PRESENT_MODE", "GDI_FAILED", "CPU_PAINT_FALLBACK")) for line in lines)):
        raise ValueError("Missing the original WARP device or unexpected graphics route or loss")
    first, second = (spans[k] for k in ("before", "after"))
    if not 0 < first[0] < first[1] <= second[0] < second[1]:
        raise ValueError("Expected two ordered native editor observations")
    if route == "wgpu-control":
        if any(line.startswith(("CPU_", "GDI_")) for line in lines):
            raise ValueError("The wgpu control emitted CPU painter or GDI transfer records")
        return {"adapter": WARP, "renderer": route}
    if route != "ordinary-cpu":
        raise ValueError("Unknown Windows x64 renderer trial")
    series, cost = measure.frames(text, root, frequency)
    counts = {k: measure.gdi.inside(series.complete, span) for k, span in spans.items()}
    if not all(counts.values()):
        raise ValueError("Missing a complete, mesh-bearing GDI transfer during a visible editor input")
    return {"adapter": WARP, "renderer": route, "fullTransfersDuringEdits": counts,
            "fullTransfers": cost["fullTransfers"], "meshBearingTransfers": cost["meshBearingTransfers"],
            "partialTransfers": cost["partialTransfers"]}


def replay(folder, route):
    record = json.loads((folder / "edits.json").read_bytes())
    run = json.loads((folder / "run.json").read_bytes())
    root, edits = record["root"], record["edits"]
    if any(root[key] != run["window"][key] for key in ("hwnd", "pid", "tid")):
        raise ValueError("The independent pixel observer belongs to a different native window")
    images, difference = visible_fields(folder, root["pid"], *((root["hwnd"], edits[k]["receipt"]) for k in ("before", "after")))
    return {"window": root, "images": images, "changedPixels": difference["pixels"],
            **routes((folder / "gui.log").read_text(encoding="utf-8"), route, root, record["frequency"],
                     {k: edits[k]["interval"] for k in ("before", "after")})}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    record = modes.add_parser("capture")
    record.add_argument("folder", type=Path)
    record.add_argument("program")
    record.add_argument("trial", type=Path)
    record.add_argument("pid", type=int)
    record.add_argument("hwnd", type=int)
    check = modes.add_parser("replay")
    check.add_argument("folder", type=Path)
    check.add_argument("route", choices=("ordinary-cpu", "wgpu-control"))
    args = parser.parse_args()
    if args.mode == "capture":
        capture(args.folder, args.program, args.trial, args.pid, args.hwnd)
    else:
        print(json.dumps(replay(args.folder, args.route)))

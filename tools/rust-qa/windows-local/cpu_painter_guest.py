"""Compare the ordinary x64 CPU painter with its same-revision wgpu control on the disposable Windows console."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # Embedded Python on the guest does not add the script directory.
import window_quit_guest as quit_guest
from ordinary_gui_archive import desktop_image
sys.path[:] = [p for p in sys.path if Path(p).resolve() != HERE]
QA, ROOT, TARGET = quit_guest.QA, quit_guest.ROOT, quit_guest.TARGET
sys.path.insert(0, str(QA))

ROUTES = ("wgpu-control", "ordinary-cpu")
PIXELS = HERE / "cpu_painter_pixels.py"
sha = quit_guest.local_tray.file_sha


def observer_sources(head, *, combined=False):
    paths = [Path(__file__), PIXELS, HERE / "ordinary_gui_archive.py", HERE / "window_quit_guest.py", QA / "windows-launcher/window_quit.py",
             QA / "windows-launcher/window-quit.ps1", QA / "windows-launcher/local_tray.py",
             QA / "windows-launcher/observe.py", QA / "windows-desktop/run.py", QA / "windows-desktop/win32.py",
             QA / "windows-warm-window/observe.py",
             QA / "windows-warm-window/frame_latency.py", QA / "windows-cpu-paint/measure.py",
             QA / "windows-gdi-present/gdi_case.py", QA / "observe-windows-input.ps1"]
    if combined:
        paths.extend([HERE / "ordinary_combined_guest.py", QA / "combined-profile/ordinary/windows/source_index.py",
                      QA / "combined-profile/ordinary/windows/cargo_witness.py", QA / "combined-profile/units.py",
                      QA / "windows-imports/formats.py"])
    tracked = {}
    for path in paths:
        name = path.resolve().relative_to(ROOT).as_posix()
        blob = subprocess.check_output(["git", "rev-parse", head + ":" + name], cwd=ROOT).strip()
        actual = subprocess.check_output(["git", "hash-object", "--path=" + name, "--", name], cwd=ROOT).strip()
        if actual != blob:
            raise ValueError("The executing observer differs from its checkout: " + name)
        tracked[name] = blob.decode("ascii")
    return tracked


def stage(args, folder):
    baseline, worker, hashes, tray = quit_guest.canonical_pair(args.tray, args.tray_sha256, args.head, folder)
    ordinary = folder / "ordinary"
    if getattr(args, "combined", False):
        command = [sys.executable, "-IB", HERE / "ordinary_combined_guest.py", "--stage", "--archive", args.desktop,
                   "--archive-sha256", args.desktop_sha256, "--head", args.head, "--output", ordinary]
        inputs = json.loads(subprocess.check_output(command))
        image = ordinary / "bin" / quit_guest.local_tray.GUI
        if sha(image) != inputs["images"]["native-gui-assessment"]["sha256"]:
            raise ValueError("The staged ordinary editor differs from its dual compiler receipt")
        selected = {"ordinaryCombined": inputs}
    else:
        image, build = desktop_image(args.desktop, args.desktop_sha256, args.head, ordinary)
        selected = {"desktopBuild": sha(image.parent / "build.json"), "painter": build["painter"]}
    if hashes["gui"] == sha(image):
        raise ValueError("The ordinary CPU painter and historical wgpu control are the same executable")
    with ZipFile(args.tray) as kit:
        control = json.loads(kit.read("canonical/build.json"))
    if control.get("rendererProfile") != "comparison-wgpu" or "painter" in control:
        raise ValueError("Expected the explicitly marked wgpu comparison compiler product")
    observer_revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    evidence = {"source": args.head, "target": TARGET, "observerRevision": observer_revision,
                "observers": observer_sources(observer_revision, combined="ordinaryCombined" in selected),
                "desktopArchive": args.desktop_sha256,
                "trayArchive": args.tray_sha256, **selected, "controlBuild": tray["files"]["canonical/build.json"],
                "trayCompilerRun": tray["run"], "trayCompilerAttempt": tray["attempt"],
                "images": {"ordinary-cpu": sha(image), "wgpu-control": hashes["gui"], "worker": hashes["worker"]}}
    return {"ordinary-cpu": image, "wgpu-control": baseline}, worker, evidence


def capture(program, trial, env, output, pid, hwnd):
    if (env.get("WGPU_DX12_COMPILER") != "Fxc" or
            any(k != "WGPU_DX12_COMPILER" and k.startswith(("WGPU_", "IFW_QA_GRAPHICS", "IFW_QA_RENDER", "IFW_QA_CPU_PAINT"))
                for k in env)):
        raise ValueError("The ordinary adapter and renderer must be selected without a graphics override")
    command = [sys.executable, "-B", PIXELS, "capture", output, program, trial, str(pid), str(hwnd)]
    with (output / "pixel-observer.log").open("xb") as log:
        subprocess.run(command, env=env, cwd=trial, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                       creationflags=subprocess.CREATE_NO_WINDOW, timeout=195, check=True)


def verify_console(run, session):
    ordinary_console = runpy.run_path(str(QA / "windows-desktop/win32.py"))["ordinary_console"]
    name = session["created"]["actual"]
    cleanup = session["cleanup"]
    contexts = ((session["beforeSwitch"], "Default"), (run["before"], name),
                (run["after"], name), (session["returnedDesktop"], "Default"))
    if (not re.fullmatch(r"IfwQa_[0-9a-f]{32}", name) or run["observerPid"] != session["workerPid"]
            or any(not ordinary_console(context, desktop) or context["session"] != session["beforeSwitch"]["session"]
                   for context, desktop in contexts)
            or cleanup["inputBeforeRestore"] != name or cleanup["inputAfterRestore"] != "Default"
            or not all(cleanup.get(flag) is True for flag in ("switchBack", "namedClosed", "originalHandleClosed"))):
        raise ValueError("The original observer, Windows session and restored console are required")


def replay(folder, route, compiler):
    run = json.loads((folder / "run.json").read_bytes())
    session = json.loads((folder / "session.json").read_bytes())
    if (run["compiler"] != compiler or session["compiler"] != compiler or run["arguments"] != []
            or run["route"] != route or session["route"] != route
            or run["images"] != {"gui": compiler["images"][route], "worker": compiler["images"]["worker"]}
            or run["cleanupConfirmed"] is not True or session["verified"] is not True
            or session["workerExit"] != 0 or session["jobClosed"] is not True):
        raise ValueError("Missing the original inputs, private desktop, cleanup or console restoration")
    verify_console(run, session)
    quit_guest.observer.verify_quit((folder / "gui.log").read_text(encoding="utf-8"), run)
    return json.loads(subprocess.check_output([sys.executable, "-B", PIXELS, "replay", folder, route]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--desktop", required=True, type=Path)
    parser.add_argument("--desktop-sha256", required=True)
    parser.add_argument("--combined", action="store_true", help="select the editor from the ordinary x64 dual-build ZIP")
    parser.add_argument("--tray", required=True, type=Path)
    parser.add_argument("--tray-sha256", required=True)
    parser.add_argument("--head", required=True, help="full compiler revision shared by both original archives")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--worker-desktop", help=argparse.SUPPRESS)
    parser.add_argument("--worker-route", choices=ROUTES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if (not all(re.fullmatch(r"[0-9a-f]{64}", s) for s in (args.desktop_sha256, args.tray_sha256))
            or not re.fullmatch(r"[0-9a-f]{40}", args.head)
            or bool(args.worker_desktop) != bool(args.worker_route)
            or args.worker_desktop and not re.fullmatch(r"IfwQa_[0-9a-f]{32}", args.worker_desktop)):
        parser.error("Use both original Actions digests and their full compiler revision")
    args.desktop, args.tray, args.output = (p.resolve() for p in (args.desktop, args.tray, args.output))
    with tempfile.TemporaryDirectory(prefix="ifw-cpu-pair-") as temp:
        images, worker, compiler = stage(args, Path(temp))
        if args.replay:
            print(json.dumps({route: replay(args.output / route, route, compiler) for route in ROUTES}, indent=2))
            return
        if os.name != "nt" or os.getenv("GITHUB_ACTIONS") or os.getenv("RUNNER_ENVIRONMENT"):
            parser.error("Select the local Windows x64 fixture console")
        import observe as launcher
        native = runpy.run_path(str(QA / "windows-desktop/run.py"))
        desktop = native["Desktop"]()
        host = quit_guest.host_identity(launcher, desktop, args.worker_desktop or "Default")
        if any(native["pe_machine"](p) != 0x8664 for p in (*images.values(), worker)):
            raise ValueError("Both GUI images and the inventory worker must be native x64")
        if args.worker_route:
            route = args.worker_route
            folder = args.output / route
            result = {"compiler": compiler, "host": host, "route": route, "arguments": []}
            try:
                quit_guest.observer.observe_window(args.worker_desktop, desktop, launcher, native, result,
                    gui=images[route], worker=worker, images={"gui": compiler["images"][route], "worker": sha(worker)},
                    output=folder, local_temp=Path(tempfile.gettempdir()), arguments=(), before_quit=capture)
            finally:
                native["write"](folder / "run.json", result)
            return
        args.output.mkdir(parents=True, exist_ok=False)
        for route in ROUTES:
            folder = args.output / route
            folder.mkdir()
            session = {"verified": False, "compiler": compiler, "route": route, "host": host}
            try:
                with native["named_input_desktop"](desktop, session) as name:
                    worker_args = ["--desktop", args.desktop, "--desktop-sha256", args.desktop_sha256, "--tray", args.tray,
                                   "--tray-sha256", args.tray_sha256, "--head", args.head, "--output", args.output,
                                   "--worker-desktop", name, "--worker-route", route]
                    if args.combined:
                        worker_args.append("--combined")
                    native["run_worker"](Path(__file__).resolve(), worker_args, name, ROOT, session, timeout_seconds=340)
                session["returnedDesktop"] = desktop.context()
                session["verified"] = native["ordinary_console"](session["returnedDesktop"], "Default")
            finally:
                native["write"](folder / "session.json", session)
            print(json.dumps(replay(folder, route, compiler)), flush=True)


if __name__ == "__main__":
    main()

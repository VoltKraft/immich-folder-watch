"""Compare the ordinary x64 CPU painter with its same-revision wgpu control on the disposable Windows console."""
import argparse
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # Embedded Python on the guest does not add the script directory.
import window_quit_guest as quit_guest
sys.path[:] = [p for p in sys.path if Path(p).resolve() != HERE]
QA, ROOT, TARGET = quit_guest.QA, quit_guest.ROOT, quit_guest.TARGET
sys.path.insert(0, str(QA))
from gui import source_profile, windows_build

ROUTES = ("wgpu-control", "ordinary-cpu")
PIXELS = HERE / "cpu_painter_pixels.py"
sha = quit_guest.local_tray.file_sha


def observer_sources(head):
    paths = [Path(__file__), PIXELS, HERE / "window_quit_guest.py", QA / "windows-launcher/window_quit.py",
             QA / "windows-launcher/window-quit.ps1", QA / "windows-launcher/local_tray.py",
             QA / "windows-launcher/observe.py", QA / "windows-warm-window/observe.py",
             QA / "windows-warm-window/frame_latency.py", QA / "windows-cpu-paint/measure.py",
             QA / "windows-gdi-present/gdi_case.py", QA / "observe-windows-input.ps1"]
    tracked = {}
    for path in paths:
        name = path.resolve().relative_to(ROOT).as_posix()
        blob = subprocess.check_output(["git", "rev-parse", head + ":" + name], cwd=ROOT).strip()
        actual = subprocess.check_output(["git", "hash-object", "--path=" + name, "--", name], cwd=ROOT).strip()
        if actual != blob:
            raise ValueError("The executing observer differs from its checkout: " + name)
        tracked[name] = blob.decode("ascii")
    return tracked


def desktop_image(archive, expected, head, destination):
    if sha(archive) != expected:
        raise ValueError("The ordinary desktop ZIP differs from its supplied Actions digest")
    destination.mkdir()
    with ZipFile(archive) as kit:
        build = json.loads(kit.read("build.json"))
        if build["source"] != head or build["target"] != TARGET or not build.get("painter"):
            raise ValueError("Expected the ordinary integrated Windows x64 compiler at the selected revision")
        sources = windows_build.release_sources(ROOT)
        names = ["build.json", "graph.json", quit_guest.local_tray.GUI,
                 *windows_build.release_compiler_files(sources, painter=True)]
        if (sorted(kit.namelist()) != sorted(names) or any(Path(n).name != n for n in names)
                or sum(row.file_size for row in kit.infolist()) > 512 * 1024**2):
            raise ValueError("Unexpected members in the ordinary desktop compiler ZIP")
        for name in names:
            with kit.open(name) as src, (destination / name).open("xb") as dst:
                shutil.copyfileobj(src, dst)
    windows_build.verify_release_sources(ROOT, build, destination, TARGET, sources)
    image = destination / quit_guest.local_tray.GUI
    approved = source_profile.profile()
    if (sha(image) != build["binarySha256"] or build["sourceTrees"] != approved["trees"]
            or build["fallbackFonts"] != approved["fonts"] or build["textNotices"] != approved["noticeFiles"]
            or build["sourceProfileSha256"] != sha(source_profile.REVIEW)
            or build["sourceReconstructionSha256"] != sha(Path(source_profile.__file__))):
        raise ValueError("The ordinary GUI image, audited text resources or reconstruction differs")
    return image, build


def stage(args, folder):
    baseline, worker, hashes, tray = quit_guest.canonical_pair(args.tray, args.tray_sha256, args.head, folder)
    image, build = desktop_image(args.desktop, args.desktop_sha256, args.head, folder / "ordinary")
    if hashes["gui"] == build["binarySha256"]:
        raise ValueError("The ordinary CPU painter and historical wgpu control are the same executable")
    with ZipFile(args.tray) as kit:
        control = json.loads(kit.read("canonical/build.json"))
    if control.get("rendererProfile") != "comparison-wgpu" or "painter" in control:
        raise ValueError("Expected the explicitly marked wgpu comparison compiler product")
    evidence = {"source": args.head, "target": TARGET, "observers": observer_sources(args.head),
                "desktopArchive": args.desktop_sha256,
                "trayArchive": args.tray_sha256, "desktopBuild": sha(image.parent / "build.json"),
                "painter": build["painter"], "controlBuild": tray["files"]["canonical/build.json"],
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


def replay(folder, route, compiler):
    run = json.loads((folder / "run.json").read_bytes())
    session = json.loads((folder / "session.json").read_bytes())
    if (run["compiler"] != compiler or session["compiler"] != compiler or run["arguments"] != []
            or run["route"] != route or session["route"] != route
            or run["images"] != {"gui": compiler["images"][route], "worker": compiler["images"]["worker"]}
            or run["cleanupConfirmed"] is not True or session["verified"] is not True
            or session["workerExit"] != 0 or session["jobClosed"] is not True
            or session["returnedDesktop"]["session"] != session["beforeSwitch"]["session"]
            or session["cleanup"]["inputAfterRestore"] != "Default" or session["returnedDesktop"]["inputDesktop"] != "Default"
            or run["before"]["inputDesktop"] != session["created"]["actual"]
            or run["after"]["inputDesktop"] != run["before"]["inputDesktop"]):
        raise ValueError("Missing the original inputs, private desktop, cleanup or console restoration")
    quit_guest.observer.verify_quit((folder / "gui.log").read_text(encoding="utf-8"), run)
    return json.loads(subprocess.check_output([sys.executable, "-B", PIXELS, "replay", folder, route]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--desktop", required=True, type=Path)
    parser.add_argument("--desktop-sha256", required=True)
    parser.add_argument("--tray", required=True, type=Path)
    parser.add_argument("--tray-sha256", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--worker-desktop", help=argparse.SUPPRESS)
    parser.add_argument("--worker-route", choices=ROUTES, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if (not all(re.fullmatch(r"[0-9a-f]{64}", s) for s in (args.desktop_sha256, args.tray_sha256))
            or not re.fullmatch(r"[0-9a-f]{40}", args.head)
            or bool(args.worker_desktop) != bool(args.worker_route)
            or args.worker_desktop and not re.fullmatch(r"IfwQa_[0-9a-f]{32}", args.worker_desktop)
            or args.head != subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()):
        parser.error("Use both original Actions digests and the matching full source revision")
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
                    native["run_worker"](Path(__file__).resolve(), worker_args, name, ROOT, session, timeout_seconds=340)
                session["returnedDesktop"] = desktop.context()
                session["verified"] = native["ordinary_console"](session["returnedDesktop"], "Default")
            finally:
                native["write"](folder / "session.json", session)
            print(json.dumps(replay(folder, route, compiler)), flush=True)


if __name__ == "__main__":
    main()

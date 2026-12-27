"""Observe or replay device recovery of the ordinary retained x64 editor on the local QA console."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
QA = HERE.parents[1]
ROOT = QA.parents[1]
TARGET = "x86_64-pc-windows-msvc"
sys.path.insert(0, str(HERE))
import device_recovery as recovery


def helpers():
    # Load the original WARP and foreground field observer before the launcher adds its
    # own observe.py and the local guest tools add their standalone storage.py.
    driver = runpy.run_path(str(HERE / "run.py"))
    if Path(driver["capture_field"].__code__.co_filename).resolve() != QA / "windows-warm-window/observe.py":
        raise ValueError("Expected the original retained foreground field observer")
    previous = sys.path.copy()
    try:
        sys.path.insert(0, str(QA / "windows-local"))
        import ordinary_gui_archive
        import window_quit_guest
    finally:
        sys.path[:] = previous
    native = runpy.run_path(str(QA / "windows-desktop/win32.py"))
    return driver["observe"], ordinary_gui_archive, window_quit_guest.host_identity, native


def observer_sources(head):
    paths = [HERE / name for name in ("ordinary.py", "run.py", "device_recovery.py")]
    paths += [QA / name for name in (
        "windows-local/ordinary_gui_archive.py", "windows-local/window_quit_guest.py",
        "windows-services/service_sources.py", "gui/windows_build.py", "gui/windows_painter.py",
        "gui/windows_painter_audit.py", "windows-launcher/local_tray.py", "windows-launcher/observe.py",
        "windows-desktop/win32.py", "windows-warm-window/window_lifetime.py", "windows-warm-window/inputs.py",
        "windows-warm-window/observe.py", "windows-warm-window/frame_latency.py", "windows-cpu-paint/measure.py",
        "windows-gdi-present/gdi_case.py", "windows-performance/run.py", "windows-performance/native.py",
        "windows-inventory/scan.py", "windows_observer.py", "observe-windows-gui.py", "observe-windows-input.ps1",
        "graphics/close_trace.py",
        "windows-reader/Keyboard.cs", "windows-reader/clipboard.ps1")]
    verify = runpy.run_path(str(QA / "windows-services/service_sources.py"))["verify_checkout"]
    return verify(ROOT, paths, head)


def compiler_inputs(args, archives, work):
    gui, worker, images, compiler = archives.select_pair(
        args.tray, args.tray_sha256, args.head, work, args.desktop, args.desktop_sha256, archived_scan_observer=True)
    if (compiler.get("windowLifetime") != "retained" or compiler["desktopArchiveSha256"] != args.desktop_sha256
            or compiler["trayArchiveSha256"] != args.tray_sha256
            or any(recovery.recorder.pe_machine(image) != 0x8664 for image in (gui, worker))):
        raise ValueError("Device recovery requires the ordinary retained x64 painter and its matching native worker")
    return gui, worker, dict(compiler=compiler, compilerRevision=args.head, images=[images["gui"], images["worker"]])


def observations(out, record, inputs, revision, sources, console, gui_name):
    if (record["target"] != TARGET or record["observerRevision"] != revision
            or record.get("lossVisibility", "visible") != inputs.get("lossVisibility", "visible")
            or record["sources"] != sources or any(record[k] != v for k, v in inputs.items())
            or record["host"]["user"].casefold() != r"ifw-qa25\ifw-test" or record["host"]["vm"] is not True
            or not all(console(record[key], "Default") for key in ("originalConsole", "returnedConsole"))
            or record["originalConsole"]["session"] != record["returnedConsole"]["session"]):
        raise ValueError("Incomplete recovery provenance, native host or return to the original QA console")
    return recovery.check(out, record, gui_name)


def main(args):
    drive, archives, host_identity, native = helpers()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    sources = observer_sources(revision)
    out = args.output.resolve()
    if not args.replay:
        if os.name != "nt":
            raise ValueError("Use the dedicated local Windows console to run the ordinary recovery observation")
        desk = native["Desktop"]()
        launcher = SimpleNamespace(recorder=recovery.recorder, ordinary_console=native["ordinary_console"])
        host = host_identity(launcher, desk, "Default")
        original = desk.context()
        if not native["ordinary_console"](original, "Default"):
            raise ValueError("The initial recovery desktop is no longer the unlocked Default console")
    with tempfile.TemporaryDirectory() as work:
        gui, worker, inputs = compiler_inputs(args, archives, Path(work))
        if args.hidden_loss:
            inputs["lossVisibility"] = "hidden"
        elif args.close_loss:
            inputs["lossVisibility"] = "closing"
        if args.replay:
            record = recovery.read(out / "result.json")
            if record["status"] != "passed":
                raise ValueError(f"Ordinary device recovery {record['status']}: {record.get('error')}")
            result = observations(out, record, inputs, revision, sources, native["ordinary_console"], gui.name)
            if result != record["verified"]:
                raise ValueError("Detached ordinary device recovery differs from the recorded observations")
        else:
            out.mkdir(parents=True, exist_ok=False)
            record = dict(**inputs, target=TARGET, observerRevision=revision, sources=sources, host=host,
                          originalConsole=original, status="running")
            try:
                drive(gui, worker, recovery.recorder.Win32(), out, record,
                      local_temp=Path(tempfile.gettempdir()).resolve(strict=True))
                record["returnedConsole"] = desk.context()
                result = observations(out, record, inputs, revision, sources, native["ordinary_console"], gui.name)
                record["verified"] = result
                record["status"] = "passed"
            except Exception as exc:
                record.update(status="incomplete", error=f"{type(exc).__name__}: {exc}")
                if (out / "subject.log").is_file():
                    record["subjectLog"] = recovery.sha(out / "subject.log")
                record["returnedConsole"] = desk.context()
                raise
            finally:
                recovery.recorder.write(out / "result.json", record)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("desktop", "tray", "output"):
        parser.add_argument("--" + key, required=True, type=Path)
    for key in ("desktop-sha256", "tray-sha256", "head"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--replay", action="store_true")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--hidden-loss", action="store_true",
                       help="Close the original editor before device loss and observe it until an explicit Open")
    modes.add_argument("--close-loss", action="store_true",
                       help="Destroy the original WARP device during delivery of its visible root's WM_CLOSE")
    main(parser.parse_args())

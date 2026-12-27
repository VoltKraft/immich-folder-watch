"""Run the ordinary retained launcher, foreground key and Explorer observers in the local x64 guest."""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
QA, ROOT = HERE.parent, HERE.parents[2]
sys.path.insert(0, str(HERE))
from ordinary_gui_archive import local_tray, select_pair
from window_quit_guest import host_identity
sys.path[:] = [path for path in sys.path if Path(path).resolve() != HERE]
import observe
import input_launch
import native_tray

CASES = ("ordinary", "keyboard", "shell-reopen", "shell-start")
SCRIPT = Path(__file__).resolve()


def read(path):
    return json.loads(path.read_bytes())


def source_blobs(revision):
    paths = [SCRIPT, HERE / "ordinary_gui_archive.py", HERE / "window_quit_guest.py"]
    paths += [QA / name for name in (
        "windows-launcher/observe.py", "windows-launcher/input_launch.py", "windows-launcher/input_gesture.py",
        "windows-launcher/native_tray.py", "windows-launcher/local_tray.py", "windows-launcher/named_process.py",
        "windows-launcher/retained_window.py", "windows-launcher/window_readback.py", "windows-launcher/tray_retry.py",
        "windows-launcher/tray_provider.ps1", "windows-launcher/tray_msaa.cs", "windows-services/tray-overflow.ps1",
        "windows-services/service_sources.py", "windows-desktop/job.py", "windows-desktop/win32.py",
        "windows-desktop/run.py", "windows-warm-window/window_lifetime.py", "windows-performance/native.py",
        "windows-performance/run.py", "windows-inventory/scan.py", "windows-inventory/subject.py",
        "gui/windows_build.py", "gui/windows_painter.py", "gui/windows_painter_audit.py", "windows_observer.py",
        "observe-windows-gui.py")]
    verify = runpy.run_path(str(QA / "windows-services/service_sources.py"))["verify_checkout"]
    verified = verify(ROOT, paths, revision)
    rows = subprocess.check_output(["git", "ls-tree", "-r", revision, "--", *sorted(verified)], cwd=ROOT)
    return {name: mode.split()[-1] for mode, name in (row.split("\t") for row in rows.decode().splitlines())}


def check_environment(env):
    choices = [key for key in env if key.upper().startswith(("WGPU_", "IFW_QA_GRAPHICS", "IFW_QA_RENDER", "IFW_QA_CPU_PAINT",
                                                             "IFW_QA_WINDOWS_PRESENT", "IFW_QA_WINDOWS_RESIDENCY"))]
    if (choices != ["WGPU_DX12_COMPILER"] or env["WGPU_DX12_COMPILER"] != "Fxc"
            or "IFW_QA_DWM_TRANSITIONS" in env):
        raise ValueError("The ordinary native renderer must select its own adapter and presentation settings")
    return {key: env[key] for key in choices}


def check_explorer(folder, name, row, log):
    registration = row["registration"]
    key = tuple(str(registration[k]) for k in ("pid", "hwnd", "iconId"))
    provider, receipt = row["provider"], row["delivery"]
    events = native_tray.provider_events(folder / "provider.log")
    invoked = native_tray.provider_event(events, "invoked")
    delivery = native_tray.delivery(log, key, invoked["startTick"], receipt["observedMs"],
                                    start_qpc=invoked["startQpc"], observed_qpc=receipt["observedQpc"])
    if (row["primaryArguments"] != ([] if name == "shell-reopen" else ["--autostart"])
            or not row["nativeShutdown"]["stableRegistration"] or row["nativeShutdown"]["exit"] != 0
            or not row["nativeShutdown"]["jobEmpty"] or row["providerIdentity"] != invoked["provider"]
            or provider["startQpc"] != invoked["startQpc"] or delivery != receipt or "LAUNCHER_OPEN " in log):
        raise ValueError("The Explorer provider, its callback or the original process cleanup changed")
    if name == "shell-reopen":
        retained = row["retainedWindow"]
        sample = native_tray.tray_open_root(log, receipt, retained["hidden"], retained["callbackShow"]["observedMs"])
        if sample != retained["rootAtTrayOpen"]:
            raise ValueError("The Shell did not open the original hidden root")


def read_case(folder, name, row):
    shell = name.startswith("shell-")
    path = folder / ("resident-primary.log" if shell else name + "-primary.log")
    log = path.read_text(encoding="utf-8")
    if (log.splitlines().count("CPU_PAINT_MODE backend=Dx12 device=Cpu selection=adapter") != 1
            or not re.search(r"^GDI_PRESENT_END frames=[1-9]\d* partial=0$", log, re.M)
            or not row["workerBefore"] or row["workerBefore"] != row["workerAfter"]):
        raise ValueError("The original native CPU editor and inventory worker did not survive activation")
    if shell:
        check_explorer(folder, name, row, log)
    else:
        second = (folder / (name + "-secondary.log")).read_text(encoding="utf-8").splitlines()
        checked = dict(row)
        observe.qualify(second, log.splitlines(), checked)
        if (row["primaryArguments"] or row["secondaryArguments"] or checked["foregroundHandoff"] != row["foregroundHandoff"]
                or row["initialWindow"] != row["reopenedWindow"] or row["stage"] != "drained"
                or row["primaryExit"] != 0 or not row["primaryJobEmpty"]):
            raise ValueError("The ordinary secondary, retained window or shutdown changed")
        if name == "keyboard":
            input_launch.check_handoff(row, row["secondaryLaunch"]["callerPid"])
        elif not row["nativeShutdown"]["stableRegistration"]:
            raise ValueError("The native icon disappeared during the ordinary second launch")
    return {"primary": row["primaryPid"], "worker": row["workerBefore"],
            "hwnd": int(row["openedWindow"]["hwnd"], 16) if shell else row["reopenedWindow"]}


def observe_case(name, folder, api, desk, gui, images, report, *, keyboard_desktop=None):
    folder.mkdir()
    token = keyboard_desktop.removeprefix("IfwQa_") if keyboard_desktop else None
    with observe.staged_profile(report, api, gui, images, token=token, local_temp=Path(tempfile.gettempdir())) as (exe, trial, env):
        report["rendererEnvironment"] = check_environment(env)
        activation = report["activation"] = {}
        if name.startswith("shell-"):
            reopen = name == "shell-reopen"
            env.update(IFW_QA_WINDOWS_TRAY="1", IFW_QA_TRAY_REOPEN=str(int(reopen)),
                       IFW_QA_MSAA_ICON="1", IFW_QA_TASKBAR_COMPARISON=str(int(reopen)))
            native_tray.resident(api, desk, exe, trial, env, folder, activation, subject="retained", reopen=reopen)
        else:
            desktop = keyboard_desktop or "Default"
            hwnd = observe.check(desk.thread_desktop(desk.thread()), "GetThreadDesktop(activation)")
            with ExitStack() as stack:
                witness, tray = None, None
                key = keyboard_desktop is not None
                if key:
                    stack.enter_context(desk.enumeration_witness(desktop, report))
                    witness = int(report["hiddenEnumerationWindow"], 16)
                else:
                    env["IFW_QA_WINDOWS_TRAY"] = "1"
                    tray = native_tray.NativeTray(api, desk, desktop, env["IFW_QA_INVENTORY_TOKEN"])
                    tray.watch_original(stack, activation)
                observe.cycle(api, desk, desktop, hwnd, witness, observe.recorder.load_windows_fixture(), exe,
                              observe.system_console_path(api.kernel), trial, env, folder, name, activation,
                              tray=not key, native_tray=tray, subject="retained",
                              keyboard_launcher=input_launch.keyboard_launcher if key else None)
    report["observed"] = read_case(folder, name, activation)


def compiler_pair(args, area):
    gui, worker, images, receipts = select_pair(args.tray, args.tray_sha256, args.head, area, args.desktop,
                                               args.desktop_sha256, archived_scan_observer=True)
    if receipts.get("windowLifetime") != "retained" or any(observe.recorder.pe_machine(p) != 0x8664 for p in (gui, worker)):
        raise ValueError("Expected the ordinary retained native x64 GUI and its matching worker")
    shutil.copyfile(worker, gui.with_name(worker.name))
    return gui, images, receipts


def check_keyboard_session(session, worker, inputs, supervisor, original_console):
    private = session["created"]["actual"]
    if (session["workerExit"] != 0 or not session["jobClosed"] or session["workerPid"] != worker["pid"]
            or supervisor != worker["parent"] or any(worker[k] != v for k, v in inputs.items())
            or not re.fullmatch(r"IfwQa_[0-9a-f]{32}", private) or not observe.ordinary_console(worker["context"], private)
            or worker["context"]["session"] != original_console["session"]
            or worker["activation"]["inputGesture"]["callerPid"] != worker["pid"]
            or session["cleanup"]["inputBeforeRestore"] != private or session["cleanup"]["inputAfterRestore"] != "Default"
            or not all(session["cleanup"].get(k) is True for k in ("switchBack", "namedClosed", "originalHandleClosed"))):
        raise ValueError("The foreground keyboard observer or its desktop handoff changed")


def main(args):
    directory = args.output.resolve()
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    sources = source_blobs(revision)
    with tempfile.TemporaryDirectory(prefix="ifw-activation-") as temp:
        gui, images, compiler = compiler_pair(args, Path(temp))
        original = dict(compilerRevision=args.head, observerRevision=revision, sources=sources, images=images, compiler=compiler)
        if args.replay:
            result = read(directory / "result.json")
            if (result["status"] != "passed" or any(result[k] != value for k, value in original.items())
                    or set(result["files"]) != {p.relative_to(directory).as_posix() for p in directory.rglob("*")
                                                if p.is_file() and p != directory / "result.json"}
                    or any(local_tray.file_sha(directory / n) != sha for n, sha in result["files"].items())):
                raise ValueError("The original report, input archives or evidence files changed")
            if (result["host"]["user"].casefold() != r"ifw-qa25\ifw-test" or result["host"]["vm"] is not True
                    or not all(observe.ordinary_console(result[k], "Default") for k in ("initialConsole", "returnedConsole"))
                    or result["initialConsole"]["session"] != result["returnedConsole"]["session"]):
                raise ValueError("The original guest console or user differs")
            worker = read(directory / "keyboard-worker.json")
            if result["cases"]["keyboard"] != worker:
                raise ValueError("The named worker report changed")
            check_keyboard_session(result["keyboardSession"], worker, original, result["supervisor"], result["initialConsole"])
            for name in CASES:
                row = result["cases"][name]
                if row["rendererEnvironment"] != {"WGPU_DX12_COMPILER": "Fxc"} or any(
                        row["stagedProfile"][k] != value for k, value in images.items()):
                    raise ValueError("The staged programs or presentation settings changed")
                if not row["cleanupConfirmed"] or row["observed"] != read_case(directory / name, name, row["activation"]):
                    raise ValueError("The original activation or its cleanup differs: " + name)
            return
        native = runpy.run_path(str(QA / "windows-desktop/run.py"))
        api, desk = observe.recorder.Win32(), observe.Desktop()
        identity = host_identity(observe, desk, args.keyboard_desktop or "Default")
        if args.keyboard_desktop:
            if not re.fullmatch(r"IfwQa_[0-9a-f]{32}", args.keyboard_desktop):
                raise ValueError("Expected the supervisor's private input desktop")
            worker = dict(**original, pid=os.getpid(), parent=os.getppid(), host=identity, context=desk.context())
            try:
                observe_case("keyboard", directory / "keyboard", api, desk, gui, images, worker,
                             keyboard_desktop=args.keyboard_desktop)
            finally:
                observe.recorder.write(directory / "keyboard-worker.json", worker)
            return
        directory.mkdir(parents=True, exist_ok=False)
        result = dict(**original, host=identity, supervisor=os.getpid(), initialConsole=desk.context(), status="incomplete", cases={})
        try:
            for name in CASES:
                row = result["cases"][name] = {}
                try:
                    if name == "keyboard":
                        session = result["keyboardSession"] = {}
                        with native["named_input_desktop"](desk, session) as private:
                            argv = ["--keyboard-desktop", private, "--head", args.head, "--desktop", args.desktop,
                                    "--desktop-sha256", args.desktop_sha256, "--tray", args.tray,
                                    "--tray-sha256", args.tray_sha256, "--output", directory]
                            native["run_worker"](SCRIPT, argv, private, ROOT, session, timeout_seconds=240)
                        worker = read(directory / "keyboard-worker.json")
                        row.update(worker)
                        check_keyboard_session(session, worker, original, os.getpid(), result["initialConsole"])
                    else:
                        observe_case(name, directory / name, api, desk, gui, images, row)
                    if not row["cleanupConfirmed"] or not observe.ordinary_console(desk.context(), "Default"):
                        raise ValueError("The original console and owned profile were not restored")
                except Exception as exc:
                    row["failures"] = observe.failures(exc)
                    if (not row.get("cleanupConfirmed") or observe.CleanupUnconfirmed.in_chain(exc)
                            or not observe.ordinary_console(desk.context(), "Default")):
                        raise
            if any("failures" in case for case in result["cases"].values()):
                raise ValueError("A local activation case failed. Inspect its retained native observations.")
            result["status"] = "passed"
        except Exception as exc:
            result["failures"] = observe.failures(exc)
            raise
        finally:
            result["returnedConsole"] = desk.context()
            result["files"] = {p.relative_to(directory).as_posix(): local_tray.file_sha(p)
                               for p in directory.rglob("*") if p.is_file()}
            observe.recorder.write(directory / "result.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("desktop", "tray", "output"):
        parser.add_argument("--" + key, type=Path, required=True)
    for key in ("desktop-sha256", "tray-sha256", "head"):
        parser.add_argument("--" + key, required=True)
    parser.add_argument("--replay", action="store_true")
    parser.add_argument("--keyboard-desktop", help=argparse.SUPPRESS)
    main(parser.parse_args())

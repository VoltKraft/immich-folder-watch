"""Read three first editors on a private native Windows ARM64 console desktop."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile

import arm64_replay as proof

HERE, QA, ROOT, TARGET = proof.HERE, proof.QA, proof.ROOT, proof.TARGET
ART = ROOT / "artifacts/rust"
PAIR = ART / "windows-display-inputs"
OUT = ART / proof.PATH
launcher = proof.shared.tray_menu.launcher
recorder = launcher.recorder
sha = proof.shared.local_tray.file_sha
read = proof.shared.read


def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def stage_settings(trial, env, case, folder):
    local = trial / "LOCALAPPDATA"
    if Path(env["LOCALAPPDATA"]) != local or trial.resolve(strict=True) != trial or not local.is_dir():
        raise ValueError("Expected the owned staged LocalAppData directory")
    marker = trial / "language.owner"
    with marker.open("xb") as stream:
        stream.write(proof.MARKER)
    app = local / "Immich Folder Watch"
    app.mkdir()
    config = app / "config.yaml"
    if case != "auto":
        with config.open("xb") as stream:
            stream.write(proof.shared.preference(case))
        shutil.copyfile(config, folder / "config.yaml")
    env.update(USERPROFILE=str(trial), IFW_QA_LANGUAGE_PROFILE=str(trial), IFW_QA_WINDOWS_TRAY="1",
               PSModuleAnalysisCachePath=str(trial / "ModuleAnalysisCache"))
    return marker, config


def observe_ps(program, options, env, trial, out):
    with out.open("xb") as stdout, out.with_suffix(".stderr").open("xb") as stderr:
        subprocess.run([program, "-NoLogo", "-NoProfile", "-NonInteractive", "-Sta", "-ExecutionPolicy", "Bypass",
                        "-File", HERE / "arm64_observe.ps1", *options],
                       stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr, env=env, cwd=trial,
                       timeout=30, creationflags=subprocess.CREATE_NO_WINDOW, check=True)
    return read(out)


def native_culture(api, env, trial, folder):
    system = Path(launcher.system_console_path(api.kernel)).parent
    programs = [system / "WindowsPowerShell/v1.0/powershell.exe"]
    if env.get("ProgramW6432") or env.get("PROGRAMW6432"):
        programs.append(Path(env.get("ProgramW6432") or env["PROGRAMW6432"]) / "PowerShell/7/pwsh.exe")
    errors = []
    for index, program in enumerate(programs):
        if not program.is_file():
            continue
        output = folder / f"culture-host-{index}.json"
        try:
            culture = observe_ps(program, ["-Culture"], env, trial, output)
            proof.check_culture(culture)
            if not program.samefile(culture["image"]):
                raise ValueError("The observed process image differs from the selected PowerShell host")
        except (OSError, ValueError, subprocess.SubprocessError) as error:
            errors.append(str(error))
            continue
        shutil.copyfile(output, folder / "culture.json")
        return program, culture
    raise RuntimeError(f"No native ARM64 PowerShell supplied a consistent Windows UI culture ({errors})")


def run_case(desktop, api, binary, images, case, name, session):
    folder = OUT / case
    folder.mkdir()
    row = dict(case=case, guiArguments=[], observerPid=os.getpid(), before=desktop.context())
    if not proof.ordinary_console(row["before"], name):
        raise ValueError("The worker is outside the owned private input desktop")
    try:
        with launcher.staged_profile(row, api, binary, images) as (exe, trial, env):
            marker, config = stage_settings(trial, env, case, folder)
            row.update(languageRoot=env["IFW_QA_LANGUAGE_PROFILE"], userProfile=env["USERPROFILE"],
                       localAppData=env["LOCALAPPDATA"], languageConfig=str(config))

            def settings():
                return {"marker": sha(marker), "config": sha(config) if os.path.lexists(config) else None}
            row["settingsBefore"] = settings()
            (trial / "empty/language-fixture.jpg").write_bytes(b"synthetic inventory")
            ps, culture = native_culture(api, env, trial, folder)
            logfile = folder / "gui.log"
            handle = desktop.thread_desktop(desktop.thread())
            with (logfile.open("xb", buffering=0) as log, subprocess.Popen(
                    [exe], cwd=trial, env=env, stdin=subprocess.PIPE, stdout=log, stderr=subprocess.STDOUT,
                    creationflags=subprocess.CREATE_NO_WINDOW) as app):
                try:
                    row["primaryPid"] = app.pid
                    worker = row["inventoryPid"] = recorder.owned_worker(api, app, logfile, recorder.await_value)
                    app.stdin.write(b"B")  # Release the normal registration and inventory barrier.
                    app.stdin.flush()
                    with closing(recorder.load_windows_fixture().Windows(app.pid, handle)) as windows:
                        def visible():
                            recorder.wait_running(app)
                            text = logfile.read_text(encoding="utf-8")
                            if "READY Visible Unavailable" in text and "INVENTORY_COMPLETE files=1 changed=0 pass=1" in text:
                                return windows.visible(waiting_for_first=True)
                            return None
                        hwnd = recorder.await_value(visible, "The original fallback editor did not appear", delay=.08)
                        window = desktop.window(hwnd)
                        row["window"] = dict(hwnd=hwnd, pid=window["pid"], desktop=desktop.name(desktop.thread_desktop(window["tid"])),
                                             session=desktop.pid_session(app.pid), visible=bool(desktop.visible(hwnd)),
                                             matches=desktop.count_top_level_window(handle, hwnd))
                        if row["window"]["pid"] != app.pid or row["window"]["desktop"] != name or row["window"]["matches"] != 1:
                            raise ValueError("The original window is outside the private input desktop")
                        parent, image = api.processes()[worker]
                        row["workerAtCapture"] = [parent, image.casefold()]
                        editor = observe_ps(ps, ["-SubjectPid", str(app.pid), "-Window", str(hwnd)], env, trial, folder / "editor.json")
                        if windows.visible() != hwnd or not proof.ordinary_console(desktop.context(), name):
                            raise ValueError("The original editor or private input desktop changed during capture")
                    app.stdin.write(b"Q")
                    app.stdin.flush()
                    row["primaryExit"] = app.wait(timeout=20)
                    row["workerAliveAfterQuit"] = worker in api.processes()
                finally:
                    if app.poll() is None:
                        app.stdin.close()
                        try:
                            app.wait(timeout=12)
                        except subprocess.TimeoutExpired:
                            app.kill()
                            app.wait(timeout=5)
            row["settingsAfter"] = settings()
        row["after"] = desktop.context()
        return proof.verify_case(row, editor, culture, logfile.read_text(encoding="utf-8"), images, case, session, name)
    finally:
        write(folder / "case.json", row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker-desktop", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if (os.name != "nt" or os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("RUNNER_OS") != "Windows"
            or os.getenv("RUNNER_ENVIRONMENT") != "github-hosted" or os.getenv("RUNNER_ARCH") != "ARM64"
            or os.getenv("GITHUB_REPOSITORY") != "VoltKraft/immich-folder-watch"
            or os.getenv("GITHUB_REF") != "refs/heads/rewrite/rust"):
        parser.error("Use the branch's disposable native Windows ARM64 display job")
    native = runpy.run_path(str(QA / "windows-desktop/run.py"))
    desktop = native["Desktop"]()
    head = os.environ["GITHUB_SHA"]
    pair, build = read(PAIR / "display-build.json"), read(PAIR / "canonical/build.json")
    images = {"gui": sha(PAIR / proof.GUI), "worker": sha(PAIR / proof.WORKER)}
    if (pair["target"] != TARGET or pair["revision"] != head or build["source"] != head or build["target"] != TARGET
            or pair["run"] != os.environ["GITHUB_RUN_ID"] or pair["attempt"] != os.environ["GITHUB_RUN_ATTEMPT"]
            or images != {"gui": build["binarySha256"], "worker": pair["inventory"]["worker"]}
            or any(sha(PAIR / f) != pair["files"][f] for f in (proof.GUI, proof.WORKER, "canonical/build.json"))
            or any(native["pe_machine"](PAIR / f) != 0xaa64 for f in (proof.GUI, proof.WORKER))):
        raise ValueError("The original native ARM64 compiler or its canonical images differ")
    if args.worker_desktop:
        name = args.worker_desktop
        session = {"workerPid": os.getpid(), "beforeSwitch": desktop.context()}
        if not native["ordinary_console"](desktop.context(), name) or not re.fullmatch("IfwQa_[a-f0-9]{32}", name):
            raise ValueError("Expected the worker on the supervisor's owned private desktop")
        with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"]) as temp:
            binary = Path(temp) / Path(proof.GUI).name
            shutil.copyfile(PAIR / proof.GUI, binary)
            shutil.copyfile(PAIR / proof.WORKER, binary.parent / proof.WORKER)
            api = recorder.Win32()
            for case in proof.CASES:
                run_case(desktop, api, binary, images, case, name, session)
        return
    OUT.mkdir(exist_ok=False)
    session = dict(verified=False, source=head, target=TARGET, run=pair["run"], attempt=pair["attempt"],
                   pairReceipt=sha(PAIR / "display-build.json"), observerSources=proof.source_hashes(head, verify_checkout=True))
    try:
        with native["named_input_desktop"](desktop, session) as name:
            native["run_worker"](Path(__file__).resolve(), ["--worker-desktop", name], name, ROOT, session, timeout_seconds=360)
        session["returnedDesktop"] = desktop.context()
        if (session["workerExit"] != 0 or session["jobClosed"] is not True or not native["ordinary_console"](session["returnedDesktop"], "Default")
                or session["cleanup"]["inputAfterRestore"] != "Default" or session["returnedDesktop"]["session"] != session["beforeSwitch"]["session"]
                or not all(session["cleanup"][k] is True for k in ("switchBack", "namedClosed", "originalHandleClosed"))):
            raise ValueError("The private worker, job or original console was not restored")
        for case in proof.CASES:
            folder = OUT / case
            proof.verify_case(read(folder / "case.json"), read(folder / "editor.json"), read(folder / "culture.json"),
                              (folder / "gui.log").read_text(encoding="utf-8"), images, case, session, name)
        session["verified"] = True
    finally:
        write(OUT / "session.json", session)


if __name__ == "__main__":
    main()

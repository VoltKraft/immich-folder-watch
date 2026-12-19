"""Prepare authentic ETW inputs and compare the ordinary x64 editor with installed WPF on the local QA console."""
import argparse
from contextlib import ExitStack
from hashlib import file_digest, sha256
import json
import importlib.util
import os
from pathlib import Path
import platform
import re
import shutil
import socket
from types import SimpleNamespace
import subprocess
import sys
import tempfile
import uuid
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
QA = HERE.parent
ROOT = QA.parents[1]
TARGET = "x86_64-pc-windows-msvc"
MSI = "419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187"
WPF = "b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675"
PRODUCT = "{50554B02-DB63-4388-A959-8F0B25856F5A}"
OBSERVER_INPUTS = {
    "file-observer.exe": {
        "artifact": 15157450469, "run": 45902089309,
        "archiveSha256": "7d050656a06ed04c0ccd79b4947575a80d144d67709a1d43e7e4ce6ebbc1e94d",
        "member": "file-observer.exe", "sha256": "3ba756d434a0c3eabb9db5cd4a7a57b3380ad549bb24e93088f8ea2151550a27",
        "revision": "69b3ddd5cc7048f209f8f0202d65dd3118d7cad0", "source": "windows-inventory/file-observer.cpp"},
    "present.exe": {
        "artifact": 15191997288, "run": 45979619561,
        "archiveSha256": "2338eba8784f413b77493bc2d9499d2d2127b5895a748115aaf46ef20407a16b",
        "member": "windows-warm-window/x86_64-pc-windows-msvc/cpu-paint/handoff/present.exe",
        "sha256": "f160721d55aa64041c1a0ba13b0ce79e5d0289855079b3f1c8f5cf830f2b5ce2",
        "revision": "483f0534ffdddb0f677b62fcd3b5b48cc2b0fa98", "source": "windows-performance/present.cpp"},
}


def digest(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def write(path, value):
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False, encoding="utf8") as file:
        json.dump(value, file, indent=2, ensure_ascii=False, allow_nan=False)
        file.write("\n")
    Path(file.name).replace(path)


SOURCE_DIGESTS = {
    "tools/rust-qa/windows-inventory/file-observer.cpp": "eee2087ef978f3bab384239566804a4da501d4fcc56c547ebdafac3671c1f634",
    "tools/rust-qa/windows-performance/etw-owned.h": "84da1276a3439d510381a1d7f4e6930559eca5160d6b13cac3882dfe36348b23",
    "tools/rust-qa/windows-performance/present.cpp": "129cca022eeb035c0d799cbc772e539cb808d12edd9409d125a345eb68dd07d6"
}


def observer_receipt(*, history=False):
    result = {}
    for name, row in OBSERVER_INPUTS.items():
        sources = {}
        for relative in (row["source"], "windows-performance/etw-owned.h"):
            path = QA / relative
            git_name = path.relative_to(ROOT).as_posix()
            data = path.read_bytes().replace(b"\r\n", b"\n")
            original = subprocess.check_output(["git", "show", row["revision"] + ":" + git_name], cwd=ROOT) if history else data
            if data != original or sha256(data).hexdigest() != SOURCE_DIGESTS[git_name]:
                raise ValueError("The ETW observer source differs from the original compiler checkout: " + relative)
            sources[git_name] = sha256(data).hexdigest()
        result[name] = {**row, "sources": sources}
    return {"target": TARGET, "msiSha256": MSI, "installedExeSha256": WPF, "observers": result}


def prepare(args):
    if digest(args.msi) != MSI:
        raise ValueError("Expected the original 3.0.4 x64 MSI")
    receipt = observer_receipt(history=True)
    members = {}
    for name, path in (("file-observer.exe", args.file_archive), ("present.exe", args.present_archive)):
        row = OBSERVER_INPUTS[name]
        if digest(path) != row["archiveSha256"]:
            raise ValueError("The original ETW compiler ZIP differs from its Actions digest: " + name)
        with ZipFile(path) as archive:
            data = archive.read(row["member"])
        if sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("The archived native ETW observer differs: " + name)
        members[name] = data
    args.output.mkdir(parents=True, exist_ok=False)
    for name, data in members.items():
        (args.output / name).write_bytes(data)
    write(args.output / "observers.json", receipt)


def load_recorder():
    # Embedded Python imports sibling modules only from explicitly selected directories.
    sys.path[:0] = [str(QA / "windows-performance"), str(QA / "windows-desktop"), str(QA), str(HERE)]
    import ordinary_gui_archive
    import window_quit_guest
    from win32 import Desktop, ordinary_console
    spec = importlib.util.spec_from_file_location("ifw_local_performance", QA / "windows-performance/run.py")
    recorder = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(recorder)
    import native
    import cpu_frames
    return recorder, native, cpu_frames, ordinary_gui_archive, window_quit_guest, Desktop, ordinary_console


def observer_sources(head):
    spec = importlib.util.spec_from_file_location("ifw_performance_sources", QA / "windows-services/service_sources.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    files = [QA / name for name in (
        "windows-local/performance_guest.py", "windows-local/ordinary_gui_archive.py", "windows-local/window_quit_guest.py",
        "windows-performance/run.py", "windows-performance/native.py", "windows-performance/metrics.py",
        "windows-performance/cpu_frames.py", "windows-performance/calibration_visibility.py",
        "windows-performance/build.py", "windows-inventory/scan.py",
        "windows-cpu-paint/measure.py", "windows-gdi-present/gdi_case.py", "windows-desktop/win32.py",
        "windows-launcher/local_tray.py", "windows-services/service_sources.py", "observe-windows-gui.py")]
    return module.verify_checkout(ROOT, files, head)


def installed_app():
    import winreg
    path = Path(r"C:\Program Files\Immich Folder Watch\bin\ImmichFolderWatch.exe")
    key = "SOFTWARE\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\" + PRODUCT
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key, access=winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as entry:
        fields = {name: winreg.QueryValueEx(entry, name)[0] for name in ("DisplayName", "DisplayVersion", "WindowsInstaller")}
    if (fields != {"DisplayName": "Immich Folder Watch", "DisplayVersion": "3.0.4", "WindowsInstaller": 1}
            or path.resolve(strict=True) != path or digest(path) != WPF):
        raise ValueError("Expected the registered 3.0.4 x64 MSI and its original installed WPF executable")
    return path, fields


def local_profile(native):
    home = Path(r"C:\Users\ifw-test")
    local = native.known_folder("f1b32785-6fba-4fcf-9d55-7b8e7f157091")
    startup = native.known_folder("b97d20bb-f46a-4c97-ba10-5e3608430854")
    if (local != home / "AppData/Local" or startup != home / "AppData/Roaming/Microsoft/Windows/Start Menu/Programs/Startup"
            or local.resolve(strict=True) != local or startup.resolve(strict=True) != startup):
        raise ValueError("The Windows Known Folders do not belong to the isolated standard account")
    product, shortcut = local / "Immich Folder Watch", startup / "Immich Folder Watch.lnk"
    native.absent(product)
    native.absent(shortcut)
    return lambda media, endpoint: native.owned_wpf_profile(media, endpoint, product, shortcut)


def probe_trace(executable, area, present):
    """Test creation and release under the subject user's unchanged token before starting either application."""
    area.mkdir()
    name = ("IFW-RW02-" if present else "IFW-Files-") + uuid.uuid4().hex
    etl = area / ("subject.etl" if present else "files.etl")
    command = ([executable, str(os.getpid()), etl, name, "--timings"] if present else
               [executable, str(os.getpid()), name, etl, area, "rust"])
    start_refused = False
    try:
        probe = subprocess.run(command, input=b"\n", stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               cwd=area, timeout=40, creationflags=subprocess.CREATE_NO_WINDOW)
        text = probe.stdout.decode("ascii", errors="replace")
        # StartTrace returned an error before this controller acquired any session.
        start_refused = probe.returncode == 3 and bool(re.fullmatch(r"START_ERROR [1-9]\d*\s*", text))
        lines = text.splitlines()
        expected = "READY" if present else f"READY {os.getpid()} rust"
        admitted = probe.returncode == 0 and lines[:1] == [expected] and lines[-1:] == ["COMPLETE"]
        return {"admitted": admitted, "exit": probe.returncode, "output": text}
    finally:
        if not start_refused:
            subprocess.run([executable, "--stop-owned", etl, name], cwd=area, stdin=subprocess.DEVNULL,
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, check=True, timeout=15,
                           creationflags=subprocess.CREATE_NO_WINDOW)


def compare_trials(rec, frames, api, area, args, report, gui, wpf, observers, profile, temp, token, probes, lifetime):
    fixture = rec.load_windows_fixture()
    user_sid = rec.sid()
    output = args.output
    present = observers / "present.exe" if probes["present"]["admitted"] else None
    no_present = None if present else "ETW preflight: " + probes["present"]["output"].strip()
    file_observer = observers / "file-observer.exe" if probes["files"]["scanEnabled"] else None
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as offline:
        offline.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        offline.bind(("127.0.0.1", 0))
        endpoint = "http://127.0.0.1:" + str(offline.getsockname()[1])
        for subject, image in (("wpf", wpf), ("rust", gui)):
            for number in range(1, rec.TRIALS + 1):
                name = f"{subject}-{number}"
                row = {"metrics": {}}
                report["trials"][subject].append(row)
                write(output / "result.json", report)
                try:
                    rec.trial(api, fixture, subject, image, present, area / name, endpoint, user_sid, 0x8664,
                              output / (name + ".log"), token, ordinary_frames=frames if subject == "rust" else None,
                              window_lifetime=lifetime, local_temp=temp, profile_factory=profile,
                              present_unavailable=no_present, partial=row)
                except (OSError, TimeoutError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                    if rec.CleanupUnconfirmed.in_chain(exc):
                        raise
                    row["idleError"] = f"{type(exc).__name__}: {exc}"
                trace = area / name / "present.log"
                if trace.is_file():
                    saved = output / (name + "-presents.log")
                    shutil.copyfile(trace, saved)
                    row["presentLogSha256"] = digest(saved)
                write(output / "result.json", report)
                if file_observer is None:
                    row["scan"] = {"reason": probes["files"]["skipReason"]}
                else:
                    try:
                        row["scan"] = rec.measure_scan(api, fixture, subject, image, file_observer, area / (name + "-scan"),
                            endpoint, user_sid, output, rec.await_value, rec.stop_subject, rec.p95, token,
                            local_temp=temp, profile_factory=profile)
                        row["metrics"].update(row["scan"]["metrics"])
                    except (OSError, TimeoutError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                        if rec.CleanupUnconfirmed.in_chain(exc):
                            raise
                        row["scan"] = {"error": f"{type(exc).__name__}: {exc}"}
                write(output / "result.json", report)
            summary = rec.summarize(report["trials"][subject])
            budget_file = output / "reference-budget.json"
            if subject == "wpf":
                fixed = {"reference": summary, "maximums": rec.budgets(summary), "trials": rec.TRIALS,
                         "idleSeconds": rec.IDLE_SECONDS, "settleSeconds": rec.SETTLE_SECONDS,
                         "sourceInputsSha256": digest(output / "inputs.json"),
                         "rawTrialsSha256": sha256(json.dumps(report["trials"]["wpf"], sort_keys=True).encode()).hexdigest()}
                write(budget_file, fixed)
                report["budgetSha256"] = digest(budget_file)
            else:
                if digest(budget_file) != report["budgetSha256"]:
                    raise ValueError("The WPF budget changed after the candidate started")
                report["comparison"] = rec.comparison(json.loads(budget_file.read_bytes())["maximums"], summary)


def run_guest(args):
    if os.name != "nt" or os.getenv("GITHUB_ACTIONS") or os.getenv("RUNNER_ENVIRONMENT"):
        raise ValueError("The native run requires the dedicated local Windows x64 console")
    rec, native, frames, archives, quit_guest, Desktop, ordinary_console = load_recorder()
    desktop = Desktop()
    host = quit_guest.host_identity(SimpleNamespace(recorder=rec, ordinary_console=ordinary_console), desktop, "Default")
    api = rec.Win32()
    wpf, product = installed_app()
    profile = local_profile(native)
    if any(image.casefold() == wpf.name.casefold() for _, image in api.processes().values()):
        raise ValueError("A WPF process already exists in the disposable guest")
    args.output = args.output.resolve()
    observed = args.observers.resolve(strict=True)
    original = observer_receipt()
    if (json.loads((observed / "observers.json").read_bytes()) != original
            or any(digest(observed / name) != row["sha256"] for name, row in OBSERVER_INPUTS.items())):
        raise ValueError("The ETW preparation receipt or original observer image changed")
    if any(rec.pe_machine(path) != 0x8664 for path in (wpf, *(observed / name for name in OBSERVER_INPUTS))):
        raise ValueError("Expected native x64 images for WPF and its ETW observers")
    temp = Path(tempfile.gettempdir()).resolve(strict=True)
    args.output.mkdir(parents=True, exist_ok=False)
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    host.update(userSid=rec.sid(), windowsVersion=platform.version(), logicalProcessors=os.cpu_count(),
                observerPid=os.getpid())
    report = {"status": "running", "host": host, "target": TARGET, "compilerRevision": args.head, "observerRevision": head,
              "trials": {"wpf": [], "rust": []}, "console": desktop.context(), "qpcFrequency": api.frequency}
    try:
        with ExitStack() as resources:
            area = resources.enter_context(rec.owned_directory(api, temp, "ifw-rw02-" + uuid.uuid4().hex))
            sources = observer_sources(head)
            selected, worker, images, compiler = archives.select_pair(
                args.tray, args.tray_sha256, args.head, area, args.desktop, args.desktop_sha256, archived_scan_observer=True)
            if any(rec.pe_machine(p) != 0x8664 for p in (selected, worker)):
                raise ValueError("Expected the ordinary native x64 GUI and its inventory worker")
            stage = area / "subject"
            stage.mkdir()
            gui = stage / selected.name
            shutil.copyfile(selected, gui)
            shutil.copyfile(worker, stage / worker.name)
            for path, pin in {wpf: WPF, gui: images["gui"], stage / worker.name: images["worker"],
                              **{observed / n: row["sha256"] for n, row in OBSERVER_INPUTS.items()}}.items():
                resources.enter_context(rec.pin_path(api, path, False))
                if digest(path) != pin:
                    raise ValueError("The pinned image differs from its original compiler: " + path.name)
            probes = {"present": probe_trace(observed / "present.exe", area / "probe-present", True),
                      "files": probe_trace(observed / "file-observer.exe", area / "probe-files", False)}
            file_probe = probes["files"]
            free = shutil.disk_usage(temp).free
            file_probe.update(freeBytes=free, scanEnabled=file_probe["admitted"] and free >= 4 * 1024**3)
            if not file_probe["scanEnabled"]:
                file_probe["skipReason"] = ("File ETW admission: " + file_probe["output"].strip() if not file_probe["admitted"]
                                            else "Less than 4 GiB available for the private 3072 MiB trace and corpus")
            write(args.output / "etw-admission.json", probes)
            token, workload = rec.create_fixture(area, resources, api, local_temp=temp, populate=file_probe["scanEnabled"])
            resources.enter_context(rec.pin_path(api, area / "files", True))
            facts = {"compiler": compiler, "compilerRevision": args.head, "observerRevision": head, "images": images,
                     "installedProduct": product, "installedPath": str(wpf), "originalInputs": original,
                     "workload": workload, "host": host, "etw": probes, "observerFiles": sources}
            write(args.output / "inputs.json", facts)
            compare_trials(rec, frames, api, area, args, report, gui, wpf, observed, profile, temp, token, probes,
                           compiler.get("windowLifetime", "teardown"))
        local_profile(native)  # Recheck both known folders after deleting the final owned profile.
        report["returnedDesktop"] = desktop.context()
        if not ordinary_console(report["returnedDesktop"], "Default") or any(i.casefold() == wpf.name.casefold() for _, i in api.processes().values()):
            raise ValueError("The original QA console or WPF cleanup could not be verified")
        rows = report["comparison"]
        report["missing"] = [k for k,v in rows.items() if v["passed"] is None]
        report["overBudget"] = [k for k,v in rows.items() if v["passed"] is False]
        report["status"] = "over-budget" if report["overBudget"] else "partial" if report["missing"] else "within-limits"
        report["cleanupConfirmed"] = True
        return 0 if report["status"] == "within-limits" else 1
    except Exception as exc:
        report.update(status="error", error=f"{type(exc).__name__}: {exc}")
        raise
    finally:
        write(args.output / "result.json", report)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    prep = modes.add_parser("prepare")
    for arg in ("file-archive", "present-archive", "msi", "output"):
        prep.add_argument("--" + arg, type=Path, required=True)
    guest = modes.add_parser("run")
    for arg in ("desktop", "tray", "observers", "output"):
        guest.add_argument("--" + arg, type=Path, required=True)
    for arg in ("desktop-sha256", "tray-sha256", "head"):
        guest.add_argument("--" + arg, required=True)
    args = parser.parse_args()
    if args.mode == "prepare":
        return prepare(args)
    return run_guest(args)


if __name__ == "__main__":
    sys.exit(main())

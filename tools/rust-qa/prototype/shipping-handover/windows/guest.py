"""Resume a Rust checkpoint with the installed 3.0.4 WPF desktop on the offline x64 guest."""
from contextlib import contextmanager
import argparse
import ctypes
from ctypes import wintypes as wt
import json
import os
from pathlib import Path
import runpy
import subprocess


HERE = Path(__file__).resolve().parent
COMMON = runpy.run_path(str(HERE.parent / "handover.py"))
WINDOWS = runpy.run_path(str(HERE.parents[1] / "windows_guest.py"))
APP = Path(r"C:\Program Files\Immich Folder Watch\bin\ImmichFolderWatch.exe")
PROVISION = Path(r"C:\Program Files\IFW-Handover-QA\installed.json")


def creation_time(process):
    times = ctypes.WinDLL("kernel32", use_last_error=True).GetProcessTimes
    times.argtypes = [wt.HANDLE, *([ctypes.POINTER(wt.FILETIME)] * 4)]
    stamps = [wt.FILETIME() for _ in range(4)]
    if not times(int(process._handle), *(ctypes.byref(stamp) for stamp in stamps)):
        raise ctypes.WinError(ctypes.get_last_error())
    return stamps[0].dwHighDateTime << 32 | stamps[0].dwLowDateTime


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("worker", "dotnet", "reader", "pwsh", "output"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    state = WINDOWS["preflight"]()
    provision = json.loads(PROVISION.read_bytes())
    assert provision["installExit"] == 0 and provision["msiSha256"] == "419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187"
    assert provision["exeSha256"] == COMMON["sha"](APP) == "b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675"
    profile = Path(os.environ["LOCALAPPDATA"]) / "Immich Folder Watch"
    assert profile == Path(r"C:\Users\ifw-test\AppData\Local\Immich Folder Watch")
    native = WINDOWS["run_ps"]("""
        @{ sid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;
           wpf=@(Get-Process ImmichFolderWatch -ErrorAction SilentlyContinue).Count;
           rust=@(Get-Process immich-folder-watch-worker -ErrorAction SilentlyContinue).Count;
           profile=[Environment]::GetFolderPath('LocalApplicationData') } | ConvertTo-Json -Compress
    """)
    if native["sid"] != provision["sid"] or native["wpf"] or native["rust"] or Path(native["profile"]) != profile.parent:
        raise RuntimeError("Expected the provisioned standard user and both writers stopped.")
    observe(args, profile, provision, state, fresh=False)


def local_quit(disc, area):
    """Use the same checked local PowerShell tree as the preceding guided WPF visits."""
    relative = Path("tools/rust-qa/prototype/shipping-handover/windows/quit.ps1")
    for path in (relative, Path("tools/rust-qa/windows-msi-interop/reverse/quit-source.ps1"),
                 Path("packaging/windows/Test-InstalledUpgrade.ps1")):
        if COMMON["sha"](area / path) != COMMON["sha"](disc / path):
            raise ValueError("The installed WPF Quit helper differs from the original media.")
    return area / relative


class QuitIdentityError(RuntimeError):
    pass


class QuitWindowError(RuntimeError):
    pass


class QuitReceiverError(RuntimeError):
    pass


class QuitCommandError(RuntimeError):
    pass


def quit_failure(stderr):
    # The fresh desktop reports only exception types and frames over COM1.
    for marker, kind in (("Expected the original installed", QuitIdentityError),
                         ("Missing original WPF window", QuitWindowError),
                         ("WPF tray receiver", QuitReceiverError)):
        if marker in stderr:
            return kind("WPF tray Quit failed")
    return QuitCommandError("WPF tray Quit failed")


def observe(args, profile, provision, state, *, fresh):
    """Run after the appropriate guest preflight, with a new standard-user profile."""
    expected = r"IFW-DESKTOP-QA\ifw-ui" if fresh else r"IFW-QA25\ifw-test"
    if state["account"].lower() != expected.lower() or state["hasNetworkAdapter"]:
        raise RuntimeError("Unexpected handover account or network adapter")
    args.output.mkdir()
    sessions = []

    @contextmanager
    def launch(live, media):
        assert live == profile and media.is_dir()
        seq = len(sessions) + 1
        out = args.output / f"wpf-{seq}.log"
        receipt = args.output / f"quit-{seq}.json"
        with out.open("xb") as log:
            process = subprocess.Popen([APP], cwd=APP.parent, stdout=log, stderr=subprocess.STDOUT)
            created = creation_time(process)
            try:
                try:
                    yield
                finally:
                    if process.poll() is not None:
                        raise RuntimeError(f"WPF exited before Quit: {process.returncode}")
                    script = local_quit(HERE.parents[4], args.pwsh.parent.parent) if fresh else HERE / "quit.ps1"
                    quit_process = subprocess.run([args.pwsh, "-NoProfile", "-NonInteractive", "-STA", "-ExecutionPolicy", "RemoteSigned", "-File",
                        script, "-ProcessId", str(process.pid), "-Created", str(created),
                        "-Evidence", receipt, *(["-FreshDesktop"] if fresh else [])],
                        capture_output=True, encoding="utf-8", errors="replace",
                        creationflags=0 if fresh else subprocess.CREATE_NO_WINDOW, timeout=50)
                    if quit_process.returncode:
                        if fresh:
                            raise quit_failure(quit_process.stderr)
                        raise RuntimeError(f"Could not select ordinary WPF Quit: {quit_process.stderr[-2000:]}")
                    if process.wait(timeout=35):
                        raise RuntimeError(f"Original WPF process failed: {process.returncode}")
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=15)
        record = json.loads(receipt.read_bytes())
        assert record["pid"] == process.pid and record["created"] == created
        sessions.append({**record, "exitCode": process.returncode, "logSha256": COMMON["sha"](out)})

    # Reserve an empty, new normal application directory in the synthetic account.
    # Keep it with the trial evidence after both writers stop, including on failure.
    profile.mkdir()
    reserved = profile.stat()
    try:
        with COMMON["serving_peer"]() as peer:
            result = COMMON["trial"](args.worker, args.dotnet, args.reader, args.output, peer, launch, shipping_profile=profile)
    finally:
        if not os.path.samestat(reserved, profile.stat()):
            raise RuntimeError("The reserved shipping profile directory changed.")
        profile.rename(args.output / "installed-profile")
    assert len(sessions) == 2 and sessions[0]["created"] < sessions[1]["created"]
    result.update(wpf=sessions, installation=provision, platform=state)
    (args.output / "result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

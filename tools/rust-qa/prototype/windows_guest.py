"""Run the native prototype worker journey and observe its sibling GUI on the offline QA console."""
import ctypes
import hashlib
import json
import os
import platform
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
GUI, WORKER = "immich-folder-watch.exe", "immich-folder-watch-worker.exe"
PS = ("powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive", "-Command")


def run_ps(script, *, env=None, timeout=90):
    result = subprocess.run([*PS, "[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false); "
                             "$ErrorActionPreference='Stop';" + script],
                            capture_output=True, encoding="utf-8", errors="replace", env=env, timeout=timeout)
    if result.returncode:
        raise RuntimeError(result.stderr[-4000:])
    return json.loads(result.stdout)


def preflight():
    if (sys.platform != "win32" or platform.machine().upper() != "AMD64"
            or os.environ.get("COMPUTERNAME", "").lower() != "ifw-qa25"
            or os.environ.get("SESSIONNAME", "").lower() != "console"
            or os.environ.get("USERNAME", "").lower() != "ifw-test"
            or ctypes.windll.shell32.IsUserAnAdmin() or os.environ.get("GITHUB_ACTIONS")):
        raise RuntimeError("Requires the native x64 standard user on the disposable Windows console")
    state = run_ps("""
    @{hasNetworkAdapter=@(Get-NetAdapter -ErrorAction Stop).Count -gt 0;
      hypervisor=(Get-CimInstance Win32_ComputerSystem).HypervisorPresent;
      architecture=[Environment]::Is64BitProcess;
      filesystem=([IO.DriveInfo]::new([IO.Path]::GetPathRoot($env:TEMP))).DriveFormat;
      rustCompiler=[bool](Get-Command rustc -ErrorAction SilentlyContinue);
      msvcCompiler=[bool](Get-Command cl -ErrorAction SilentlyContinue);
      account=[Security.Principal.WindowsIdentity]::GetCurrent().Name} | ConvertTo-Json -Compress
    """)
    if (state["hasNetworkAdapter"] or not state["hypervisor"] or not state["architecture"]
            or state["filesystem"] != "NTFS" or state["account"].lower() != r"ifw-qa25\ifw-test"):
        raise RuntimeError(f"Unqualified guest for prototype trial: {state}")
    return {**state, "python": sys.version.split()[0], "sqlite": sqlite3.sqlite_version,
            "windows": platform.version()}


def observe_gui(program, profile):
    env = {**os.environ, "IFW_TEST_GUI": str(program), "IFW_TEST_PROFILE": str(profile)}
    return run_ps("""
    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
    $p = Start-Process -PassThru -FilePath $env:IFW_TEST_GUI -ArgumentList @('--profile',('"' + $env:IFW_TEST_PROFILE + '"'))
    try {
      $deadline=(Get-Date).AddSeconds(40)
      do {
        Start-Sleep -Milliseconds 150
        $p.Refresh()
        if ($p.HasExited) {throw "GUI exited before appearing, code $($p.ExitCode)"}
      } while (($p.MainWindowHandle -eq 0 -or $p.MainWindowTitle -ne 'Immich Folder Watch') -and (Get-Date) -lt $deadline)
      if ($p.MainWindowHandle -eq 0 -or $p.MainWindowTitle -ne 'Immich Folder Watch') {throw 'Missing ordinary editor window'}
      $hwnd=$p.MainWindowHandle
      $root=[Windows.Automation.AutomationElement]::FromHandle($hwnd)
      $rootState=$root.Current
      if ($rootState.ProcessId -ne $p.Id -or $rootState.IsOffscreen -or $rootState.BoundingRectangle.Width -le 0) {throw 'Editor window is not visible'}
      function Wait-Named([string]$name, [switch]$enabled) {
        $selector=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty, $name)
        $end=(Get-Date).AddSeconds(14)
        do {
          $candidate=$root.FindFirst([Windows.Automation.TreeScope]::Descendants,$selector)
          if ($candidate -and -not $candidate.Current.IsOffscreen -and (-not $enabled -or $candidate.Current.IsEnabled)) {return $candidate}
          Start-Sleep -Milliseconds 150
        } while ((Get-Date) -lt $end)
        throw "Missing visible editor control $name"
      }
      $controls=@()
      foreach ($name in @('Overview','Folders','Connection','Settings')) {
        $entry=Wait-Named $name
        $controls += $entry.Current.Name
      }
      if (-not $p.CloseMainWindow()) {throw 'Ordinary close request failed'}
      if (-not $p.WaitForExit(1000)) {
        $quit=Wait-Named 'Quit' -enabled
        $quit.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
      }
      if (-not $p.WaitForExit(10000)) {throw 'Ordinary Quit failed'}
      if ($p.ExitCode -ne 0) {throw "GUI exited with $($p.ExitCode)"}
      @{hwnd=$hwnd.ToInt64();pid=$p.Id;title=$rootState.Name;controls=$controls;
        width=$rootState.BoundingRectangle.Width;height=$rootState.BoundingRectangle.Height;exit=$p.ExitCode} | ConvertTo-Json -Compress
    } finally { if (-not $p.HasExited) {$p.Kill(); $p.WaitForExit(10000) | Out-Null} }
    """, env=env)


def exercise(report, inputs):
    with tempfile.TemporaryDirectory(prefix="ifw-prototype-") as temporary:
        work = Path(temporary)
        for name in (GUI, WORKER):
            if name in inputs["files"]:
                shutil.copyfile(HERE / name, work / name)
        env = {**os.environ, "TEMP": temporary, "TMP": temporary}
        errors = {}
        for script, name in [("worker_flow.py", "worker"), ("sync_flow.py", "sync")]:
            try:
                extra = ["--flat-only"] if name == "sync" and inputs.get("flatOnly") else []
                result = subprocess.run([sys.executable, "-IB", HERE / script, work / WORKER, *extra],
                                        text=True, encoding="utf-8", capture_output=True, env=env, timeout=180)
                if result.returncode:
                    raise RuntimeError(result.stderr[-5000:])
                report[name] = json.loads(result.stdout)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                errors[name] = str(exc)
        if GUI in inputs["files"]:
            try:
                if inputs.get("tray"):
                    report["gui"] = runpy.run_path(str(HERE / "windows_tray.py"))["trial"](work / GUI, work / "tray-profile")
                else:
                    report["gui"] = observe_gui(work / GUI, work / "gui-profile")
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                errors["gui"] = str(exc)
        if errors:
            report["failedSteps"] = errors
        report["sourceRevision"] = inputs["revision"]
        report["files"] = inputs["files"]


def main():
    report = {"preflight": preflight()}
    inputs = json.loads((HERE / "inputs.json").read_text(encoding="utf-8"))
    for name, expected in inputs["files"].items():
        with (HERE / name).open("rb") as stream:
            if hashlib.file_digest(stream, "sha256").hexdigest() != expected:
                raise ValueError(f"Changed guest input {name}")
    if inputs["mode"] != "preflight":
        connection = None
        if inputs.get("directProxy"):
            connection = runpy.run_path(str(HERE / "windows_system_fixture.py"))["Connection"]()
            prior = connection.settings()
        try:
            if connection:
                connection.settings([1, None, None, None])
            exercise(report, inputs)
        finally:
            if connection:
                connection.settings(prior)
                if [v or None for v in connection.settings()] != [v or None for v in prior]:
                    raise RuntimeError("Guest proxy settings did not restore")
                report["directRouteTrialRestored"] = True
    print(json.dumps(report, ensure_ascii=True))


if __name__ == "__main__":
    main()

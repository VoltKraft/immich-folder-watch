"""Run the native prototype worker journey and observe its sibling GUI on the offline QA console."""
import ctypes
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
import platform
import runpy
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import traceback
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
      $width=$rootState.BoundingRectangle.Width
      $height=$rootState.BoundingRectangle.Height
      $title=$p.MainWindowTitle
      function Wait-Named([string[]]$names, [switch]$enabled) {
        $end=(Get-Date).AddSeconds(14)
        do {
          foreach($name in $names){
            $selector=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty, $name)
            $candidate=$root.FindFirst([Windows.Automation.TreeScope]::Descendants,$selector)
            if ($candidate -and -not $candidate.Current.IsOffscreen -and (-not $enabled -or $candidate.Current.IsEnabled)) {return $candidate}
          }
          Start-Sleep -Milliseconds 150
        } while ((Get-Date) -lt $end)
        throw "Missing visible editor control $($names -join ' / ')"
      }
      $controls=@()
      foreach ($names in @(@('Overview',([char]0x00dc+'bersicht')),@('Folders','Ordner'),@('Connection','Verbindung'),@('Settings','Einstellungen'))) {
        $entry=Wait-Named $names
        $controls += $entry.Current.Name
      }
      $quit=Wait-Named @('Quit','Beenden') -enabled
      $quit.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
      if (-not $p.WaitForExit(10000)) {throw 'Ordinary Quit failed'}
      if ($p.ExitCode -ne 0) {throw "GUI exited with $($p.ExitCode)"}
      @{hwnd=$hwnd.ToInt64();pid=$p.Id;title=$title;controls=$controls;
        width=$width;height=$height;exit=$p.ExitCode} | ConvertTo-Json -Compress
    } finally { if (-not $p.HasExited) {$p.Kill(); $p.WaitForExit(10000) | Out-Null} }
    """, env=env)


def configured_pac(worker, profile):
    fixture = runpy.run_path(str(HERE / "windows_system_fixture.py"))
    settings = fixture["Connection"]()
    original = settings.settings()
    if not (original[0] & 8) or original[3]:
        raise RuntimeError("Expected the guest's default automatic discovery setting")

    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}

    def invoke(verb, payload=None):
        return subprocess.run([worker, "--profile", profile, verb], env=env, capture_output=True, text=True,
                              input=json.dumps(payload) if payload else "", timeout=40)

    with ThreadingHTTPServer(("127.0.0.1", 0), fixture["PacObserver"]) as server:
        server.requests = []
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            endpoint = f"http://127.0.0.1:{server.server_port}"
            opened = invoke("describe")
            opened.check_returncode()
            media = profile.with_name("pac-media")
            media.mkdir()
            draft = dict(json.loads(opened.stdout), serverUrl=endpoint + "/api", allowInsecureHttp=True,
                         apiKey="synthetic-windows-routing-test",
                         sources=[{"path": str(media), "mode": "uploadNew", "extensions": [".jpg"]}])
            saved = invoke("save", draft)
            saved.check_returncode()
            settings.settings([5, None, None, endpoint + "/fixture.pac"])
            checked = invoke("check")
            error = json.loads(checked.stderr)["error"]
            if checked.returncode == 0 or "HTTPS_PROXY" not in error or "automatic proxy script" not in error:
                raise RuntimeError(f"Expected an actionable PAC diagnostic, received {checked.returncode}")
        finally:
            settings.settings(original)
            server.shutdown()
            thread.join()
        current = settings.settings()
        if (any(r != ("GET", True, False) for r in server.requests)
                or [v or None for v in original] != [v or None for v in current]):
            raise RuntimeError(f"Unexpected requests {server.requests}; changed setting indices "
                               f"{[n for n,(a,b) in enumerate(zip(original,current)) if (a or None) != (b or None)]}; "
                               f"observed flags {original[0]} -> {current[0]}")
    return {"defaultAutoDetection": True, "configuredPacReported": True, "originRequests": 0,
            "credentialBearingRequests": 0, "unauthenticatedPacLookups": len(server.requests),
            "settingsRestored": True}


def exercise(report, inputs):
    with tempfile.TemporaryDirectory(prefix="ifw-prototype-") as temporary:
        work = Path(temporary)
        for name in (GUI, WORKER):
            if name in inputs["files"]:
                shutil.copyfile(HERE / name, work / name)
        env = {**os.environ, "TEMP": temporary, "TMP": temporary}
        errors = {}
        if inputs.get("systemProxy"):
            try:
                report["systemProxy"] = configured_pac(work / WORKER, work / "pac-profile")
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                errors["systemProxy"] = str(exc)
        scripts = [] if inputs.get("desktopOnly") else [("worker_flow.py", "worker"), ("sync_flow.py", "sync")]
        if inputs.get("unicodeFilters"):
            scripts.append(("unicode_filters.py", "unicodeFilters"))
        if inputs.get("overlappingUploads"):
            scripts.append(("overlapping_uploads.py", "overlappingUploads"))
        if inputs.get("overlapHistoryRevision"):
            scripts.append(("overlapping_upload_history.py", "overlappingUploadHistory"))
        if inputs.get("fileMoves"):
            scripts.append(("file_moves.py", "fileMoves"))
        if inputs.get("downloadOrder"):
            scripts.extend([("download_order.py", "downloadOrder"), ("overlap_delete.py", "overlapDelete")])
        if inputs.get("downloadRetry"):
            scripts.append(("download_retry.py", "downloadRetry"))
        if inputs.get("settingsRaces"):
            scripts.append(("settings_races.py", "settingsRaces"))
        if inputs.get("nativeWorker"):
            scripts.extend([("connection_status.py", "connectionStatus"), ("album_unassign.py", "albumUnassign"),
                            ("native_watch.py", "nativeWatch"), ("operation_progress.py", "operationProgress")])
        if inputs.get("largeFolderMoves"):
            scripts.extend([("large_folder_moves.py", "largeFolderMoves"), ("upload_new_stop.py", "uploadNewStop")])
        if inputs.get("largeAlbumUnassign"):
            scripts.append(("large_album_unassign.py", "largeAlbumUnassign"))
        if inputs.get("mixedModeDeletion") and not inputs.get("desktopOnly"):
            scripts.append(("mixed_mode_delete.py", "mixedModeDeletion"))
        if inputs.get("duplicateNames") and not inputs.get("desktopOnly"):
            scripts.append(("duplicate_names.py", "duplicateNames"))
            if inputs["duplicateNames"] == "select":
                scripts.append(("duplicate_names_membership.py", "duplicateNamesMembership"))
        if inputs.get("duplicateAlbumTitles") and not inputs.get("desktopOnly"):
            scripts.append(("duplicate_album_titles.py", "duplicateAlbumTitles"))
            if inputs["duplicateAlbumTitles"] == "isolate":
                scripts.append(("album_title_ownership.py", "albumTitleOwnership"))
        if inputs.get("largeFolderDeletion"):
            directory = work / "name-observation"
            directory.mkdir()
            report["ntfsDeleteNames"] = runpy.run_path(str(HERE / "windows_delete_name.py"))["observe"](directory)
            scripts.extend([("large_folder_deletion.py", "largeFolderDeletion"),
                            ("large_folder_deletion.py", "largeFolderMoveThenUnlink"),
                            ("large_folder_deletion.py", "largeFolderReplacement"),
                            ("large_folder_deletion.py", "largeFolderChangedOriginal")])
            if inputs["largeFolderDeletion"] == "trash":
                scripts.extend([("large_folder_deletion.py", "largeFolderSettledMoveThenUnlink"),
                                ("large_folder_deletion.py", "largeFolderCancelableDisposition"),
                                ("large_folder_deletion.py", "primaryCancelableDisposition")])
        if inputs.get("watchTiming"):
            scripts.extend([("remote_poll.py", "remotePoll"),
                            ("upload_new_final_inventory.py", "uploadNewFinalInventory")])
        if inputs.get("inspectLegacy"):
            scripts.append(("inspect_legacy.py", "inspectLegacy"))
        for script, name in scripts:
            try:
                extra = ["--flat-only"] if name == "sync" and inputs.get("flatOnly") else []
                if name == "unicodeFilters" and inputs["unicodeFilters"] == "old":
                    extra = ["--expect-old-mismatch"]
                if name == "overlappingUploads" and inputs["overlappingUploads"] == "old":
                    extra = ["--old"]
                if name == "downloadRetry" and inputs["downloadRetry"] == "old":
                    extra = ["--old"]
                if name == "largeFolderMoves":
                    extra = ["--guards"]
                if name == "largeAlbumUnassign" and inputs["largeAlbumUnassign"] == "preserve":
                    extra = ["--expect-tail-preserved"]
                if name == "mixedModeDeletion" and inputs["mixedModeDeletion"] == "preserve":
                    extra = ["--expect-retained"]
                if name == "duplicateNames" and inputs["duplicateNames"] == "refuse":
                    extra = ["--expect-refusal"]
                if name == "duplicateAlbumTitles" and inputs["duplicateAlbumTitles"] == "block":
                    extra = ["--expect-source-refusal"]
                if name == "largeFolderMoveThenUnlink":
                    extra = ["--move-unlink-guard"]
                if name == "largeFolderSettledMoveThenUnlink":
                    extra = ["--move-unlink-guard", "--settle-before-move"]
                if name == "largeFolderReplacement":
                    extra = ["--replacement-guard"]
                if name == "largeFolderChangedOriginal":
                    extra = ["--restored-content-guard"]
                if name in ("largeFolderCancelableDisposition", "primaryCancelableDisposition"):
                    extra = ["--windows-cancel-disposition-guard"]
                    if name == "primaryCancelableDisposition":
                        extra.append("--primary-target")
                if script == "large_folder_deletion.py" and inputs["largeFolderDeletion"] == "preserve":
                    extra.append("--expect-preserved")
                workers = [HERE / "previous" / WORKER, work / WORKER] if name == "overlappingUploadHistory" else [work / WORKER]
                result = subprocess.run([sys.executable, "-X", "utf8", "-IB", HERE / script, *workers, *extra],
                                        text=True, encoding="utf-8", errors="backslashreplace", capture_output=True, env=env,
                                        timeout=480 if script.startswith("large_") or name in ("mixedModeDeletion", "duplicateNames") else 180)
                if result.returncode:
                    if script in ("large_folder_deletion.py", "large_album_unassign.py", "mixed_mode_delete.py", "duplicate_names.py", "duplicate_album_titles.py", "unicode_filters.py") and result.stdout.lstrip().startswith("{"):
                        report[name] = json.loads(result.stdout)
                    diagnostic = result.stderr.strip() or result.stdout.strip()
                    raise RuntimeError(diagnostic[-5000:] or f"{script} exited with status {result.returncode}")
                report[name] = json.loads(result.stdout)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                errors[name] = str(exc)
        if inputs.get("duplicateNames"):
            names = runpy.run_path(str(HERE / "windows_duplicate_names.py"))
            try:
                report["caseVariantNames"] = names["case_variants"](work / WORKER, work / "case-variants", inputs["duplicateNames"])
            except (AssertionError, OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                errors["caseVariantNames"] = traceback.format_exc()
        if GUI in inputs["files"]:
            if inputs.get("overlappingUploads"):
                try:
                    observe = runpy.run_path(str(HERE / "windows_overlapping_uploads.py"))["desktop"]
                    report["overlappingUploadsDesktop"] = observe(work / GUI, work / WORKER, work / "desktop-overlap", inputs["overlappingUploads"])
                except (AssertionError, OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                    errors["overlappingUploadsDesktop"] = traceback.format_exc()
            if inputs.get("sourceAlbum"):
                try:
                    observe = runpy.run_path(str(HERE / "windows_source_album.py"))["desktop"]
                    report["sourceAlbumDesktop"] = observe(work / GUI, work / WORKER, work / "desktop-source-album", inputs["sourceAlbum"])
                except (AssertionError, OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                    errors["sourceAlbumDesktop"] = traceback.format_exc()
            if inputs.get("filterEntry"):
                try:
                    observe = runpy.run_path(str(HERE / "windows_filter_entry.py"))["desktop"]
                    report["filterEntryDesktop"] = observe(work / GUI, work / WORKER, work / "desktop-filter-entry", inputs["filterEntry"])
                except (AssertionError, OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                    errors["filterEntryDesktop"] = traceback.format_exc()
            if inputs.get("folderDefault"):
                try:
                    observe = runpy.run_path(str(HERE / "windows_folder_default.py"))["desktop"]
                    report["folderDefaultDesktop"] = observe(work / GUI, work / WORKER, work / "desktop-folders", inputs["folderDefault"])
                except (AssertionError, OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                    errors["folderDefaultDesktop"] = traceback.format_exc()
            if inputs.get("fileError"):
                try:
                    observe = runpy.run_path(str(HERE / "windows_file_error.py"))["desktop"]
                    report["fileErrorDesktop"] = observe(work / GUI, work / WORKER, work / "desktop-error")
                except (AssertionError, OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                    errors["fileErrorDesktop"] = traceback.format_exc()
            if inputs.get("duplicateAlbumTitles"):
                try:
                    observe = runpy.run_path(str(HERE / "windows_album_titles.py"))["desktop"]
                    report["albumTitlesDesktop"] = observe(work / GUI, work / WORKER, work / "desktop-albums",
                                                           inputs["duplicateAlbumTitles"])
                except (AssertionError, OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                    errors["albumTitlesDesktop"] = traceback.format_exc()
            if inputs.get("duplicateNames"):
                try:
                    report["duplicateNamesDesktop"] = names["desktop"](work / GUI, work / WORKER, work / "desktop-names", inputs["duplicateNames"])
                except (AssertionError, OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                    errors["duplicateNamesDesktop"] = traceback.format_exc()
            if inputs.get("mixedModeDeletion"):
                mixed = runpy.run_path(str(HERE / "windows_mixed_mode.py"))
                try:
                    report["mixedModeDesktop"] = mixed["trial"](work / GUI, work / WORKER, work / "desktop-mixed",
                                                               inputs["mixedModeDeletion"])
                except (AssertionError, OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                    errors["mixedModeDesktop"] = traceback.format_exc()
                try:
                    report["mixedModeNtfsAliases"] = mixed["ntfs_aliases"](work / WORKER, work / "ntfs-aliases",
                                                                          inputs["mixedModeDeletion"])
                except (AssertionError, OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                    errors["mixedModeNtfsAliases"] = traceback.format_exc()
            if inputs.get("largeAlbumUnassign"):
                try:
                    report["largeAlbumUnassignDesktop"] = runpy.run_path(str(HERE / "windows_large_deletion.py"))["trial"](
                        work / GUI, work / WORKER, work / "desktop-unassign", inputs["largeAlbumUnassign"],
                        album_unassigned=True)
                except (AssertionError, OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                    errors["largeAlbumUnassignDesktop"] = traceback.format_exc()
            if inputs.get("largeFolderDeletion"):
                try:
                    report["largeFolderDesktop"] = runpy.run_path(str(HERE / "windows_large_deletion.py"))["trial"](
                        work / GUI, work / WORKER, work / "desktop-album", inputs["largeFolderDeletion"])
                except (AssertionError, OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                    errors["largeFolderDesktop"] = repr(exc)
            if inputs.get("liveApply"):
                try:
                    report["liveApply"] = runpy.run_path(str(HERE / "windows_live_apply.py"))["trial"](
                        work / GUI, work / WORKER, work / "watch-edits", inputs.get("connectionTools", False))
                except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                    errors["liveApply"] = str(exc)
            if inputs.get("tray") and not inputs.get("menuOnly"):
                try:
                    report["editor"] = runpy.run_path(str(HERE / "windows_editor.py"))["trial"](
                        work / GUI, work / WORKER, work / "editor-profile", inputs.get("desktopServices", False))
                    if report["editor"]["quitExit"] != 0:
                        errors["editorQuit"] = "Ordinary editor Quit did not exit in time"
                except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
                    errors["editor"] = str(exc)
            try:
                if inputs.get("tray"):
                    report["gui"] = runpy.run_path(str(HERE / "windows_tray.py"))["trial"](
                        work / GUI, work / "tray-profile", inputs.get("connectionTools", False))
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

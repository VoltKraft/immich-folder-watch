"""Compare a real Windows upload error in the overview and the saved activity log."""
import hashlib
import json
import os
from pathlib import Path
import runpy
import subprocess
import threading
import time
from http.server import ThreadingHTTPServer

HERE = Path(__file__).resolve().parent


def desktop(gui, worker, area):
    gui, worker = Path(gui).resolve(strict=True), Path(worker).resolve(strict=True)
    if worker != gui.with_name("immich-folder-watch-worker.exe"):
        raise ValueError("Select the paired Windows desktop and worker")
    profile = area / "profile"
    folder = area / "doc" / "4f9a2c01" / "Sommer 2026"
    folder.mkdir(parents=True)
    photo = folder / "Café am See.jpg"
    fixture = runpy.run_path(str(HERE / "worker_flow.py"))
    photo.write_bytes(fixture["PHOTO"])
    original_id = photo.stat().st_ino
    observed = area / "observed-upload"

    def invoke(verb, draft=None):
        response = subprocess.run([worker, "--profile", profile, verb], input=json.dumps(draft) if draft else "",
                                  capture_output=True, encoding="utf-8", check=True, timeout=30)
        return json.loads(response.stdout)

    class RejectedUpload(fixture["Peer"]):
        def respond(self, code, data):
            if self.command == "POST" and self.path == "/api/assets" and code == 201:
                deadline = time.monotonic() + 40
                while not observed.is_file() and time.monotonic() < deadline:
                    time.sleep(.05)
                return super().respond(403, {})
            return super().respond(code, data)

    controls = (HERE / "launch_controls.ps1").read_text(encoding="ascii")
    script = runpy.run_path(str(HERE / "windows_editor.py"))["EDITOR_INPUT"] + controls + r"""
$gui=$env:IFW_TEST_GUI
$mode='Windows file error'
$app=Start-Editor $env:IFW_TEST_PROFILE
try {
    $null=Wait-Label $app @('Uploading') -Exact
    $operation=Wait-Label $app @([IO.Path]::GetFileName($env:IFW_TEST_PHOTO),$env:IFW_TEST_PHOTO) -Exact
    $displayed=$operation.Current.Name
    [IO.File]::WriteAllText($env:IFW_TEST_OBSERVED,'upload')
    $header=Wait-Label $app @('Sync error') -Exact
    $summary=Wait-Label $app @('Last scan') -Exact
    $root=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
    $labels=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
    $errors=@(foreach($label in $labels){
        $s=$label.Current
        $rect=$s.BoundingRectangle
        if($s.ProcessId -eq $app.Id -and -not $s.IsOffscreen -and $s.Name -and
           $s.Name.StartsWith($env:IFW_TEST_PHOTO+': ',[StringComparison]::Ordinal) -and
           $rect.Top -ge $header.Current.BoundingRectangle.Bottom -and $rect.Bottom -le $summary.Current.BoundingRectangle.Top){
            $s.Name
        }
    })
    if($errors.Count -ne 1){throw 'Expected one native file error between Sync error and Last scan'}
    Quit-Editor $app
    @{editorPid=$app.Id; activeFile=$displayed; overviewError=$errors[0]; normalQuit=$true} | ConvertTo-Json -Compress
} finally {
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit(8000)|Out-Null}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}
"""
    env = dict(os.environ, IFW_TEST_GUI=str(gui), IFW_TEST_PROFILE=str(profile), IFW_TEST_PHOTO=str(photo),
               IFW_TEST_OBSERVED=str(observed))
    with ThreadingHTTPServer(("127.0.0.1", 0), RejectedUpload) as peer:
        peer.uploads, peer.rejected_key_requests = [], 0
        server = threading.Thread(target=peer.serve_forever, daemon=True)
        server.start()
        try:
            draft = invoke("describe")
            draft.update(serverUrl=f"http://127.0.0.1:{peer.server_port}/api", allowInsecureHttp=True,
                         apiKey=fixture["KEY"], batchIntervalSeconds=30, maxBatchSize=1,
                         sources=[{"path": str(folder), "mode": "uploadAll", "extensions": [".jpg"]}])
            draft["localization"]["language"] = "en"
            invoke("save", draft)
            config = profile / "active" / "config.yaml"
            original_config = config.read_bytes()
            visible = runpy.run_path(str(HERE / "windows_guest.py"))["run_ps"](script, env=env)
        finally:
            observed.touch(exist_ok=True)
            peer.shutdown()
            server.join()
        assert peer.uploads and all(body == fixture["PHOTO"] for body in peer.uploads)
    error = visible["overviewError"]
    assert visible["activeFile"] == photo.name, visible["activeFile"]
    assert error.startswith(str(photo) + ": ") and "403" in error and fixture["KEY"] not in error
    saved = invoke("describe")
    assert saved["sources"][0]["path"] == str(folder) and config.read_bytes() == original_config
    records = [line for line in saved["activity"] if line.endswith("[Error] Worker: " + error)]
    assert records and any(records[-1] in p.read_text(encoding="utf-8").splitlines()
                           for p in (profile / "active" / "activity").glob("immich-folder-watch-*.log"))
    assert photo.stat().st_ino == original_id and photo.read_bytes() == fixture["PHOTO"]
    return dict(visible, savedFolder=saved["sources"][0]["path"], savedActivity=records[-1],
                nativeFile=str(photo), fileId=original_id, rejectedUploads=len(peer.uploads),
                savedConfigSha256=hashlib.sha256(original_config).hexdigest(),
                originalSha256=hashlib.sha256(photo.read_bytes()).hexdigest())

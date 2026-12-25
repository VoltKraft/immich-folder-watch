"""Observe foreground watch startup, rejected live edits and uploads from a newly applied source."""
import argparse
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent


def delayed_inspection(request, accepted_key, receipts, respond):
    """Keep the original draft's ping open until the native editor changes its key."""
    request.server.delayed_requests.append([request.command, request.path])
    if request.path == "/api/server/ping" and not (receipts / "inspection-started").exists():
        (receipts / "inspection-started").touch()
        deadline = time.monotonic() + 25
        while not (receipts / "release-inspection").exists():
            if time.monotonic() >= deadline:
                return request.respond(503, {})
            time.sleep(0.05)
    request.headers.replace_header("x-api-key", accepted_key)
    return respond()


def trial(gui, worker, profile, connection_tools=False):
    gui, worker = Path(gui).resolve(strict=True), Path(worker).resolve(strict=True)
    if gui.name != "immich-folder-watch.exe" or worker != gui.with_name("immich-folder-watch-worker.exe"):
        raise ValueError("Select the ordinary Windows desktop and its adjacent worker executable")
    editor = runpy.run_path(str(HERE / "windows_editor.py"))
    script = editor["EDITOR_HOST"] + (HERE / "windows_live_apply.ps1").read_text(encoding="utf-8")
    host = runpy.run_path(str(HERE / "windows_guest.py"))
    host["preflight"]()
    fixture = runpy.run_path(str(HERE / "worker_flow.py"))
    old, added, receipts = (profile.with_name(name) for name in ("known-source", "added-source", "peer-receipts"))
    for directory in (old, added, receipts):
        directory.mkdir()
    expected = [b"automatic-start", b"restored-settings", b"new-source-data", b"foreground-reopen"]
    delayed_key = "delayed-private-draft"

    class Uploads(list):
        def append(self, body):
            super().append(body)
            if body in expected:
                ack = receipts / body.decode("ascii")
                tmp = ack.with_suffix(".tmp")
                tmp.write_bytes(body)
                tmp.replace(ack)

    class LivePeer(fixture["Peer"]):
        def dispatch(self):
            key = self.headers.get("x-api-key")
            if key == delayed_key:
                return delayed_inspection(self, fixture["KEY"], receipts, super().request)
            elif key == "valid-during-initial-check-only":
                if self.path == "/api/server/ping":
                    self.server.transient += 1
                    if self.server.transient == 2:
                        (receipts / "second-check").write_text("2")
                if self.server.transient == 1:
                    self.headers.replace_header("x-api-key", fixture["KEY"])
            elif key == fixture["INVALID_KEY"] and (receipts / "release-inspection").exists():
                (receipts / "checked-later-draft").touch()
            return super().request()

        do_GET = do_POST = do_PATCH = do_PUT = do_DELETE = dispatch

    def invoke(action, draft=None):
        cmd = [worker, "--profile", profile, action]
        result = subprocess.run(cmd, input=json.dumps(draft) if draft is not None else "", capture_output=True,
                                text=True, encoding="utf8", check=True, timeout=30)
        return json.loads(result.stdout)

    with ThreadingHTTPServer(("127.0.0.1", 0), LivePeer) as peer:
        peer.uploads, peer.rejected_key_requests, peer.transient = Uploads(), 0, 0
        peer.delayed_requests = []
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            api = f"http://127.0.0.1:{peer.server_port}/api"
            original = invoke("describe")
            configured = dict(original, serverUrl=api, apiKey=fixture["KEY"], allowInsecureHttp=True,
                              localization=dict(original["localization"], language="en"),
                              sources=[{"path": str(old), "mode": "uploadNew", "extensions": [".jpg"]}])
            logs = profile.with_name("selected-logs")
            if connection_tools:
                logs.mkdir()
                configured["logging"] = dict(original["logging"], target="file", logDirectory=str(logs))
            saved = invoke("save", configured)
            initial_digest = hashlib.sha256((profile / "active/config.yaml").read_bytes()).hexdigest()
            env = {**os.environ, "IFW_EDITOR_EXE": str(gui), "IFW_LIVE_REOPEN": "no",
                "IFW_EDITOR_PROFILE": str(profile), "IFW_EDITOR_BAD": fixture["INVALID_KEY"],
                "IFW_EDITOR_GOOD": fixture["KEY"], "IFW_EDITOR_PRIOR": initial_digest,
                "IFW_DELAYED_KEY": delayed_key,
                "IFW_OLD_FOLDER": str(old), "IFW_NEW_FOLDER": str(added), "IFW_RECEIPTS": str(receipts),
                "IFW_CONNECTION_TOOLS": "yes" if connection_tools else "no", "IFW_LOG_DIRECTORY": str(logs)}
            result = host["run_ps"](script, env=env, timeout=210)
            if connection_tools and (["GET", "/api/server/ping"] not in peer.delayed_requests
                                     or ["POST", "/api/assets"] not in peer.delayed_requests):
                raise RuntimeError("The delayed edited draft did not reach the permission probe")
            reopened = invoke("describe")
            second_start = host["run_ps"](script, env={**env, "IFW_LIVE_REOPEN": "yes"}, timeout=100)
            if not (peer.uploads == expected and peer.transient == 2 and peer.rejected_key_requests
                    and reopened["revision"] != saved["revision"] and invoke("check")["ok"]
                    and [Path(item["path"]) for item in reopened["sources"]] == [old, added]
                    and all(item["albumName"] == "" for item in reopened["sources"])):
                raise RuntimeError("Receiver or reopened profile differs from the observed Windows source settings")
            return {**result, "secondStart": second_start, "reopenedSources": len(reopened["sources"]), "peerRefusedKey": True,
                    "reopenedAlbums": [item["albumName"] for item in reopened["sources"]],
                    "checkedTwice": True, "delayedRequests": peer.delayed_requests,
                    "multipartSha256": [hashlib.sha256(payload).hexdigest() for payload in peer.uploads]}
        finally:
            peer.shutdown()
            thread.join()



if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desktop", type=Path)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--connection-tools", action="store_true", help="Check edited permissions and the selected log directory with the connection-status watcher")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as directory:
        report = trial(args.desktop.resolve(strict=True), args.worker.resolve(strict=True), Path(directory) / "profile",
                       args.connection_tools)
    print(json.dumps(report, indent=2))

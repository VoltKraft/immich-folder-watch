"""Reorder uploadNew extensions in the open Windows editor and reopen its saved transfers."""
import argparse
from contextlib import closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import sqlite3
import tempfile
import threading

HERE = Path(__file__).resolve().parent
QA = HERE if (HERE / "worker_flow.py").exists() else HERE.parents[1]
guest = runpy.run_path(str(QA / "windows_guest.py"))
stop = runpy.run_path(str(QA / "upload_new_stop.py"))
editor = runpy.run_path(str(QA / "windows_editor.py"))


def trial(gui, worker, area, old):
    profile, folder = area / "profile", area / "camera inbox"
    folder.mkdir()
    (folder / "baseline.jpg").write_bytes(b"baseline")
    key = stop["flow"]["KEY"]
    def invoke(verb, draft=None):
        import subprocess
        run = subprocess.run([worker, "--profile", profile, verb], input=json.dumps(draft) if draft else "",
                             check=True, capture_output=True, timeout=30, encoding="utf-8")
        return json.loads(run.stdout)

    def mappings():
        uri = (profile / "active/sync-state.db").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            return dict(db.execute("SELECT relative_path,asset_id FROM sync_entries"))

    class Peer(stop["UploadPeer"]):
        def do_POST(self):
            before = len(self.server.receipts)
            super().do_POST()
            for status, body in self.server.receipts[before:]:
                if body in (b"queued", b"later"):
                    (area / f"{body.decode()}-{status}").touch()

    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer:
        peer.receipts, peer.reject = [], threading.Event()
        peer.reject.set()
        serving = threading.Thread(target=peer.serve_forever, daemon=True)
        serving.start()
        try:
            settings = invoke("describe")
            settings.update(apiKey=key, serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                            allowInsecureHttp=True, batchIntervalSeconds=1, maxAttempts=1,
                            sources=[dict(path=str(folder), albumName="", mode="uploadNew", extensions=[".png", ".jpg"])])
            settings["localization"]["language"] = "en"
            assert invoke("save", settings)["sources"][0]["extensions"] == [".png", ".jpg"]
            env = dict(os.environ, IFW_EDITOR_EXE=str(gui), IFW_EDITOR_PROFILE=str(profile),
                       IFW_TEST_FOLDER=str(folder), IFW_PENDING_AREA=str(area),
                       IFW_PENDING_CONTROL="old" if old else "fixed")
            driver = (editor["EDITOR_HOST"] + (HERE / "launch_controls.ps1").read_text(encoding="ascii")
                      + (HERE / "pending_filters.ps1").read_text(encoding="ascii"))
            # The peer changes its response only after the open editor has stopped
            # the original watcher and confirmed publication of the edited filter.
            class Gate:
                def is_set(self):
                    return not (area / "applied").exists()
            peer.reject = Gate()
            first = guest["run_ps"](driver, env={**env, "IFW_PENDING_PHASE": "edit"}, timeout=145)
            saved, = invoke("describe")["sources"]
            assert saved["extensions"] == [".jpg", ".png"] and saved["mode"] == "uploadNew", saved
            queued = folder / "queue.png"
            original_id = queued.stat().st_ino
            expected = {"later.jpg": b"later"}
            if not old:
                expected["queue.png"] = b"queued"
            wanted = {name: hashlib.sha256(body).hexdigest() for name, body in expected.items()}
            assert mappings() == wanted, (mappings(), wanted)
            expected_bodies = ([b"queued"] if not old else []) + [b"later"]
            receipts = list(peer.receipts)
            assert receipts == [(503, b"queued"), *((201, body) for body in expected_bodies)], receipts
            again = guest["run_ps"](driver, env={**env, "IFW_PENDING_PHASE": "reopen"}, timeout=75)
            assert peer.receipts == receipts and mappings() == wanted
            assert queued.stat().st_ino == original_id and queued.read_bytes() == b"queued"
            assert (folder / "offline.jpg").read_bytes() == b"offline" and (folder / "baseline.jpg").read_bytes() == b"baseline"
            return {"ordinaryEditor": first, "reopenedEditor": again, "savedOrder": saved["extensions"],
                    "serverReceipts": [[status, body.decode()] for status, body in receipts], "mappings": wanted,
                    "queuedFileId": original_id, "queuedPhotoRecovered": "queue.png" in wanted,
                    "executableSha256": {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (gui, worker)}}
        finally:
            peer.shutdown()
            serving.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("desktop", type=Path)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--expect-old-loss", action="store_true")
    args = parser.parse_args()
    host = guest["preflight"]()
    with tempfile.TemporaryDirectory(prefix="ifw-pending-editor-") as work:
        result = trial(args.desktop.resolve(strict=True), args.worker.resolve(strict=True), Path(work), args.expect_old_loss)
    print(json.dumps({"preflight": host, **result}, indent=2))

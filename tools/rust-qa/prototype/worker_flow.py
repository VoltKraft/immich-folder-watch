"""Exercise the ordinary worker process against an ephemeral private HTTP peer."""
import argparse
import email
import json
import os
import queue
import sqlite3
import subprocess
import tempfile
import threading
import time
from contextlib import closing
from email import policy
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


KEY = "synthetic-prototype-test-key"
INVALID_KEY = "synthetic-rejected-draft"
PHOTO = b"\xff\xd8synthetic prototype photo\xff\xd9"


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def respond(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def request(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.headers.get("x-api-key") != KEY and self.path != "/api/server/ping":
            if self.headers.get("x-api-key") == INVALID_KEY:
                self.server.rejected_key_requests += 1
            return self.respond(401, {})
        if self.command == "POST" and self.path == "/api/assets":
            message = email.message_from_bytes(
                b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + body,
                policy=policy.default,
            )
            parts = dict((p.get_param("name", header="content-disposition"), p)
                         for p in message.iter_parts())
            if "assetData" in parts:
                self.server.uploads.append(parts["assetData"].get_payload(decode=True))
                return self.respond(201, {"id": "synthetic-photo-id"})
            return self.respond(400, {})
        if self.path == "/api/albums" and self.command == "GET":
            return self.respond(200, [])
        return self.respond(200, {"res": "pong"})

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = request


def trial(worker, folder, peer):
    profile, media = folder / "profile", folder / "media"
    media.mkdir()
    argv = [str(worker), "--profile", str(profile)]
    environment = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    environment["NO_PROXY"] = "127.0.0.1"

    def call(action, payload=None, *, ok=True):
        completed = subprocess.run([*argv, action], text=True, capture_output=True,
                                   input=json.dumps(payload) if payload is not None else "", env=environment, timeout=40)
        assert all(key not in completed.stdout + completed.stderr for key in (KEY, INVALID_KEY))
        assert (completed.returncode == 0) == ok, (action, completed.stderr, completed.stdout)
        return json.loads(completed.stdout if ok else completed.stderr)

    original = call("describe")
    draft = dict(original, serverUrl=f"http://127.0.0.1:{peer.server_port}/api", allowInsecureHttp=True,
                 apiKey=KEY, batchIntervalSeconds=1,
                 sources=[{"path": str(media), "mode": "uploadNew", "extensions": [".jpg"]}])
    saved = call("save", draft)
    assert saved["revision"] != original["revision"] and saved["hasApiKey"]
    assert call("describe") == saved
    assert "reload" in call("save", draft, ok=False)["error"]
    extended = {}
    if "activity" in original:
        configuration = profile / "active/config.yaml"
        prior = configuration.read_bytes()
        rejected = call("apply", dict(saved, apiKey=INVALID_KEY, maxBatchSize=11), ok=False)
        assert peer.rejected_key_requests > 0 and "preserved" in rejected["error"]
        assert configuration.read_bytes() == prior and call("describe")["revision"] == saved["revision"]
        extended["rejectedApplyPreservedYaml"] = True
    result = call("check")
    assert result["ok"] and len(result["permissions"]) == 10
    watch = subprocess.Popen([*argv, "watch"], env=environment, stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    reports = queue.Queue()

    def read():
        for line in watch.stdout:
            reports.put(json.loads(line))
        reports.put(None)

    threading.Thread(target=read, daemon=True).start()

    def next_report():
        report = reports.get(timeout=15)
        if report is None:
            raise AssertionError(watch.stderr.read())
        assert report["failed"] == 0, report
        return report

    try:
        next_report()  # uploadNew has taken its initial inventory.
        call("save", dict(saved, apiKey="", maxBatchSize=9), ok=False)
        (media / "sample.jpg").write_bytes(PHOTO)
        deadline = time.monotonic() + 25
        while not next_report()["uploaded"]:
            assert time.monotonic() < deadline, "upload did not finish"
        watch.stdin.write("stop\n")
        watch.stdin.flush()
        assert watch.wait(timeout=15) == 0, watch.stderr.read()
    finally:
        if watch.poll() is None:
            watch.kill()
            watch.wait()
    assert peer.uploads == [PHOTO]
    after_exit = call("describe")
    assert after_exit["sources"][0]["path"] == str(media)
    assert after_exit["lastSuccessfulSync"]
    # uploadAll reconsiders existing files after restart. The database receipt must suppress a second POST.
    changed = dict(saved, apiKey="", sources=[dict(saved["sources"][0], mode="uploadAll")])
    reopened = call("save", changed)
    assert reopened["hasApiKey"]
    after = call("scan")
    assert after["unchanged"] == 1 and after["uploaded"] == 0 and after["lastSuccessfulSync"]
    assert after_exit["lastSuccessfulSync"] == after["lastSuccessfulSync"]
    assert peer.uploads == [PHOTO]
    if "activity" in original:
        logs = call("describe")["activity"]
        entries = "\n".join(logs)
        assert all(msg in entries for msg in ("Settings saved.", "Connection check passed.",
                   "Folder monitoring started.", "Folder monitoring stopped.", "Scan finished. Uploaded 1"))
        assert all(value not in entries for value in (KEY, INVALID_KEY, "sample.jpg", str(media)))
        extended["persistedActivityLines"] = len(logs)
    with closing(sqlite3.connect(profile / "active/sync-state.db")) as db:
        assert db.execute("select relative_path,asset_id,file_size from sync_entries").fetchall() == [
            ("sample.jpg", "synthetic-photo-id", len(PHOTO))
        ]
    return {"accessPermissions": len(result["permissions"]), "uploadsObserved": len(peer.uploads),
            "originalBytesMatched": True, "restart": after, "staleSaveRejected": True,
            "competingWriterRejected": True, **extended}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer, tempfile.TemporaryDirectory() as temp:
        peer.uploads = []
        peer.rejected_key_requests = 0
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            print(json.dumps(trial(args.worker.resolve(), Path(temp), peer), indent=2))
        finally:
            peer.shutdown()
            thread.join()


if __name__ == "__main__":
    main()

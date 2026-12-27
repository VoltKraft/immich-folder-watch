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
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/octet-stream" if isinstance(data, bytes) else "application/json")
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
                return self.accept_original(parts["assetData"].get_payload(decode=True))
            return self.respond(400, {})
        if self.command == "GET" and self.path.startswith("/api/assets/synthetic-photo-id"):
            if self.path == "/api/assets/synthetic-photo-id/original" and self.server.uploads:
                return self.respond(*getattr(self.server, "inbox_original", (200, self.server.uploads[-1])))
            if self.path == "/api/assets/synthetic-photo-id":
                return self.respond(*getattr(self.server, "inbox_detail", (200, {"id": "synthetic-photo-id", "isTrashed": False})))
        if self.path == "/api/albums" and self.command == "GET":
            return self.respond(200, [])
        return self.respond(200, {"res": "pong"})

    def accept_original(self, original):
        self.server.uploads.append(original)
        return self.respond(201, getattr(self.server, "upload_receipt", {"id": "synthetic-photo-id"}))

    do_GET = do_POST = do_PUT = do_DELETE = do_PATCH = request


def trial(worker, folder, peer):
    profile, media = folder / "Média #100% profile", folder / "media"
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
    extended = {}
    if "inspect-connection" in subprocess.check_output([worker, "--help"], text=True, env=environment):
        empty_config = (profile / "active/config.yaml").read_bytes()
        first_check = call("inspect-connection", dict(draft, sources=[]))
        assert first_check["ok"] and len(first_check["permissions"]) == 10
        assert (profile / "active/config.yaml").read_bytes() == empty_config and not call("describe")["hasApiKey"]
        extended["verifiedBeforeSelectingFolder"] = True
    saved = call("save", draft)
    assert saved["revision"] != original["revision"] and saved["hasApiKey"]
    assert call("describe") == saved
    assert "reload" in call("save", draft, ok=False)["error"]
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
    # The shipping .NET store leaves a WAL-format main database after its
    # last ordinary connection closes. Inspecting the clock must not create
    # companions before the next worker seals the original state.
    database = profile / "active/sync-state.db"
    with closing(sqlite3.connect(database)) as db:
        assert db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
    with database.open("rb") as source:
        assert source.read(20)[18:20] == b"\x02\x02"
    companions = [database.with_name(database.name + suffix) for suffix in ("-wal", "-shm")]
    assert all(not path.exists() for path in companions)
    assert call("describe")["lastSuccessfulSync"] == after_exit["lastSuccessfulSync"]
    assert all(not path.exists() for path in companions)
    after = call("scan")
    assert after["unchanged"] == 1 and after["uploaded"] == 0 and after["lastSuccessfulSync"]
    assert after_exit["lastSuccessfulSync"] == after["lastSuccessfulSync"]
    assert peer.uploads == [PHOTO]
    with closing(sqlite3.connect(database)) as reader:
        reader.execute("BEGIN")
        assert reader.execute("SELECT count(*) FROM sync_entries").fetchone() == (1,)
        assert all(path.is_file() for path in companions)
        assert call("describe")["lastSuccessfulSync"] == after_exit["lastSuccessfulSync"]
    extended["walRestart"] = {"stoppedClockReadKeptSidecarsAbsent": True,
                              "activeWalClockMatched": True, "duplicateUploads": 0}
    if "activity" in original:
        logs = call("describe")["activity"]
        entries = "\n".join(logs)
        assert all(msg in entries for msg in ("Settings saved.", "Connection check passed.",
                   "Folder monitoring started.", "Folder monitoring stopped.", "Scan finished. Uploaded 1"))
        assert all(key not in entries for key in (KEY, INVALID_KEY))
        photo = media / "sample.jpg"
        uploaded = f" [Information] Worker: Upload succeeded for {photo} (Album: , AssetId: synthetic-photo-id)."
        assert sum(line.endswith(uploaded) for line in logs) == 1
        other_activity = "\n".join(line.removesuffix(uploaded) for line in logs)
        assert all(value not in other_activity for value in (photo.name, str(media)))
        extended["persistedActivityLines"] = len(logs)
        selected = folder / "selected log folder" / "daily"
        call("save", dict(reopened, logging=dict(reopened["logging"], target="file", logDirectory=str(selected))))
        assert call("check")["ok"]
        log, = selected.glob("immich-folder-watch-*.log")
        output = log.read_text(encoding="utf-8")
        assert "Settings saved." in output and "Connection check passed." in output
        assert all(value not in output for value in (KEY, INVALID_KEY, str(media)))
        log.write_text("Unrelated test file\n", encoding="utf-8")
        assert call("check")["ok"] and log.read_text(encoding="utf-8") == "Unrelated test file\n"
        assert "Configured log directory unavailable" in call("describe")["activity"][-1]
        extended["configuredFileLogAndFallback"] = True
    with closing(sqlite3.connect(profile / "active/sync-state.db")) as db:
        assert db.execute("select relative_path,asset_id,file_size from sync_entries").fetchall() == [
            ("sample.jpg", "synthetic-photo-id", len(PHOTO))
        ]
    return {"accessPermissions": len(result["permissions"]), "uploadsObserved": len(peer.uploads),
            "originalBytesMatched": True, "restart": after, "staleSaveRejected": True,
            "competingWriterRejected": True, **extended}


def inbox_trial(worker, folder, peer):
    """Reopen a verified mapping with a different file of the same size and mtime."""
    folder.mkdir()
    profile, media = folder / "profile", folder / "input"
    media.mkdir()
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"

    def run(verb, draft=None, *, success=True):
        proc = subprocess.run([worker, "--profile", profile, verb], text=True, env=env,
                              input="" if draft is None else json.dumps(draft),
                              capture_output=True, timeout=20)
        assert KEY not in proc.stdout + proc.stderr
        assert (proc.returncode == 0) == success, (verb, proc.stdout, proc.stderr)
        return json.loads(proc.stdout)

    source = {"path": str(media), "mode": "uploadAll", "extensions": [".jpg"]}
    run("save", dict(run("describe"), sources=[source], apiKey=KEY, allowInsecureHttp=True,
                     serverUrl=f"http://127.0.0.1:{peer.server_port}/api"))
    picture = media / "inbox.jpg"
    picture.write_bytes(b"first inbox file")
    before = len(peer.uploads)
    assert run("scan")["uploaded"] == 1 and picture.exists()
    original = picture.stat()
    replacement = folder / "replacement.jpg"
    replacement.write_bytes(b"other inbox file")
    assert replacement.stat().st_size == original.st_size and not os.path.samefile(picture, replacement)
    os.utime(replacement, ns=(original.st_atime_ns, original.st_mtime_ns))
    os.replace(replacement, picture)
    assert picture.stat().st_mtime_ns == original.st_mtime_ns
    preexisting = media / "already-here.jpg"
    preexisting.write_bytes(PHOTO)
    run("save", dict(run("describe"), sources=[dict(source, mode="uploadNew", deleteAfterUpload=True)]))
    assert run("scan")["uploaded"] == 1 and not picture.exists()
    assert run("scan")["uploaded"] == 0 and preexisting.read_bytes() == PHOTO
    assert peer.uploads[before:] == [b"first inbox file", b"other inbox file"]
    with closing(sqlite3.connect(profile / "active" / "sync-state.db")) as db:
        assert db.execute("SELECT count(*) FROM sync_entries").fetchone() == (0,)
    # Each scan of the second inbox uses the unmodified product entry point.
    # The peer can acknowledge a request while the original is unavailable.
    verified_inbox = folder / "verified"
    verified_inbox.mkdir()
    candidate = verified_inbox / "original.jpg"
    content = b"one irreplaceable synthetic original"
    candidate.write_bytes(content)
    run("save", dict(run("describe"), maxAttempts=1,
                     sources=[dict(source, path=str(verified_inbox), deleteAfterUpload=True)]))
    receipt = {"id": "synthetic-photo-id"}
    active = {"id": "synthetic-photo-id", "isTrashed": False}
    cases = [
        ("unidentified-success", {}, (200, content), (200, active)),
        ("padded-asset-id", {"id": " synthetic-photo-id "}, (200, content), (200, active)),
        ("missing-original", receipt, (404, {}), (200, active)),
        ("short-original", receipt, (200, content[:-1]), (200, active)),
        ("long-original", receipt, (200, content + b"!"), (200, active)),
        ("different-original", receipt, (200, bytes(len(content))), (200, active)),
        ("missing-detail", receipt, (200, content), (404, {})),
        ("different-id", receipt, (200, content), (200, dict(active, id="another-id"))),
        ("in-trash", receipt, (200, content), (200, dict(active, isTrashed=True))),
    ]
    for case, upload_receipt, remote_original, remote_detail in cases:
        peer.upload_receipt, peer.inbox_original, peer.inbox_detail = upload_receipt, remote_original, remote_detail
        uploads = len(peer.uploads)
        previous = candidate.stat()
        result = run("scan", success=False)
        assert result["failed"] == 1 and result["uploaded"] == 0, (case, result)
        assert peer.uploads[uploads:] == [content], case
        assert os.path.samestat(previous, candidate.stat()) and candidate.read_bytes() == content, case
    del peer.upload_receipt, peer.inbox_original, peer.inbox_detail
    assert run("scan")["uploaded"] == 1 and not candidate.exists()
    assert preexisting.read_bytes() == PHOTO
    run("save", dict(run("describe"), sources=[dict(source, path=str(verified_inbox), deleteAfterUpload=False)]))
    candidate.write_bytes(content)
    peer.upload_receipt = {}
    try:
        assert run("scan")["uploaded"] == 1 and candidate.read_bytes() == content
    finally:
        del peer.upload_receipt
    return {"replacementUploadedBeforeDeletion": True, "existingUploadNewFilePreserved": True,
            "unconfirmedOriginalRetained": [case[0] for case in cases],
            "removedAfterConfirmedOriginal": True, "ordinaryUploadWithoutIdRetainedLocalFile": True}


def readiness_trial(worker, folder, peer):
    """Hold one synthetic file across real scans and observe the upload peer."""
    from contextlib import ExitStack, contextmanager
    if os.name != "nt" and os.geteuid() == 0:
        return {"observed": False, "reason": "root bypasses POSIX read permissions"}
    folder.mkdir()
    media = folder / "media"
    media.mkdir()
    photo = media / "busy.jpg"
    photo.write_bytes(PHOTO)
    argv = [str(worker), "--profile", str(folder / "profile")]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"

    @contextmanager
    def busy(path=photo):
        if os.name == "nt":
            import ctypes
            from ctypes import wintypes
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            create = kernel.CreateFileW
            create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                               wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
            create.restype = wintypes.HANDLE
            kernel.CloseHandle.argtypes = [wintypes.HANDLE]
            handle = create(str(path), 0x80000000, 0, None, 3, 0x80, None)
            if handle == wintypes.HANDLE(-1).value:
                raise ctypes.WinError(ctypes.get_last_error())
            try:
                yield
            finally:
                assert kernel.CloseHandle(handle)
        else:
            mode = path.stat().st_mode & 0o777
            path.chmod(0)
            try:
                yield
            finally:
                path.chmod(mode)

    def configure(mode):
        get = subprocess.run([*argv, "describe"], capture_output=True, text=True, env=env, check=True)
        draft = dict(json.loads(get.stdout), serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                     allowInsecureHttp=True, apiKey=KEY, fileReadyTimeoutSeconds=4,
                     sources=[{"path": str(media), "mode": mode, "extensions": [".jpg"]}])
        subprocess.run([*argv, "save"], input=json.dumps(draft), capture_output=True, text=True, env=env, check=True)

    def scan(release):
        with busy():
            run = subprocess.Popen([*argv, "scan"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
            try:
                if release:
                    # Spawning a child that immediately fails on the first open
                    # must not count as having waited for the file.
                    try:
                        run.wait(timeout=1.5)
                    except subprocess.TimeoutExpired:
                        pass
                    else:
                        raise AssertionError(("scan ended while file was locked", run.communicate()))
                else:
                    run.wait(timeout=12)
            except BaseException:
                run.kill()
                run.communicate()
                raise
        stdout, stderr = run.communicate(timeout=12)
        assert (run.returncode == 0) == release, (stdout, stderr)
        return json.loads(stdout)

    uploads = len(peer.uploads)
    configure("uploadNew")
    baseline = scan(release=True)
    assert baseline["unchanged"] == 1 and len(peer.uploads) == uploads, baseline
    configure("uploadAll")
    start = time.monotonic()
    expired = scan(release=False)
    assert time.monotonic() - start >= 4 and len(peer.uploads) == uploads, expired
    assert expired["failed"] == 1 and any("readiness timed out" in e for e in expired["errors"]), expired
    completed = scan(release=True)
    assert completed["uploaded"] == 1 and completed["failed"] == 0, completed
    assert peer.uploads[uploads:] == [PHOTO]
    # The second lock appears while an already mapped file is waiting. Its
    # own four-second budget extends past the scan's original global deadline.
    later = media / "later.jpg"
    with ExitStack() as first:
        first.enter_context(busy())
        run = subprocess.Popen([*argv, "scan"], stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env)
        try:
            time.sleep(2)
            later.write_bytes(PHOTO + b"-later")
            with busy(later):
                first.close()
                time.sleep(3)
                assert run.poll() is None, "late file lost its readiness budget"
            stdout, stderr = run.communicate(timeout=12)
        finally:
            if run.poll() is None:
                run.kill()
                run.communicate()
    assert run.returncode == 0 and json.loads(stdout)["uploaded"] == 1, (stdout, stderr)
    assert peer.uploads[uploads:] == [PHOTO, PHOTO + b"-later"]
    return {"observed": True, "uploadNewBaselinePreserved": True, "timeoutReported": True,
            "uploadedAfterRelease": True, "lateFileReceivedOwnTimeout": True}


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
            result = trial(args.worker.resolve(), Path(temp), peer)
            result["fileReadiness"] = readiness_trial(args.worker.resolve(), Path(temp) / "readiness", peer)
            result["uploadInbox"] = inbox_trial(args.worker.resolve(), Path(temp) / "inbox", peer)
            print(json.dumps(result, indent=2))
        finally:
            peer.shutdown()
            thread.join()


if __name__ == "__main__":
    main()

"""Check a new file at the name vacated by a confirmed local unlink and Immich soft-trash."""
import argparse
from contextlib import ExitStack, contextmanager
import email
from email import policy
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import socket
import subprocess
import sys
import tempfile
import threading
import time

HERE = Path(__file__).resolve().parent
deletion = runpy.run_path(str(HERE / "checkpoint_deletion.py"))
watch = runpy.run_path(str(HERE / "upload_new_stop.py"))
flow = deletion["FLOW"]
NEW = b"synthetic replacement at the same local filename\n"
ALBUM = flow["COLLECTION"]
HOLD = "a previous removal left the filename occupied; preserve or move this file before retrying"


class Peer(deletion["Peer"]):
    """Keep the original recoverable even after accepting another local.jpg."""

    def body(self):
        if self.headers.get("Transfer-Encoding", "").lower() == "chunked":
            data = self.server.chunked_body(self)
            if self.command == "DELETE":
                self.server.deletions.append({"path": self.path, "body": json.loads(data)})
            return data
        return super().body()

    def do_POST(self):
        if self.path != "/api/assets":
            return super().do_POST()
        if self.headers.get("x-api-key") != flow["KEY"]:
            return self.reply(401, {})
        message = email.message_from_bytes(
            b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + self.body(),
            policy=policy.default)
        file, = (p for p in message.iter_parts() if p.get_param("name", header="content-disposition") == "assetData")
        data = file.get_payload(decode=True)
        self.server.uploads.append(data)
        self.server.upload_times.append(time.time_ns())
        key = {flow["NEW"]: "local-id", NEW: "replacement-id"}.get(data)
        if file.get_filename() != "local.jpg" or not key or key in self.server.assets:
            return self.reply(409, {})
        self.server.assets[key] = dict(name="local.jpg", bytes=data, trashed=False, album=None)
        return self.reply(201, {"id": key, "status": "created"})

    def do_PUT(self):
        if self.path != f"/api/albums/{ALBUM}/assets" or self.headers.get("x-api-key") != flow["KEY"]:
            return self.reply(403, {})
        key, = json.loads(self.body())["ids"]
        self.server.assignments.append(key)
        self.server.assets[key]["album"] = ALBUM
        return self.reply(200, [{"id": key, "success": True}])


def wait_until(process, predicate, timeout=45):
    deadline = time.monotonic() + timeout
    while not predicate():
        assert process.poll() is None, "Shipping worker exited during observation"
        if time.monotonic() >= deadline:
            raise TimeoutError("Shipping watcher did not reach the requested file or album state")
        time.sleep(.1)


def shipping_run(oracle, config, live, env, peer, local, replacement, rows, cold, expired):
    """Use the signed worker for the unlink, upload and restart on Rust's initial mapping."""
    @contextmanager
    def running():
        count = peer.album_reads
        with subprocess.Popen([*oracle, config, live], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, text=True, env=env) as process:
            try:
                wait_until(process, lambda: peer.album_reads >= count + 2)
                yield process
                process.communicate("stop\n", timeout=15)
                assert process.returncode == 0
            finally:
                if process.poll() is None:
                    process.kill()
                    process.wait()

    with ExitStack() as stack:
        proc = stack.enter_context(running())
        local.unlink()
        wait_until(proc, lambda: peer.trash == ["local-id"])
        marked = rows()["local.jpg"]
        assert marked["status"] == 1 and marked["asset_id"] == "local-id"
        expiry = deadline_ns(marked)
        if expired:
            wait_until(proc, lambda: time.time_ns() >= expiry, timeout=145)
        if cold:
            stack.close()
        replacement.rename(local)
        if cold:
            proc = stack.enter_context(running())
        wait_until(proc, lambda: len(peer.uploads) == 2 and rows()["local.jpg"]["asset_id"] == "replacement-id")
        assert (peer.upload_times[-1] >= expiry) == expired
        print("Signed upload offset from expiry in ns", peer.upload_times[-1] - expiry, file=sys.stderr, flush=True)
    after = rows()
    with running():
        pass
    return marked, after


def deadline_ns(marked):
    return (deletion["ticks"](marked["tombstone_expires_at_utc"]) - 621355968000000000) * 100


def rust_run(argv, env, peer, local, replacement, rows, call, blocked, cold, expired, missing):
    with ExitStack() as stack:
        proc, reports = stack.enter_context(watch["monitoring"](argv, env))

        def observe(predicate, timeout=45):
            return watch["wait_report"](reports, predicate, timeout=timeout)

        ready = observe(lambda item: not item["pending"])
        assert not ready["failed"] and not ready["uploaded"] and not ready["downloaded"]
        local.unlink()
        observe(lambda item: peer.trash == ["local-id"] and not item["failed"] and not item["pending"])
        marked = rows()["local.jpg"]
        assert marked["status"] == 1 and marked["asset_id"] == "local-id"
        assert not local.exists() and peer.assets["local-id"]["trashed"]
        expiry = deadline_ns(marked)
        if expired:
            observe(lambda item: time.time_ns() >= expiry, timeout=150)
        if cold:
            assert watch["stop"](proc) == 0
        if missing:
            # Model loss of the acknowledgement while both product processes are stopped.
            receipts = list(argv[2].rglob("album-removals-*.pending"))
            assert any(b"IFW-LOCAL-DELETE" in receipt.read_bytes() for receipt in receipts)
            for receipt in receipts:
                receipt.rename(local.parent.parent / receipt.name)
            assert rows()["local.jpg"] == marked
        first = peer.album_reads
        replacement.rename(local)
        if cold:
            proc, reports = stack.enter_context(watch["monitoring"](argv, env))

        def settled(item):
            return item["failed"] or len(peer.uploads) == 2 and not item["pending"]

        seen = observe(lambda item: peer.album_reads >= first + 2 and settled(item))
        assert (time.time_ns() >= expiry) == expired and local.read_bytes() == NEW
        if blocked:
            assert rows()["local.jpg"] == marked and peer.uploads == [flow["NEW"]]
        else:
            assert rows()["local.jpg"]["asset_id"] == "replacement-id" and peer.uploads == [flow["NEW"], NEW]
        print("First replacement scan", seen["failed"], len(peer.uploads), file=sys.stderr, flush=True)
        records = [seen]
        if not expired:
            records.append(observe(lambda item: time.time_ns() >= expiry + 2_000_000_000 and settled(item), timeout=165))
        assert watch["stop"](proc) == 0

    after = rows()
    records.append(call("scan", allowed=(1,) if blocked else (0,)))
    for report in records:
        assert report["failed"] == int(blocked) and report["downloaded"] == 0, report
        if blocked:
            assert report["uploaded"] == 0 and HOLD in report["errors"][0], report
    assert records[-1]["uploaded"] == 0
    return marked, after, [{k: report[k] for k in ("uploaded", "downloaded", "failed", "pending", "errors")}
                           for report in records]


def trial(worker, home, peer, previous, cold, expired, sdk, signed, missing):
    blocked = previous or missing
    profile, media = home / "profile", home / "media"
    media.mkdir()
    local, remote = media / "local.jpg", media / "remote.jpg"
    live = profile / "active/sync-state.db"
    argv = [worker, "--profile", profile]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"

    def call(command, draft=None, allowed=(0,)):
        result = subprocess.run([*argv, command], input=json.dumps(draft) if draft else "",
                                env=env, encoding="utf-8", capture_output=True, timeout=30)
        assert flow["KEY"] not in result.stdout + result.stderr
        assert result.returncode in allowed, (command, result.returncode, result.stderr)
        return json.loads(result.stdout)

    def rows():
        data = deletion["database"](live)["sync_entries"]
        assert len(data) == 2
        return {r["relative_path"]: r for r in data}

    source = dict(path=str(media), mode="sync", albumName="Summer", extensions=[".jpg"])
    call("save", dict(call("describe"), serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                      allowInsecureHttp=True, apiKey=flow["KEY"], batchIntervalSeconds=1,
                      fileReadyTimeoutSeconds=3, sources=[source]))
    local.write_bytes(flow["NEW"])
    initial = call("scan")
    assert initial["failed"] == initial["pending"] == 0 and initial["uploaded"] == initial["downloaded"] == 1
    assert peer.uploads == [flow["NEW"]] and peer.originals == ["remote-id"]
    before = rows()
    assert before["local.jpg"]["asset_id"] == "local-id" and before["local.jpg"]["status"] == 0
    replacement = home / "incoming.jpg"
    replacement.write_bytes(NEW)
    assert not local.samefile(replacement)
    identity = replacement.stat()
    original_identity = remote.stat()

    report = {}
    if sdk:
        reference = runpy.run_path(str(HERE / "overlapping_uploads.py"))
        peer.chunked_body = reference["Peer"].body
        oracle, report["signedAssemblies"] = reference["compile_oracle"](sdk, signed, home / "observer")
        marked, after = shipping_run(oracle, profile / "active/config.yaml", live, env, peer, local,
                                     replacement, rows, cold, expired)
    else:
        marked, after, report["reports"] = rust_run(argv, env, peer, local, replacement, rows, call,
                                                     blocked, cold, expired, missing)
    expiry_ns = deadline_ns(marked)
    lifetime = deletion["ticks"](marked["tombstone_expires_at_utc"]) - deletion["ticks"](marked["last_synchronized_at_utc"])
    # The signed worker samples UTC separately for the mark and the expiry.
    assert 1_200_000_000 <= lifetime <= 1_200_000_000 + (10_000_000 if sdk else 0)
    assert rows() == after and after["remote.jpg"] == before["remote.jpg"]
    assert os.path.samestat(identity, local.stat()) and local.read_bytes() == NEW
    assert os.path.samestat(original_identity, remote.stat()) and remote.read_bytes() == flow["EXISTING"]
    assert peer.trash == ["local-id"] and peer.deletions == [
        {"path": "/api/assets", "body": {"ids": ["local-id"], "force": False}}]
    assert peer.assets["local-id"] == dict(name="local.jpg", bytes=flow["NEW"], trashed=True, album=ALBUM)
    if not sdk:
        assert peer.originals == ["remote-id", "local-id"]
    if blocked:
        assert peer.uploads == [flow["NEW"]] and after["local.jpg"] == marked
        assert peer.assignments == ["local-id"]
    else:
        assert peer.uploads == [flow["NEW"], NEW] and (peer.upload_times[-1] >= expiry_ns) == expired
        assert peer.assignments == ["local-id", "replacement-id"]
        assert after["local.jpg"]["asset_id"] == "replacement-id" and after["local.jpg"]["status"] == 0
        assert peer.assets["replacement-id"] == dict(name="local.jpg", bytes=NEW, trashed=False, album=ALBUM)
    return dict(workerSha256=deletion["sha"](worker), previous=previous, cold=cold, afterExpiry=expired, missingReceipt=missing,
                lifetimeTicks=lifetime, trash=peer.deletions, **report,
                originals=peer.originals, albumAssignments=peer.assignments,
                uploadSha256=[hashlib.sha256(data).hexdigest() for data in peer.uploads],
                uploadNsFromExpiry=[value - expiry_ns for value in peer.upload_times],
                remotePreserved=True, replacementPreserved=True, rowsAfterRestart=after)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--previous", action="store_true", help="Require the occupied filename error at f20c4f99")
    parser.add_argument("--cold", action="store_true", help="Replace the file while the watcher is stopped.")
    parser.add_argument("--after-expiry", action="store_true", help="Introduce the replacement after 120 seconds.")
    parser.add_argument("--missing-receipt", action="store_true", help="With --cold, remove the private completion receipt before restarting.")
    parser.add_argument("--sdk", type=Path)
    parser.add_argument("--signed-package", type=Path, help="Run the signed .NET watcher instead of the Rust watcher.")
    args = parser.parse_args()
    if bool(args.sdk) != bool(args.signed_package) or args.sdk and args.previous:
        parser.error("Provide --sdk and --signed-package together, without --previous.")
    if args.missing_receipt and (not args.cold or args.sdk or args.previous or args.after_expiry):
        parser.error("--missing-receipt requires --cold on the corrected Rust watcher before expiry.")
    if sys.platform.startswith("linux") and {name for _, name in socket.if_nameindex()} != {"lo"}:
        parser.error("Use a private loopback-only namespace.")
    if not __debug__:
        parser.error("Keep assertions enabled.")
    with tempfile.TemporaryDirectory() as home, ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer:
        peer.assets = {"remote-id": dict(name="remote.jpg", bytes=flow["EXISTING"], trashed=False, album=ALBUM)}
        peer.albums = {ALBUM: "Summer"}
        peer.broken = False
        peer.details, peer.uploads, peer.originals, peer.trash, peer.deletions, peer.requests = [], [], [], [], [], []
        peer.upload_times, peer.assignments = [], []
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            print(json.dumps(trial(args.worker.resolve(strict=True), Path(home), peer, args.previous, args.cold,
                                   args.after_expiry, args.sdk, args.signed_package, args.missing_receipt), indent=2))
        finally:
            peer.shutdown()
            thread.join()


if __name__ == "__main__":
    main()

"""Time a disconnected album pull independently of the configured local upload interval."""
import argparse
import hashlib
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import queue
import runpy
import tempfile
import threading
import time

native = runpy.run_path(str(Path(__file__).with_name("native_watch.py")))
flow = native["flow"]
BATCH_SECONDS = 120
WINDOW_SECONDS = 14
REMOTE = b"private remote photo added after the initial inventory"
LOCAL = b"private local photo awaiting a filesystem wakeup"
REALTIME_HANDSHAKES = (
    "/api/socket.io/?EIO=4&transport=websocket",
    "/socket.io/?EIO=4&transport=polling",
)


class Peer(flow["Peer"]):
    def do_GET(self):
        if self.path in REALTIME_HANDSHAKES:
            self.server.socket_rejections += 1
            return self.respond(404, {})
        if self.headers.get("x-api-key") != flow["KEY"]:
            return self.respond(401, {})
        if self.path == "/api/albums":
            return self.respond(200, [{"id": "test-album", "albumName": "Test album"}])
        if self.path == "/api/assets/remote-id/original" and self.server.added.is_set():
            self.server.original_reads.append(time.monotonic())
            return self.respond(200, REMOTE)
        return self.respond(404, {})

    def do_POST(self):
        if self.path == "/api/assets":
            self.server.upload_attempts.append(time.monotonic())
            if self.server.deny_upload:
                body = self.rfile.read(int(self.headers["Content-Length"]))
                assert LOCAL in body and self.headers.get("x-api-key") == flow["KEY"]
                return self.respond(403, {})
            return super().do_POST()
        if self.path != "/api/search/metadata" or self.headers.get("x-api-key") != flow["KEY"]:
            return self.respond(404, {})
        query = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if query.get("page") != 1 or query.get("albumIds") != ["test-album"]:
            return self.respond(400, {})
        present = self.server.added.is_set()
        self.server.inventory.append(present)
        self.server.inventory_times.append(time.monotonic())
        rows = [{"id": "remote-id", "originalFileName": "remote.jpg"}] if present else []
        self.respond(200, {"assets": {"items": rows, "nextPage": None}})


def observe(worker, root, peer, mixed, expect_old_delay, wait_for_batch):
    # Keep both the local test source and the download destination beyond the
    # native registration budget. Only our final explicit wake can signal a full scan.
    roots = [root / f"source-{i:02}" for i in range(18 if mixed else 17)]
    for path in roots:
        path.mkdir()
    sources = [native["source"](p, False) for p in roots]
    if mixed:
        sources[-2].update(mode="sync", albumName="Test album")
    batch = 28 if wait_for_batch else BATCH_SECONDS
    monitor = native["Monitor"](worker, root / "profile", sources, batch, peer,
                                batch_size=3 if wait_for_batch else 1)
    try:
        first = monitor.wait(lambda r: not r["pending"])
        assert first["nativeWatchSources"] == 16 and first["periodicOnlySources"] == len(roots) - 16
        assert peer.inventory == ([False] if mixed else []) and not peer.upload_attempts
        dest = roots[-2] / "remote.jpg"
        started = time.monotonic()
        (roots[-1] / "local.jpg").write_bytes(LOCAL)
        peer.added.set()
        downloads = []
        while (remaining := started + WINDOW_SECONDS - time.monotonic()) > 0:
            try:
                report = monitor.reports.get(timeout=remaining)
            except queue.Empty:
                break
            assert report is not None and not report["failed"] and not report["uploaded"], report
            if report["downloaded"]:
                assert report["downloaded"] == 1 and dest.read_bytes() == REMOTE, report
                downloads.append(time.monotonic() - started)
        inventories = list(peer.inventory)
        sockets = peer.socket_rejections
        assert not peer.upload_attempts, "An album-only tick attempted a local upload before the batch interval"
        if mixed and not expect_old_delay:
            assert len(downloads) == 1 and 7 <= downloads[0] <= WINDOW_SECONDS, (downloads, inventories)
            assert inventories == [False, True] and len(peer.original_reads) == 1 and sockets > 0
        else:
            assert not downloads and not peer.original_reads and not dest.exists()
            assert inventories == ([False] if mixed else []) and (sockets > 0) == mixed
        if wait_for_batch:
            # The next album tick must not repeatedly push the original local deadline out.
            monitor.wait(lambda r: r["uploaded"] == 1, deadline=started + 35 - time.monotonic())
            request_time, = [t - started for t in peer.upload_attempts]
            assert batch - 1 <= request_time <= 35, request_time
            searches = [round(t - started, 3) for t in peer.inventory_times if t >= started]
            assert any(7 <= t <= 14 for t in searches) and any(16 <= t <= 24 for t in searches), searches
            control = {"periodicLocalUploadSeconds": round(request_time, 3),
                       "subsequentAlbumInventorySeconds": searches}
        else:
            # A real local wake is the positive control for an upload in the same profile.
            (roots[0] / "explicit-wake.tmp").write_bytes(b"wake")
            monitor.wait(lambda r: r["uploaded"] == 1)
            control = {"uploadOnExplicitLocalWake": True}
        assert peer.uploads == [LOCAL] and len(peer.upload_attempts) == 1
        if mixed:
            assert dest.read_bytes() == REMOTE and len(peer.original_reads) == 1
        monitor.stop(eof=False)
        return {**control, "batchSeconds": batch, "nativeSubscriptions": 16, "periodicOnlySources": len(roots) - 16,
                "albumInventoriesInFirst14SecondsIncludingInitial": len(inventories), "socketRejectionsInFirst14Seconds": sockets,
                "downloadReportSeconds": [round(v, 3) for v in downloads], "earlyLocalUploadAttempts": 0,
                "remoteSha256": hashlib.sha256(REMOTE).hexdigest() if mixed else None}
    finally:
        monitor.close()


def observe_failed_upload(worker, root, peer):
    profile, mirror, inbox = (root / name for name in ("profile", "mirror", "inbox"))
    mirror.mkdir()
    inbox.mkdir()
    local = inbox / "failed.jpg"
    local.write_bytes(LOCAL)
    peer.deny_upload = True
    sources = [dict(native["source"](mirror, False), mode="sync", albumName="Test album"),
               native["source"](inbox, False)]
    monitor = native["Monitor"](worker, profile, sources, BATCH_SECONDS, peer)

    def logged_failures():
        return sum("failed.jpg" in line and "403" in line for path in (profile / "active/activity").glob("*.log")
                   for line in path.read_text(encoding="utf-8").splitlines())

    try:
        full = monitor.wait(lambda r: r["failed"] == 1, allow_errors=True)
        error, = full["errors"]
        assert "failed.jpg" in error and "403" in error and full["syncError"] == error, full
        assert full.get("uncheckedUploadFailures", 0) == 0 and logged_failures() == 1
        inventory_count = len(peer.inventory)
        passive = monitor.wait(lambda r: r.get("uncheckedUploadFailures") == 1, deadline=WINDOW_SECONDS, allow_errors=True)
        assert len(peer.inventory) > inventory_count and passive["syncError"] == error
        assert passive["failed"] == 0 and passive["errors"] == [] and passive["uploaded"] == 0
        assert len(peer.upload_attempts) == 1 and not peer.uploads and local.read_bytes() == LOCAL
        # A following full pass sees the same permanent failure. Its log entry stays unique.
        (mirror / "wake.tmp").write_bytes(b"explicit local wake")
        repeated = monitor.wait(lambda r: r["failed"] == 1, allow_errors=True)
        assert repeated["errors"] == [error] and logged_failures() == 1 and len(peer.upload_attempts) == 1
        peer.deny_upload = False
        local.write_bytes(LOCAL + b" after correction")
        recovered = monitor.wait(lambda r: r["uploaded"] == 1, allow_errors=True)
        assert not recovered["failed"] and not recovered.get("uncheckedUploadFailures") and not recovered["syncError"]
        assert peer.uploads == [local.read_bytes()] and len(peer.upload_attempts) == 2 and logged_failures() == 1
        monitor.stop(eof=False)
        return {"rejectedUploadStatus": 403, "initialFailures": 1, "uncheckedFailuresOnAlbumTick": 1,
                "newFailuresOnAlbumTick": 0, "newLocalAttemptsBeforeCorrection": 0,
                "matchingLocalLogEntries": 1, "successfulUploadsAfterCorrection": 1}
    finally:
        monitor.close()


def trial(worker, mixed, expect_old_delay, *, wait_for_batch=False, failed_upload=False):
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer, tempfile.TemporaryDirectory() as work:
        peer.uploads, peer.original_reads, peer.inventory, peer.inventory_times = [], [], [], []
        peer.upload_attempts = []
        peer.socket_rejections = 0
        peer.deny_upload = False
        peer.added = threading.Event()
        server = threading.Thread(target=peer.serve_forever)
        server.start()
        try:
            if failed_upload:
                return observe_failed_upload(worker, Path(work), peer)
            return observe(worker, Path(work), peer, mixed, expect_old_delay, wait_for_batch)
        finally:
            peer.shutdown()
            server.join()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--expect-old-delay", action="store_true", help="Observe the absence of a ten-second pull at 660cb1d")
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    with worker.open("rb") as binary:
        result = {"workerSha256": hashlib.file_digest(binary, "sha256").hexdigest(),
                  "observationSeconds": WINDOW_SECONDS, "oldBaseline": args.expect_old_delay}
    result["mixed"] = trial(worker, True, args.expect_old_delay)
    result["uploadOnly"] = trial(worker, False, args.expect_old_delay)
    if not args.expect_old_delay:
        result["mixedThroughLocalDeadline"] = trial(worker, True, False, wait_for_batch=True)
        result["openLocalFailure"] = trial(worker, True, False, failed_upload=True)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

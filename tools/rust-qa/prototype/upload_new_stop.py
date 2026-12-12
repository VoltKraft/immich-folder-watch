"""Observe uploadNew work across a normal watcher stop and a separate process restart."""
import argparse
from collections import Counter
from contextlib import closing, contextmanager
import email
from email import policy
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

flow = runpy.run_path(str(Path(__file__).with_name("worker_flow.py")))
BASELINE = b"already present before the first inventory"
NEW = [f"new while watching {index}".encode() for index in range(4)]
LATER = b"new after the second inventory"


class UploadPeer(flow["Peer"]):
    def do_POST(self):
        if self.path != "/api/assets":
            return self.request()
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.headers.get("x-api-key") != flow["KEY"]:
            return self.respond(401, {})
        message = email.message_from_bytes(
            b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + body, policy=policy.default)
        parts = [p for p in message.iter_parts() if p.get_param("name", header="content-disposition") == "assetData"]
        if not parts:
            # Save and apply checks upload permission with an empty multipart request.
            return self.respond(400, {})
        part, = parts
        data = part.get_payload(decode=True)
        status = 503 if self.server.reject.is_set() else 201
        self.server.receipts.append((status, data))
        return self.respond(status, {"id": hashlib.sha256(data).hexdigest()} if status == 201 else {})


class AlbumPeer(UploadPeer):
    albums = {"before": "First album", "after": "Second album"}

    def do_GET(self):
        if self.path != "/api/albums":
            return self.request()
        if self.headers.get("x-api-key") != flow["KEY"]:
            return self.respond(401, {})
        return self.respond(200, [{"id": key, "albumName": title} for key, title in self.albums.items()])

    def do_PUT(self):
        valid = {f"/api/albums/{key}/assets": key for key in self.albums}
        if self.headers.get("x-api-key") != flow["KEY"] or self.path not in valid:
            return self.respond(403, {})
        ids = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["ids"]
        self.server.assignments.extend((valid[self.path], asset) for asset in ids)
        return self.respond(200, [{"id": asset, "success": True} for asset in ids])


@contextmanager
def monitoring(argv, env):
    process = subprocess.Popen([*argv, "watch"], env=env, text=True, encoding="utf-8",
                               stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    reports = queue.Queue()

    def read():
        try:
            for line in process.stdout:
                reports.put(json.loads(line))
        finally:
            reports.put(None)

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    try:
        yield process, reports
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=10)
        reader.join(timeout=5)
        for stream in (process.stdin, process.stdout, process.stderr):
            stream.close()


def wait_report(reports, matches, timeout=20):
    end = time.monotonic() + timeout
    last = None
    while True:
        try:
            report = reports.get(timeout=max(0, end - time.monotonic()))
        except queue.Empty as error:
            raise AssertionError(f"Expected watch report did not arrive. Last report {last}") from error
        assert report is not None, f"Watch exited early. Last report {last}"
        if matches(report):
            return report
        last = report


def stop(process):
    process.stdin.write("stop\n")
    process.stdin.flush()
    return process.wait(timeout=25)


def scenario(worker, root, peer, unavailable, replace_while_stopped=False, edit_while_running=False):
    media = root / "selected"
    media.mkdir(parents=True)
    (media / "existing.jpg").write_bytes(BASELINE)
    incoming = root / "staging"
    incoming.mkdir()
    fresh = list(NEW)
    for index, data in enumerate(fresh):
        (incoming / f"{index}.jpg").write_bytes(data)
    argv = [str(worker), "--profile", str(root / "profile")]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"

    def call(action, draft=None):
        run = subprocess.run([*argv, action], env=env, input=json.dumps(draft) if draft else "",
                             text=True, encoding="utf-8", capture_output=True, timeout=15, check=True)
        return json.loads(run.stdout)

    draft = dict(call("describe"), apiKey=flow["KEY"], serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                 allowInsecureHttp=True, maxBatchSize=1, batchIntervalSeconds=1,
                 fileReadyTimeoutSeconds=3, maxAttempts=2, baseDelayMilliseconds=300,
                 sources=[dict(path=str(media), mode="uploadNew", includeSubdirectories=True, extensions=[".jpg"])])
    saved = call("save", draft)
    assert saved["maxBatchSize"] == 1 and saved["sources"][0]["mode"] == "uploadNew"
    start = len(peer.receipts)
    with monitoring(argv, env) as (process, reports):
        baseline = wait_report(reports, lambda r: r["unchanged"] == 1 and r["pending"] == 0)
        assert not baseline["failed"] and len(peer.receipts) == start
        if unavailable:
            peer.reject.set()
        # Publish one directory, so all four files are visible in the same inventory.
        incoming.rename(media / "arrivals")
        observed = wait_report(reports, lambda r: r["pending"] == len(fresh))
        if edit_while_running:
            # A program finishes writing a new file while the original watcher
            # still has it in its debounce queue. Its latest contents are eligible.
            for index, data in enumerate(fresh):
                path = media / "arrivals" / f"{index}.jpg"
                saved_times = path.stat()
                fresh[index] = bytes([65 + index]) * len(data)
                path.write_bytes(fresh[index])
                os.utime(path, ns=(saved_times.st_atime_ns, saved_times.st_mtime_ns))
        first = wait_report(reports, lambda r: r["failed"] > 0 if unavailable else r["uploaded"] == 1)
        assert first["pending"] >= len(fresh) - 1, first
        attempted = list(peer.receipts[start:])
        assert attempted and all(status == (503 if unavailable else 201) and body in fresh for status, body in attempted)
        first_exit = stop(process)
        first_stderr = process.stderr.read()
    after_stop = len(peer.receipts)
    expected = list(fresh)
    remaining = dict(enumerate(fresh))
    offline = media / "present-only-at-restart.jpg"
    if replace_while_stopped:
        assert unavailable and not any(code == 201 for code, _ in peer.receipts[start:])
        # These changes have no watcher. Preserve length and timestamps to
        # distinguish genuine queued originals from a path or metadata match.
        for index in (0, 1):
            original = media / "arrivals" / f"{index}.jpg"
            saved = original.stat()
            remaining[index] = b"x" * len(NEW[index])
            if index == 0:
                replacement = root / "replacement.jpg"
                replacement.write_bytes(remaining[index])
                assert not replacement.samefile(original)
                replacement.replace(original)
            else:
                original.write_bytes(remaining[index])
            os.utime(original, ns=(saved.st_atime_ns, saved.st_mtime_ns))
        (media / "arrivals" / "2.jpg").unlink()
        del remaining[2]
        offline.write_bytes(b"first seen at restart")
        expected = [NEW[3]]
    peer.reject.clear()
    with monitoring(argv, env) as (process, reports):
        settled = wait_report(reports, lambda r: r["pending"] == 0 and r["failed"] == 0)
        (media / "later.jpg").write_bytes(LATER)
        following = wait_report(reports, lambda r: r["uploaded"] and (201, LATER) in peer.receipts[after_stop:])
        second_exit = stop(process)
    assert not following["failed"] and second_exit == 0
    receipts = peer.receipts[start:]
    successful = [body for status, body in receipts if status == 201]
    assert all((media / "arrivals" / f"{i}.jpg").read_bytes() == b for i, b in remaining.items())
    if replace_while_stopped:
        assert not (media / "arrivals" / "2.jpg").exists()
        assert offline.read_bytes() == b"first seen at restart"
    assert (media / "existing.jpg").read_bytes() == BASELINE and (media / "later.jpg").read_bytes() == LATER
    assert BASELINE not in [body for _, body in receipts]
    keys = ("uploaded", "unchanged", "pending", "failed")
    return {
        "firstObservation": {k: observed[k] for k in keys}, "atStop": {k: first[k] for k in keys},
        "firstExit": first_exit, "firstStderr": first_stderr.strip(),
        "afterRestart": {k: settled[k] for k in keys}, "secondExit": second_exit,
        "beforeStopReturned": [[code, b.decode()] for code, b in peer.receipts[start:after_stop]],
        "afterRestartRequests": [[code, b.decode()] for code, b in peer.receipts[after_stop:]],
        "allExpectedBytesReceivedOnce": Counter(successful) == Counter([*expected, LATER]),
        "baselineRequests": 0, "laterUploadObserved": True,
    }


def reordered(previous, worker, home, peer, expect_loss):
    media = [home / name for name in ("reordered", "retargeted", "untouched", "roundtrip")]
    for folder in media:
        folder.mkdir()
        (folder / "baseline.jpg").write_bytes(BASELINE)
    profile = home / "profile"
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"

    def argv(exe):
        return [str(exe), "--profile", str(profile)]

    def settings(exe, action, draft=None):
        completed = subprocess.run([*argv(exe), action], input=json.dumps(draft) if draft is not None else "",
                                   text=True, env=env, capture_output=True, check=True, timeout=20)
        return json.loads(completed.stdout)

    def mappings():
        uri = (profile / "active/sync-state.db").as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as db:
            return db.execute("SELECT relative_path,asset_id,album_name FROM sync_entries ORDER BY relative_path").fetchall()

    original_order = [".png", ".jpg"]
    albums = AlbumPeer.albums
    sources = [dict(path=str(path), mode="uploadNew", extensions=original_order, albumName=albums["before"],
                    excludeFileNames=["z-*.jpg", "a-*.jpg"], excludeDirectories=["video", "cache"])
               for path in media]
    saved = settings(previous, "save", dict(settings(previous, "describe"), apiKey=flow["KEY"],
                     serverUrl=f"http://127.0.0.1:{peer.server_port}/api", allowInsecureHttp=True,
                     sources=sources, maxBatchSize=8, batchIntervalSeconds=1, maxAttempts=1))
    assert all(row["extensions"] == original_order for row in saved["sources"])
    arrivals = {media[0] / "keep.png": b"queued before a reorder", media[0] / "replace.jpg": b"queued original",
                media[1] / "retarget.jpg": b"queued for the original album", media[2] / "control.jpg": b"untouched source",
                media[3] / "roundtrip.jpg": b"queued before changing the album twice"}
    peer.reject.set()
    with monitoring(argv(previous), env) as (proc, reports):
        wait_report(reports, lambda r: r["unchanged"] == len(media) and not r["pending"] and not r["failed"])
        for path, data in arrivals.items():
            path.write_bytes(data)
        wait_report(reports, lambda r: r["failed"] == len(arrivals) and not r["uploaded"])
        old_exit = stop(proc)
        assert old_exit == 0 or (old_exit == 1 and proc.stderr.read().strip())
    assert {data for _, data in peer.receipts} == set(arrivals.values()) and all(code == 503 for code, _ in peer.receipts)
    assert not mappings()
    rejected = len(peer.receipts)
    old_journals = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in profile.glob("upload-new-*.pending")}
    assert old_journals, "Previous worker did not leave its pending journal"

    def identity(path):
        stat = path.stat()
        return stat.st_dev, stat.st_ino

    original_ids = {p: identity(p) for p in arrivals}
    original = media[0] / "replace.jpg"
    old_stat = original.stat()
    replacement = home / "replacement"
    replacement.write_bytes(b"x" * old_stat.st_size)
    assert not replacement.samefile(original)
    replacement.replace(original)
    os.utime(original, ns=(old_stat.st_atime_ns, old_stat.st_mtime_ns))
    assert original.stat().st_mtime_ns == old_stat.st_mtime_ns and original.stat().st_size == old_stat.st_size
    replacement_id = identity(original)
    assert replacement_id != original_ids[original]
    offline = media[0] / "offline.jpg"
    offline.write_bytes(b"first arrived while stopped")
    draft = settings(worker, "describe")
    draft["sources"][0]["extensions"] = list(reversed(original_order))
    draft["sources"][1]["albumName"] = albums["after"]
    draft["sources"][3]["albumName"] = albums["after"]
    settings(worker, "save", draft)
    assert settings(worker, "describe")["sources"] == draft["sources"]
    # Each subsequent Save is made while the same queue is stopped. Reordering
    # either exclusion list preserves its meaning; restoring a former album
    # after changing it must not reinstate an earlier transfer authorization.
    for field in ("excludeFileNames", "excludeDirectories"):
        draft = settings(worker, "describe")
        draft["sources"][0][field].reverse()
        draft["sources"][3]["albumName"] = albums["before"]
        settings(worker, "save", draft)
        assert settings(worker, "describe")["sources"] == draft["sources"]
    peer.reject.clear()
    with monitoring(argv(worker), env) as (proc, reports):
        wait_report(reports, lambda r: not r["failed"] and not r["pending"])
        later = media[1] / "new-target.jpg"
        later.write_bytes(b"new arrival for the second album")
        wait_report(reports, lambda r: r["uploaded"] and (201, later.read_bytes()) in peer.receipts[rejected:])
        assert stop(proc) == 0

    expected = {media[2] / "control.jpg": "before", later: "after"}
    if expect_loss:
        expected[media[3] / "roundtrip.jpg"] = "before"
    else:
        expected[media[0] / "keep.png"] = "before"
    expected_rows = sorted((p.name, hashlib.sha256(p.read_bytes()).hexdigest(), albums[album])
                           for p, album in expected.items())
    assert mappings() == expected_rows, (mappings(), expected_rows)
    successful = peer.receipts[rejected:]
    assert Counter(successful) == Counter((201, p.read_bytes()) for p in expected), successful
    assert sorted(peer.assignments) == sorted((album, hashlib.sha256(p.read_bytes()).hexdigest()) for p, album in expected.items())
    quiet = len(peer.receipts), len(peer.assignments)
    for _ in range(2):
        with monitoring(argv(worker), env) as (proc, reports):
            report = wait_report(reports, lambda r: not r["failed"] and not r["pending"])
            assert not report["uploaded"] and stop(proc) == 0
        assert (len(peer.receipts), len(peer.assignments)) == quiet and mappings() == expected_rows, (
            peer.receipts[quiet[0]:], peer.assignments[quiet[1]:], mappings(), expected_rows)
    assert all((folder / "baseline.jpg").read_bytes() == BASELINE for folder in media)
    assert all(p.read_bytes() == data for p, data in arrivals.items() if p != original)
    assert all(identity(p) == original_ids[p] for p in arrivals if p != original)
    assert identity(original) == replacement_id
    assert original.read_bytes() == b"x" * old_stat.st_size and offline.read_bytes() == b"first arrived while stopped"
    return dict(previousWorkerSha256=hashlib.sha256(previous.read_bytes()).hexdigest(),
                reopenedWorkerSha256=hashlib.sha256(worker.read_bytes()).hexdigest(), originalExtensionOrder=original_order,
                reorderedExtensions=draft["sources"][0]["extensions"], previousJournal=old_journals,
                rejectedPostCount=rejected, acceptedMappings=expected_rows, actualAlbumAssignments=sorted(peer.assignments),
                survivingFileIds={p.name: identity(p) for p in arrivals}, replacedFileId=original_ids[original],
                reorderedOriginalRecovered=(media[0] / "keep.png") in expected,
                revertedAlbumReactivated=(media[3] / "roundtrip.jpg") in expected, unchangedRestarts=2)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    previous = parser.add_mutually_exclusive_group()
    previous.add_argument("--reorder-from", type=Path, help="seed the pending queue with this previously packaged worker")
    previous.add_argument("--legacy-scope-from", type=Path, help="leave a queued account or folder using the previous editor")
    parser.add_argument("--expect-reorder-loss", action="store_true", help="check the previous release as the reopening worker")
    parser.add_argument("--expect-stale-return", action="store_true", help="check the retired queue behavior at 9bf70e5")
    args = parser.parse_args()
    if args.expect_reorder_loss and not args.reorder_from:
        parser.error("--expect-reorder-loss requires --reorder-from")
    if args.expect_stale_return and not args.legacy_scope_from:
        parser.error("--expect-stale-return requires --legacy-scope-from")
    if args.legacy_scope_from:
        legacy = runpy.run_path(str(Path(__file__).with_name("upload_new_legacy_scope.py")))
        result = legacy["trial"](args.legacy_scope_from.resolve(strict=True), args.worker.resolve(strict=True),
                                 args.expect_stale_return, sys.modules[__name__])
        print(json.dumps(result, indent=2))
        return
    handler = AlbumPeer if args.reorder_from else UploadPeer
    with tempfile.TemporaryDirectory() as temp, ThreadingHTTPServer(("127.0.0.1", 0), handler) as peer:
        peer.reject = threading.Event()
        peer.receipts = []
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            if args.reorder_from:
                peer.assignments = []
                print(json.dumps(reordered(args.reorder_from.resolve(strict=True), args.worker.resolve(strict=True),
                                           Path(temp), peer, args.expect_reorder_loss), indent=2))
                return
            results = {name: scenario(args.worker.resolve(strict=True), Path(temp) / name, peer, fail)
                       for name, fail in (("batch", False), ("temporarilyUnavailable", True))}
            results["replacementsWhileStopped"] = scenario(
                args.worker.resolve(strict=True), Path(temp) / "replaced", peer, True, replace_while_stopped=True)
            results["editedWhileRunning"] = scenario(
                args.worker.resolve(strict=True), Path(temp) / "live-edit", peer, False, edit_while_running=True)
        finally:
            peer.shutdown()
            thread.join()
    print(json.dumps(results, indent=2))
    assert results["batch"]["firstExit"] == 0, "The ordinary batch did not stop cleanly"
    assert results["editedWhileRunning"]["firstExit"] == 0, "The edited batch did not stop cleanly"
    for name in ("temporarilyUnavailable", "replacementsWhileStopped"):
        unavailable = results[name]
        assert unavailable["firstExit"] == 0 or (unavailable["firstExit"] == 1 and unavailable["firstStderr"]), (
            "The unavailable peer produced an unexplained process exit", name, unavailable["firstExit"])
    missing = [name for name, case in results.items() if not case["allExpectedBytesReceivedOnce"]]
    assert not missing, f"Successful upload receipts differ from the observed files in {', '.join(missing)}"


if __name__ == "__main__":
    main()

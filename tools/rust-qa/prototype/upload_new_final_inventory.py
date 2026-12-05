"""Check uploadNew arrivals between the final regular inventory and an ordinary watch exit."""
import argparse
from contextlib import closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

flow = runpy.run_path(str(Path(__file__).with_name("upload_new_stop.py")))
BEFORE = b"existing before watching"
ARRIVAL = b"arrived before orderly stop"
CONTROL = b"added under an active native watch after reopening"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def configure(worker, root, peer, source_count):
    roots = [root / f"source-{i:02}" for i in range(source_count)]
    for path in roots:
        path.mkdir()
    profile = root / "profile"
    args = [worker, "--profile", profile]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"

    def call(verb, draft=None):
        run = subprocess.run([*args, verb], input=json.dumps(draft) if draft else "", env=env,
                             text=True, capture_output=True, check=True, timeout=20)
        return json.loads(run.stdout)

    sources = [dict(path=str(p), mode="uploadNew", extensions=[".jpg"]) for p in roots]
    call("save", dict(call("describe"), apiKey=flow["flow"]["KEY"],
                      serverUrl=f"http://127.0.0.1:{peer.server_port}/api", allowInsecureHttp=True,
                      sources=sources, batchIntervalSeconds=120, maxBatchSize=1))
    return args, env, roots


def mappings(root):
    db_uri = (root / "profile/active/sync-state.db").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(db_uri, uri=True)) as db:
        return db.execute("SELECT relative_path,asset_id,direction,status FROM sync_entries ORDER BY relative_path").fetchall()


def scenario(worker, root, peer, eof, old_gap):
    args, env, roots = configure(worker, root, peer, 17)
    media = roots[-1]
    (media / "existing.jpg").write_bytes(BEFORE)
    stage = len(peer.receipts)
    with flow["monitoring"](args, env) as (proc, reports):
        initial = flow["wait_report"](reports, lambda r: r["unchanged"] == 1 and not r["pending"])
        assert not initial["failed"] and (initial["nativeWatchSources"], initial["periodicOnlySources"]) == (16, 1)
        for name, data in [("arrival", ARRIVAL), ("replaced", b"before replacement"),
                           ("edited", b"before editing"), ("removed", b"removed while stopped")]:
            (media / (name + ".jpg")).write_bytes(data)
        # Equally settled files in the 17th source cannot wake this worker through the first 16.
        started = time.monotonic()
        if eof:
            proc.stdin.close()
        else:
            proc.stdin.write("stop\n")
            proc.stdin.flush()
        assert proc.wait(timeout=15) == 0, proc.stderr.read()
        stopped = time.monotonic() - started
        assert peer.receipts[stage:] == [] and mappings(root) == []

    for name in ("replaced", "edited"):
        path = media / (name + ".jpg")
        previous = path.stat()
        updated = b"x" * previous.st_size
        if name == "replaced":
            other = root / "new-object.jpg"
            other.write_bytes(updated)
            assert not other.samefile(path)
            other.replace(path)
        else:
            path.write_bytes(updated)
            assert os.path.samestat(previous, path.stat())
        os.utime(path, ns=(previous.st_atime_ns, previous.st_mtime_ns))
    (media / "removed.jpg").unlink()
    (media / "offline.jpg").write_bytes(b"added during downtime")

    expected = [] if old_gap else [(201, ARRIVAL)]
    expected_rows = [] if old_gap else [("arrival.jpg", digest(ARRIVAL), 0, 0)]
    with flow["monitoring"](args, env) as (proc, reports):
        flow["wait_report"](reports, lambda r: not r["pending"] and not r["failed"])
        assert peer.receipts[stage:] == expected, ("restart requests", peer.receipts[stage:])
        assert mappings(root) == expected_rows
        # Prove the reopened worker still admits a real arrival through its native source.
        (roots[0] / "control.jpg").write_bytes(CONTROL)
        flow["wait_report"](reports, lambda r: r["uploaded"] == 1 and not r["failed"])
        assert flow["stop"](proc) == 0
    with flow["monitoring"](args, env) as (proc, reports):
        flow["wait_report"](reports, lambda r: not r["pending"] and not r["failed"])
        assert flow["stop"](proc) == 0
    assert peer.receipts[stage:] == [*expected, (201, CONTROL)]
    assert mappings(root) == [*expected_rows, ("control.jpg", digest(CONTROL), 0, 0)]
    assert (media / "arrival.jpg").read_bytes() == ARRIVAL and (media / "existing.jpg").read_bytes() == BEFORE
    assert (media / "offline.jpg").read_bytes() == b"added during downtime" and not (media / "removed.jpg").exists()
    for name, length in (("replaced", len(b"before replacement")), ("edited", len(b"before editing"))):
        assert (media / (name + ".jpg")).read_bytes() == b"x" * length
    return {"nativeSources": 16, "periodicOnlySources": 1, "batchSeconds": 120,
            "firstStopSeconds": round(stopped, 3), "attemptsBeforeFirstStopReturned": 0,
            "resumedArrivalTransfers": len(expected), "duplicateTransfersAfterRestart": 0,
            "excludedExistingOfflineReplacedEditedAndRemoved": True, "nativeControlTransfers": 1}


def unavailable_source(worker, root, peer, old_gap):
    # Include the synthetic key in the path so this exercises diagnostic redaction.
    key = flow["flow"]["KEY"]
    root = root / key
    root.mkdir()
    args, env, roots = configure(worker, root, peer, 18)
    unavailable, healthy = roots[-2:]
    reported_path = str(unavailable).replace(key, "[redacted]")
    held = root / "detached-source"
    (unavailable / "before.jpg").write_bytes(BEFORE)
    stage = len(peer.receipts)
    with flow["monitoring"](args, env) as (proc, reports):
        baseline = flow["wait_report"](reports, lambda r: r["unchanged"] == 1 and not r["pending"])
        assert not baseline["failed"] and (baseline["nativeWatchSources"], baseline["periodicOnlySources"]) == (16, 2)
        # A Linux directory can be detached while the worker still has its original handle.
        # Put the unavailable source first so an early return would lose the following healthy arrival.
        unavailable.rename(held)
        (healthy / "healthy.jpg").write_bytes(ARRIVAL)
        (held / "outside.jpg").write_bytes(b"added to the detached directory")
        status = flow["stop"](proc)
        stderr = proc.stderr.read()
        assert not peer.receipts[stage:] and mappings(root) == []
        if old_gap:
            assert status == 0
        else:
            assert status == 1 and reported_path in stderr and key not in stderr, (status, stderr)
    held.rename(unavailable)
    # Keep one private profile, account and SQLite store across the failed shutdown and both restarts.
    expected = [] if old_gap else [(201, ARRIVAL)]
    expected_rows = [] if old_gap else [("healthy.jpg", digest(ARRIVAL), 0, 0)]
    for _ in range(2):
        with flow["monitoring"](args, env) as (proc, reports):
            flow["wait_report"](reports, lambda r: not r["pending"] and not r["failed"])
            assert flow["stop"](proc) == 0
        assert peer.receipts[stage:] == expected and mappings(root) == expected_rows
    assert (healthy / "healthy.jpg").read_bytes() == ARRIVAL
    assert (unavailable / "before.jpg").read_bytes() == BEFORE
    assert (unavailable / "outside.jpg").read_bytes() == b"added to the detached directory"
    return {"firstStopExit": status, "diagnosticIdentifiedUnavailableSource": reported_path in stderr,
            "attemptsBeforeFirstStopReturned": 0, "healthySourceTransfersAfterRestart": len(expected),
            "detachedSourceTransfers": 0, "duplicateTransfersAfterRestart": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--expect-old-gap", action="store_true", help="Verify that 14ffc19 misses the final arrival")
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    with worker.open("rb") as stream:
        result = {"workerSha256": hashlib.file_digest(stream, "sha256").hexdigest(), "oldBaseline": args.expect_old_gap}
    with ThreadingHTTPServer(("127.0.0.1", 0), flow["UploadPeer"]) as peer:
        peer.receipts, peer.reject = [], threading.Event()
        server = threading.Thread(target=peer.serve_forever)
        server.start()
        try:
            for name in ("stopCommand", "endOfInput"):
                with tempfile.TemporaryDirectory() as work:
                    result[name] = scenario(worker, Path(work), peer, name == "endOfInput", args.expect_old_gap)
            if sys.platform.startswith("linux"):
                with tempfile.TemporaryDirectory() as work:
                    result["unavailableLinuxSource"] = unavailable_source(worker, Path(work), peer, args.expect_old_gap)
        finally:
            peer.shutdown()
            server.join()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

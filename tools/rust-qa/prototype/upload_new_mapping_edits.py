"""Reopen an uploadNew edit when an old mapping is busy or reassigned.

Run on Linux with python3 -IB and an extracted worker. An NTFS guest can
call run(worker, root=...) to place every profile on its test volume.
The 38ed921d Linux worker retained the previous ID in the first three cases.
The first mapping fix required a restart to recover the rejected-live edit.
"""
import argparse
from contextlib import closing
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upload_new_stop as watch
from upload_new_final_inventory import digest
from upload_new_held_edits import write


CASES = ("locked", "locked-stop", "album", "rejected-live")
BOTH_ORDERS = CASES + ("owner-first",)
STAMP = 1700000000
QUERY = ("SELECT relative_path,asset_id,direction,status,album_name,rowid,last_synchronized_at_utc "
         "FROM sync_entries ORDER BY relative_path")


class MappingPeer(watch.AlbumPeer):
    albums = {"one": "A"}

    def respond(self, code, data):
        if code == 503 or (code == 201 and data["id"] == digest(b"sent")):
            self.server.received.set()
            if not self.server.release.wait(35):
                return super().respond(503, {})
        return super().respond(code, data)


def refuse_batch(db, peer, reports, previous, stop_while_locked):
    """Block the lookup of live.jpg while returning a 503 for gate.jpg."""
    with closing(sqlite3.connect(db.as_uri() + "?mode=rw", uri=True)) as locker:
        assert locker.execute("PRAGMA journal_mode").fetchone() == ("delete",)
        locker.execute("BEGIN EXCLUSIVE")
        try:
            peer.reject.clear()
            peer.release.set()
            report = watch.wait_report(reports, lambda r: r["failed"] >= 2)
            assert report["operation"] == dict(direction="upload", processed=2, total=2), report
            assert report["failed"] == 2 and not report["uploaded"], report
            assert any("gate.jpg" in e and "503" in e for e in report["errors"]), report
            assert any("live.jpg" in e and "SQLite database is busy" in e for e in report["errors"]), report
            if stop_while_locked is not None:
                # Final inventory must preserve the edit even if the old row is still unavailable.
                watch.stop(stop_while_locked)
            assert locker.execute(QUERY).fetchall() == previous and not locker.total_changes
        finally:
            locker.execute("ROLLBACK")
    return dict(processed=report["operation"]["processed"], failed=report["failed"],
                gateStatus=503, mappingBusy=True, lockedThroughStop=stop_while_locked is not None)


def rejected_live(argv, env, peer, db, path, call, rows):
    """A same-stamp edit must get its own attempt in the original watcher."""
    with watch.monitoring(argv, env) as (proc, reports):
        initial = watch.wait_report(reports, lambda r: r["unchanged"] == 1 and not r["pending"])
        assert not initial["failed"] and not peer.receipts
        peer.reject.set()
        peer.release.set()
        write(path, b"sent", STAMP)
        refused = watch.wait_report(reports, lambda r: r["failed"] == 1)
        assert not refused["pending"] and not refused["uploaded"], refused
        assert any("503" in e and path.name in e for e in refused["errors"]), refused
        assert peer.receipts == [(503, b"sent")] and not rows()
        with closing(sqlite3.connect(db.as_uri() + "?mode=rw", uri=True)) as locker:
            assert locker.execute("PRAGMA journal_mode").fetchone() == ("delete",)
            locker.execute("BEGIN EXCLUSIVE")
            try:
                peer.reject.clear()
                before = path.stat()
                write(path, b"edit", STAMP)
                after = path.stat()
                assert os.path.samestat(before, after) and before.st_mtime_ns == after.st_mtime_ns
                assert before.st_size == after.st_size and path.read_bytes() == b"edit"
                busy = watch.wait_report(reports, lambda r: any("SQLite database is busy" in e for e in r["errors"]))
                assert busy["failed"] == 1 and not busy["uploaded"], busy
                assert not locker.total_changes and not locker.execute(QUERY).fetchall()
                assert peer.receipts == [(503, b"sent")]
            finally:
                locker.execute("ROLLBACK")

        # Preserve evidence across restart if the old failure survives three inventories.
        stale = 0

        def settled(report):
            nonlocal stale
            if not report["pending"] and any("503" in e for e in report["errors"]):
                stale += 1
            return stale >= 3 or (report["uploaded"] and not report["pending"])

        live = watch.wait_report(reports, settled)
        assert proc.poll() is None
        before_stop = rows()
        received = list(peer.receipts)
        status = watch.stop(proc)
        assert status == 0, (status, proc.stderr.read())
    after_stop = rows()
    expected = [(503, b"sent"), (201, b"edit")]
    passed = live["uploaded"] == 1 and not live["failed"] and received == expected
    passed &= [r[:5] for r in before_stop] == [(path.name, digest(b"edit"), 0, 0, "")] and after_stop == before_stop
    scans = []
    for _ in range(2):
        report = call("scan")
        current = rows()
        assert not (report["failed"] or report["pending"] or report["downloaded"]), report
        passed &= report["uploaded"] == 0 and current == before_stop and peer.receipts == expected
        scans.append(dict(uploaded=report["uploaded"], mappings=current, assignments=list(peer.assignments)))
    assert path.read_bytes() == b"edit" and not peer.assignments
    return dict(passed=passed, nativeWatchSources=initial["nativeWatchSources"],
                periodicOnlySources=initial["periodicOnlySources"], stopExit=status,
                barrier=dict(rejectedStatus=503, mappingBusy=True, pending=busy["pending"]),
                staleReports=stale, beforeStop=before_stop, afterStop=after_stop, scans=scans,
                receivedBeforeStop=[(code, body.decode("ascii")) for code, body in received],
                received=[(code, body.decode("ascii")) for code, body in peer.receipts])


def trial(worker, area, peer, case):
    media = area / "media"
    media.mkdir()
    baseline = media / "baseline.jpg"
    baseline.write_bytes(b"offline")
    path = media / "live.jpg"
    gate = media / "gate.jpg"
    profile = area / "profile"
    db = profile / "active/sync-state.db"
    argv = [worker, "--profile", profile]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env.update(HOME=str(area), NO_PROXY="127.0.0.1")

    def call(verb, draft=None):
        output = subprocess.run([*argv, verb], env=env, input=json.dumps(draft) if draft else "",
                                text=True, capture_output=True, check=True, timeout=30)
        return json.loads(output.stdout)

    def rows():
        with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as reader:
            return reader.execute(QUERY).fetchall()

    locked = case in ("locked", "locked-stop")
    draft = dict(call("describe"), apiKey=watch.flow["KEY"], allowInsecureHttp=True,
                 serverUrl=f"http://127.0.0.1:{peer.server_port}/api", maxBatchSize=2,
                 batchIntervalSeconds=1, transferOrder="oldestFirst", maxAttempts=1,
                 sources=[dict(path=str(media), mode="uploadNew", extensions=[".jpg"])])
    saved = call("save", draft)
    source, = saved["sources"]
    assert source["mode"] == "uploadNew" and not source["albumName"] and not source["deleteAfterUpload"]
    assert saved["maxBatchSize"] == 2 and saved["transferOrder"] == "oldestFirst" and saved["maxAttempts"] == 1
    if case == "rejected-live":
        result = rejected_live(argv, env, peer, db, path, call, rows)
        assert baseline.read_bytes() == b"offline"
        return result
    expected = [(201, b"prev"), (503, b"gate") if locked else (201, b"sent")]
    barrier = None
    with watch.monitoring(argv, env) as (proc, reports):
        initial = watch.wait_report(reports, lambda r: r["unchanged"] == 1 and not r["pending"])
        assert not initial["failed"] and not peer.receipts
        write(path, b"prev", STAMP)
        watch.wait_report(reports, lambda r: r["uploaded"] == 1 and not r["pending"])
        previous = rows()
        assert peer.receipts == [(201, b"prev")]
        assert len(previous) == 1 and previous[0][:5] == (path.name, digest(b"prev"), 0, 0, "")
        before = path.stat()
        if locked:
            # The older gate must occupy the first slot in the same two-file batch.
            peer.reject.set()
            write(gate, b"gate", STAMP + 1)
        write(path, b"sent", STAMP + 2)
        assert peer.received.wait(20) and peer.receipts == expected, peer.receipts
        assert rows() == previous and path.read_bytes() == b"sent"
        write(path, b"edit", STAMP)
        after = path.stat()
        assert os.path.samestat(before, after) and before.st_mtime_ns == after.st_mtime_ns
        assert after.st_size == before.st_size and path.read_bytes() == b"edit"
        if locked:
            barrier = refuse_batch(db, peer, reports, previous, proc if case == "locked-stop" else None)
            status = proc.returncode if case == "locked-stop" else watch.stop(proc)
        else:
            proc.stdin.write("stop\n")
            proc.stdin.flush()
            peer.release.set()
            status = proc.wait(timeout=25)
        assert status == 0, (status, proc.stderr.read())
    after_stop = rows()
    assert after_stop == previous and peer.receipts == expected and not peer.assignments
    if not locked:
        # A newly configured source sees a baseline while the original still owns the edit.
        draft = call("describe")
        assert draft["sources"] == [source]
        draft["sources"].insert(1 if case == "owner-first" else 0, dict(source, albumName="A"))
        assert call("save", draft)["sources"] == draft["sources"]
        assert call("describe")["sources"] == draft["sources"]
    after_save = rows()
    assert after_save == previous and peer.receipts == expected and not peer.assignments

    resumed = [b"edit", b"gate"] if locked else [b"edit"]
    expected += [(201, body) for body in resumed]
    target = [(path.name, digest(b"edit"), 0, 0)]
    if locked:
        target.insert(0, (gate.name, digest(b"gate"), 0, 0))
    scans = []
    passed = True
    for count in (len(resumed), 0):
        report = call("scan")
        current = rows()
        assert not (report["failed"] or report["pending"] or report["downloaded"]), report
        passed &= report["uploaded"] == count and peer.receipts == expected
        passed &= [row[:4] for row in current] == target
        if not locked:
            # The first scan must assign the edit. A second scan may repeat the same assignment.
            passed &= set(peer.assignments) == {("one", digest(b"edit"))}
        scans.append(dict(uploaded=report["uploaded"], mappings=current, assignments=list(peer.assignments)))
    assert path.read_bytes() == b"edit" and baseline.read_bytes() == b"offline"
    if locked:
        assert gate.read_bytes() == b"gate" and not peer.assignments
    return dict(passed=passed, nativeWatchSources=initial["nativeWatchSources"],
                periodicOnlySources=initial["periodicOnlySources"], barrier=barrier, stopExit=status, previous=previous,
                afterStop=after_stop, afterSave=after_save, scans=scans,
                received=[(code, body.decode("ascii")) for code, body in peer.receipts])


def run(worker, cases=CASES, *, root=None):
    if not __debug__:
        raise ValueError("The uploadNew observer requires enabled assertions.")
    results = dict(workerSha256=digest(worker.read_bytes()), cases={})
    for case in cases:
        with ThreadingHTTPServer(("127.0.0.1", 0), MappingPeer) as peer, tempfile.TemporaryDirectory(dir=root) as work:
            peer.receipts, peer.assignments, peer.reject = [], [], threading.Event()
            peer.received, peer.release = threading.Event(), threading.Event()
            server = threading.Thread(target=peer.serve_forever)
            server.start()
            try:
                results["cases"][case] = trial(worker, Path(work), peer, case)
            finally:
                peer.release.set()
                peer.shutdown()
                server.join()
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--case", choices=BOTH_ORDERS)
    args = parser.parse_args()
    if not __debug__ or sys.platform != "linux":
        parser.error("Use Linux with assertions enabled, or the Windows guest observer")
    result = run(args.worker.resolve(strict=True), [args.case] if args.case else CASES)
    print(json.dumps(result, indent=2))
    missed = [case for case, evidence in result["cases"].items() if not evidence["passed"]]
    if missed:
        sys.exit("Upload or mapping mismatch in " + ", ".join(missed))


if __name__ == "__main__":
    main()

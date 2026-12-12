"""Observe real filesystem wakeups, recursive coverage and periodic fallback in the worker."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import queue
import re
import runpy
import subprocess
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer

flow = runpy.run_path(str(Path(__file__).with_name("worker_flow.py")))


class Monitor:
    def __init__(self, worker, profile, sources, interval, peer, *, batch_size=1):
        self.argv = [str(worker), "--profile", str(profile)]
        self.env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
        self.env["NO_PROXY"] = "127.0.0.1"
        draft = dict(self.call("describe"), serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                     allowInsecureHttp=True, apiKey=flow["KEY"], batchIntervalSeconds=interval, maxBatchSize=batch_size,
                     sources=sources)
        self.call("save", draft)
        self.reports = queue.Queue()
        self.child = subprocess.Popen([*self.argv, "watch"], stdin=subprocess.PIPE,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      text=True, env=self.env)
        threading.Thread(target=self.read, daemon=True).start()

    def call(self, verb, draft=None):
        raw = subprocess.run([*self.argv, verb], env=self.env, check=True, capture_output=True,
                             text=True, input=json.dumps(draft) if draft else "", timeout=20)
        return json.loads(raw.stdout)

    def read(self):
        for line in self.child.stdout:
            self.reports.put(json.loads(line))
        self.reports.put(None)

    def wait(self, accept, deadline=12, *, allow_errors=False):
        end = time.monotonic() + deadline
        while True:
            report = self.reports.get(timeout=max(0, end - time.monotonic()))
            if report is None:
                raise AssertionError(self.child.stderr.read())
            assert allow_errors or not report["failed"], report
            if accept(report):
                return report

    def stop(self, *, eof):
        if not eof:
            self.child.stdin.write("stop\n")
            self.child.stdin.flush()
        self.child.stdin.close()
        assert self.child.wait(timeout=10) == 0, self.child.stderr.read()

    def close(self):
        if self.child.poll() is None:
            self.child.kill()
            self.child.wait()


def source(path, tree):
    return dict(path=str(path), mode="uploadAll", includeSubdirectories=tree,
                extensions=[".jpg"], excludeDirectories=["excluded/**", "excluded"])


def observed_worker(worker, temp, peer):
    tree, flat = temp / "tree", temp / "flat"
    old_dir = tree / "already here/deep"
    old_dir.mkdir(parents=True)
    (tree / "excluded").mkdir()
    (flat / "ignored").mkdir(parents=True)
    monitor = Monitor(worker, temp / "watch-profile", [source(tree, True), source(flat, False)], 90, peer)
    try:
        initial = monitor.wait(lambda r: r["pending"] == 0)
        assert (initial["nativeWatchSources"], initial["periodicOnlySources"]) == (2, 0), initial
        registrations = initial["nativeWatchRegistrations"]
        assert registrations == 2, initial
        started = time.monotonic()
        (old_dir / "deep.jpg").write_bytes(b"first synthetic media")
        first = monitor.wait(lambda r: r["uploaded"] == 1)
        elapsed = time.monotonic() - started
        assert first["nativeWatchRegistrations"] == registrations and elapsed < 12
        (flat / "ignored/never.jpg").write_bytes(b"unselected flat descendant")
        (tree / "excluded/never.jpg").write_bytes(b"excluded media")
        (flat / "direct.jpg").write_bytes(b"second synthetic media")
        direct = monitor.wait(lambda r: r["uploaded"] == 1)
        assert direct["nativeWatchRegistrations"] == registrations
        # Create a whole tree in one burst. A second change well after discovery must still wake the worker.
        fresh = tree / "added/nested"
        fresh.mkdir(parents=True)
        (fresh / "third.jpg").write_bytes(b"immediate synthetic media")
        third = monitor.wait(lambda r: r["uploaded"] == 1 and r["nativeWatchSources"] == 2)
        if os.name == "nt":
            assert third["nativeWatchRegistrations"] == registrations
        else:
            assert third["nativeWatchRegistrations"] > registrations
        time.sleep(1.25)
        while True:
            try:
                extra = monitor.reports.get_nowait()
            except queue.Empty:
                break
            assert extra is not None and not extra["pending"] and not extra["failed"]
        for idx in range(32):
            (fresh / "not-media.tmp").write_bytes(bytes([idx]))
        (fresh / "fourth.jpg").write_bytes(b"later synthetic media")
        fourth = monitor.wait(lambda r: r["uploaded"] == 1)
        assert fourth["nativeWatchRegistrations"] == third["nativeWatchRegistrations"]
        assert peer.uploads == [b"first synthetic media", b"second synthetic media",
                                b"immediate synthetic media", b"later synthetic media"]
        monitor.stop(eof=False)
    finally:
        monitor.close()
    # Successful restart and rename mean the original handles and writer lock were released.
    assert monitor.call("describe")["hasApiKey"]
    tree.rename(temp / "closed tree")
    return {"intervalSeconds": 90, "existingNestedUploadSeconds": round(elapsed, 3),
            "steadyRegistrationCount": registrations, "afterTreeChange": third["nativeWatchRegistrations"],
            "flatAndExcludedFilesPreserved": True, "lateNestedUpload": True, "explicitStopReleasedTree": True}


def limited_worker(worker, temp, peer):
    roots = [temp / f"source-{i:02}" for i in range(17)]
    for root in roots:
        root.mkdir()
    monitor = Monitor(worker, temp / "limit-profile", [source(p, False) for p in roots], 2, peer)
    try:
        initial = monitor.wait(lambda r: r["pending"] == 0)
        assert (initial["nativeWatchSources"], initial["periodicOnlySources"]) == (16, 1), initial
        before = list(peer.uploads)
        (roots[-1] / "periodic.jpg").write_bytes(b"scan-only original")
        final = monitor.wait(lambda r: r["uploaded"] == 1)
        assert final["nativeWatchRegistrations"] == 16
        assert peer.uploads == [*before, b"scan-only original"]
        monitor.stop(eof=True)
    finally:
        monitor.close()
    return {"nativeSources": 16, "periodicOnlySources": 1, "periodicUpload": True, "eofReleasedWriter": True}


def directory_budget(worker, temp, peer):
    media = temp / "large tree"
    media.mkdir()
    children = [media / f"child-{i:03}" for i in range(256)]
    for child in children:
        child.mkdir()
    monitor = Monitor(worker, temp / "tree-budget-profile", [source(media, True)], 2, peer)
    try:
        first = monitor.wait(lambda r: r["pending"] == 0)
        expected = int(os.name == "nt")
        assert (first["nativeWatchSources"], first["periodicOnlySources"]) == (expected, 1 - expected), first
        if os.name != "nt":
            assert any("tree limit" in warning for warning in first["nativeWatchWarnings"])
        (children[0] / "always.jpg").write_bytes(b"large tree media")
        monitor.wait(lambda r: r["uploaded"] == 1)
        assert peer.uploads[-1] == b"large tree media"
        for child in children[1:]:
            child.rmdir()
        windows_recovery = {}
        if os.name == "nt":
            # A scan already enumerating those directories can meet a removed entry.
            # Only that exact source and Win32 status are eligible for this observation.
            prior_uploads = peer.uploads.copy()
            sentinel = b"new payload after trimming the Windows directory tree"
            (children[0] / "trimmed-tree.jpg").write_bytes(sentinel)
            transient_errors = []

            def received_sentinel(report):
                assert (report["nativeWatchSources"], report["nativeWatchRegistrations"],
                        report["periodicOnlySources"]) == (1, 1, 0), report
                if report["failed"]:
                    assert report["failed"] == 1 and len(report["errors"]) == 1, report
                    message = report["errors"][0]
                    assert message.startswith(f"{media}: ") and message.endswith("(os error 2)"), report
                    assert not report["uploaded"] and not report["downloaded"], report
                    transient_errors.append(message)
                    return False
                return report["uploaded"] == 1

            monitor.wait(received_sentinel, deadline=15, allow_errors=True)
            assert peer.uploads == [*prior_uploads, sentinel]
            settled = monitor.wait(lambda r: not r["pending"] and r["unchanged"] >= 2, deadline=10)
            assert (settled["nativeWatchSources"], settled["nativeWatchRegistrations"],
                    settled["periodicOnlySources"], settled["uploaded"]) == (1, 1, 0, 0), settled
            assert not settled["errors"] and not settled["nativeWatchWarnings"], settled
            windows_recovery = {"transientRemovalErrors": transient_errors,
                                "postTrimPayloadSha256": hashlib.sha256(peer.uploads[-1]).hexdigest(),
                                "settledUnchanged": settled["unchanged"], "originalRootRegistrations": 1}
        else:
            recovered = monitor.wait(lambda r: r["nativeWatchSources"] == 1)
            assert recovered["nativeWatchRegistrations"] == 1
            original = {media.stat().st_ino, children[0].stat().st_ino}
            assert original <= registered_inodes(monitor.child.pid)
            for child in children[1:]:
                child.mkdir()
            monitor.wait(lambda r: r["periodicOnlySources"] == 1 and any(
                "tree limit" in message for message in r["nativeWatchWarnings"]))
            assert not original & registered_inodes(monitor.child.pid)
        monitor.stop(eof=True)
    finally:
        monitor.close()
    return {"directoriesIncludingRoot": 257, "initialNative": expected,
            "allMediaObserved": True, "nativeAfterReducingTree": True,
            "retiredOverLimitRegistration": os.name != "nt", **windows_recovery}


def unavailable_worker(worker, temp, peer):
    media = temp / "ordinary source"
    media.mkdir()
    monitor = Monitor(worker, temp / "unavailable-profile", [source(media, False)], 2, peer)
    try:
        first = monitor.wait(lambda r: r["pending"] == 0)
        assert (first["nativeWatchSources"], first["periodicOnlySources"]) == (0, 1), first
        assert first["nativeWatchWarnings"], first
        (media / "new.jpg").write_bytes(b"provider unavailable")
        monitor.wait(lambda r: r["uploaded"] == 1)
        assert peer.uploads == [b"provider unavailable"]
        monitor.stop(eof=False)
    finally:
        monitor.close()
    return {"nativeSources": 0, "periodicOnlySources": 1, "periodicUpload": True,
            "providerDiagnostics": first["nativeWatchWarnings"]}


def registered_inodes(pid):
    found = set()
    for entry in (Path("/proc") / str(pid) / "fdinfo").iterdir():
        try:
            info = entry.read_text()
        except FileNotFoundError:
            continue
        found.update(int(value, 16) for value in re.findall(r"^inotify wd:\w+ ino:([0-9a-f]+) ", info, re.M))
    return found


def detached_root(worker, temp, peer):
    ancestor, detached, sentinel = temp / "parent", temp / "detached", temp / "sentinel"
    root = ancestor / "watched"
    (root / "nested").mkdir(parents=True)
    sentinel.mkdir()
    media_inodes = {root.stat().st_ino, (root / "nested").stat().st_ino}
    alive = sentinel.stat().st_ino
    monitor = Monitor(worker, temp / "replacement-profile", [source(root, True), source(sentinel, False)], 90, peer)
    try:
        monitor.wait(lambda r: r["nativeWatchSources"] == 2)
        assert media_inodes | {alive} <= registered_inodes(monitor.child.pid)
        before = list(peer.uploads)
        ancestor.rename(detached)
        root.mkdir(parents=True)
        (root / "replacement.jpg").write_bytes(b"unauthorized replacement")
        (sentinel / "wake.tmp").write_bytes(b"wake full inventory")
        loss = monitor.wait(lambda r: r["failed"] > 0, allow_errors=True)
        remaining = registered_inodes(monitor.child.pid)
        assert (loss["nativeWatchSources"], loss["periodicOnlySources"]) == (1, 1), {
            "report": loss, "detachedKernelWatches": len(media_inodes & remaining),
            "sentinelArmed": alive in remaining}
        assert not media_inodes & remaining and alive in remaining, remaining
        # Discard any final hints queued before retirement; the detached tree cannot wake a new scan.
        while True:
            try:
                monitor.reports.get(timeout=0.65)
            except queue.Empty:
                break
        (detached / "watched/nested/return.jpg").write_bytes(b"restored root media")
        for value in range(6):
            (detached / "watched/ignored.tmp").write_bytes(bytes([value]))
            time.sleep(0.1)
        try:
            unexpected = monitor.reports.get(timeout=0.9)
        except queue.Empty:
            pass
        else:
            raise AssertionError(f"Detached tree woke the worker: {unexpected}")
        assert before == peer.uploads
        ancestor.rename(temp / "preserved replacement")
        detached.rename(ancestor)
        time.sleep(5.1)
        (sentinel / "wake.tmp").write_bytes(b"retry original")
        recovered = monitor.wait(lambda r: r["uploaded"] == 1 and r["nativeWatchSources"] == 2)
        assert recovered["nativeWatchRegistrations"] == 3
        assert media_inodes | {alive} <= registered_inodes(monitor.child.pid)
        assert peer.uploads == [*before, b"restored root media"]
        assert (temp / "preserved replacement/watched/replacement.jpg").read_bytes() == b"unauthorized replacement"
        monitor.stop(eof=False)
    finally:
        monitor.close()
    return {"retiredKernelWatches": len(media_inodes), "sentinelRemainedArmed": True,
            "detachedActivitySilent": True, "replacementPreserved": True, "originalRegistrationRecovered": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--expect-no-native", action="store_true",
                        help="Observe periodic transfer on a host with an already unavailable provider.")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), flow["Peer"]) as peer, tempfile.TemporaryDirectory() as temporary:
        peer.uploads = []
        peer.rejected_key_requests = 0
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            worker, root = args.worker.resolve(), Path(temporary)
            if args.expect_no_native:
                results = {"unavailable": unavailable_worker(worker, root, peer)}
            else:
                results = {"native": observed_worker(worker, root, peer),
                           "fallback": limited_worker(worker, root, peer)}
                if os.name != "nt":
                    results["detachedRoot"] = detached_root(worker, root, peer)
                results["largeTree"] = directory_budget(worker, root, peer)
            print(json.dumps(results, indent=2))
        finally:
            peer.shutdown()
            thread.join()


if __name__ == "__main__":
    main()

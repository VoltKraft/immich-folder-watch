"""Observe uploadNew work across a normal watcher stop and a separate process restart."""
import argparse
from collections import Counter
from contextlib import contextmanager
import email
from email import policy
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import runpy
import subprocess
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
        part, = [p for p in message.iter_parts() if p.get_param("name", header="content-disposition") == "assetData"]
        data = part.get_payload(decode=True)
        status = 503 if self.server.reject.is_set() else 201
        self.server.receipts.append((status, data))
        return self.respond(status, {"id": hashlib.sha256(data).hexdigest()} if status == 201 else {})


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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as temp, ThreadingHTTPServer(("127.0.0.1", 0), UploadPeer) as peer:
        peer.reject = threading.Event()
        peer.receipts = []
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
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

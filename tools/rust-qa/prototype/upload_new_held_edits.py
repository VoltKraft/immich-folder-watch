"""Reopen uploadNew edits with stale transfer history or a terminated batch."""
import argparse
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upload_new_stop as watch
from upload_new_final_inventory import digest, mappings


CASES = ("mapped", "interrupted", "committed", "remapped", "debounce", "rejected")


class HeldReplies(watch.UploadPeer):
    def respond(self, code, data):
        if code == 201:
            if data["id"] == digest(b"sent"):
                self.server.received.set()
                if not self.server.release.wait(30):
                    return super().respond(503, {})
            if data["id"] == digest(b"next") and not self.server.interrupted.is_set():
                self.server.second.set()
                self.server.interrupted.wait(30)
                return
        return super().respond(code, data)


def write(path, data, stamp):
    path.write_bytes(data)
    os.utime(path, (stamp, stamp))
    assert path.stat().st_mtime == stamp and path.stat().st_size == len(data)


def terminate_at_second(peer, proc):
    assert peer.second.wait(20), peer.receipts
    assert proc.poll() is None
    proc.kill()
    # Popen.kill uses TerminateProcess with exit code 1 on Windows.
    assert proc.wait(timeout=10) == (1 if os.name == "nt" else -signal.SIGKILL)
    peer.interrupted.set()


def trial(worker, area, peer, case):
    interrupt_first = case in ("interrupted", "committed")
    second_file = interrupt_first or case == "remapped"
    media = area / "media"
    media.mkdir()
    baseline = media / "baseline.jpg"
    baseline.write_bytes(b"offline")
    argv = [worker, "--profile", area / "profile"]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env.update(HOME=str(area), NO_PROXY="127.0.0.1")

    def call(verb, draft=None):
        output = subprocess.run([*argv, verb], env=env, input=json.dumps(draft) if draft else "",
                                text=True, capture_output=True, check=True, timeout=30)
        return json.loads(output.stdout)

    draft = dict(call("describe"), apiKey=watch.flow["KEY"], allowInsecureHttp=True,
                 serverUrl=f"http://127.0.0.1:{peer.server_port}/api", maxBatchSize=2 if second_file else 1,
                 batchIntervalSeconds=1, transferOrder="oldestFirst", maxAttempts=1,
                 sources=[dict(path=str(media), mode="uploadNew", includeSubdirectories=True, extensions=[".jpg"])])
    saved = call("save", draft)
    assert saved["sources"][0]["mode"] == "uploadNew" and saved["maxBatchSize"] == draft["maxBatchSize"]
    stamp = 1700000000
    path = media / "live.jpg"
    expected_before = []
    with watch.monitoring(argv, env) as (proc, reports):
        initial = watch.wait_report(reports, lambda r: r["unchanged"] == 1 and not r["pending"])
        assert not initial["failed"] and not peer.receipts
        if interrupt_first:
            # Atomically admit two originals into the same batch, ordered by mtime.
            stage = area / "staging"
            stage.mkdir()
            write(stage / "live.jpg", b"sent", stamp + 1)
            write(stage / "next.jpg", b"next", stamp + 2)
            stage.rename(media / "batch")
            path = media / "batch/live.jpg"
        else:
            write(path, b"prev", stamp)
            watch.wait_report(reports, lambda r: r["uploaded"] == 1 and not r["pending"])
            assert peer.receipts == [(201, b"prev")]
            expected_before = [("live.jpg", digest(b"prev"), 0, 0)]
            assert mappings(area) == expected_before
            if case == "rejected":
                peer.reject.set()
            write(path, b"sent", stamp + 1)
        if case == "debounce":
            watch.wait_report(reports, lambda r: r["pending"] == 1 and not r["failed"])
            assert peer.receipts == [(201, b"prev")]
        elif case == "rejected":
            watch.wait_report(reports, lambda r: r["failed"] == 1)
            assert peer.receipts == [(201, b"prev"), (503, b"sent")]
            peer.reject.clear()
        else:
            assert peer.received.wait(20), peer.receipts
        assert mappings(area) == expected_before
        if case == "committed":
            # The first response will commit while the two-entry queue may still
            # be on disk. Restart must never retransmit the confirmed original.
            expected_before = [(str(path.relative_to(media)), digest(b"sent"), 0, 0)]
        else:
            before = path.stat()
            write(path, b"edit", stamp)
            assert os.path.samestat(before, path.stat())
            assert path.stat().st_size == before.st_size and before.st_mtime == stamp + 1
        if interrupt_first:
            peer.release.set()
            terminate_at_second(peer, proc)
        else:
            if case == "remapped":
                write(media / "next.jpg", b"next", stamp + 2)
            proc.stdin.write("stop\n")
            proc.stdin.flush()
            peer.release.set()
            status = proc.wait(timeout=25)
            # The 503 belongs to the scan. Stop must still drain and save successfully.
            assert status == 0, (case, status, proc.stderr.read())
    assert mappings(area) == expected_before, mappings(area)
    arrivals = [(201, b"sent"), (201, b"next")] if interrupt_first else [(201, b"prev")]
    if not interrupt_first and case != "debounce":
        arrivals.append((503 if case == "rejected" else 201, b"sent"))
    assert peer.receipts == arrivals, peer.receipts
    live = b"sent" if case == "committed" else b"edit"
    expected = [(str(path.relative_to(media)), digest(live), 0, 0)]
    if case == "remapped":
        # A previous mapping had this size and timestamp. After the new edit
        # commits, an interrupted batch must recognize the newer receipt.
        with watch.monitoring(argv, env) as (proc, _):
            terminate_at_second(peer, proc)
        arrivals.extend([(201, b"edit"), (201, b"next")])
        assert peer.receipts == arrivals, peer.receipts
        assert mappings(area) == expected, mappings(area)
    resumed = [] if case in ("committed", "remapped") else [b"edit"]
    if second_file:
        resumed.append(b"next")
        next_path = path.with_name("next.jpg")
        expected.append((str(next_path.relative_to(media)), digest(b"next"), 0, 0))
    for count in (len(resumed), 0):
        report = call("scan")
        assert report["uploaded"] == count and not report["failed"] and not report["pending"], (
            case, report, peer.receipts, mappings(area))
        assert mappings(area) == expected, mappings(area)
    assert peer.receipts == arrivals + [(201, data) for data in resumed], peer.receipts
    assert path.read_bytes() == live and baseline.read_bytes() == b"offline"
    if second_file:
        assert next_path.read_bytes() == b"next"
    return dict(nativeWatchSources=initial["nativeWatchSources"], requests=len(peer.receipts),
                received=[data.decode("ascii") for _, data in peer.receipts],
                afterRestart=expected, repeatedUploads=0)


def run(worker, cases=CASES, *, root=None):
    """Keep each profile on the caller's test volume, including the offline NTFS guest."""
    if not __debug__:
        raise ValueError("The uploadNew observer requires enabled assertions.")
    result = dict(workerSha256=digest(worker.read_bytes()))
    for name in cases:
        with ThreadingHTTPServer(("127.0.0.1", 0), HeldReplies) as peer, tempfile.TemporaryDirectory(dir=root) as work:
            peer.receipts, peer.reject = [], threading.Event()
            peer.received, peer.release = threading.Event(), threading.Event()
            peer.second, peer.interrupted = threading.Event(), threading.Event()
            server = threading.Thread(target=peer.serve_forever)
            server.start()
            try:
                result[name] = trial(worker, Path(work), peer, name)
            finally:
                peer.release.set()
                peer.interrupted.set()
                peer.shutdown()
                server.join()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--case", choices=CASES)
    args = parser.parse_args()
    if not __debug__ or sys.platform != "linux":
        parser.error("Use Linux with assertions enabled, or the Windows guest observer")
    result = run(args.worker.resolve(strict=True), [args.case] if args.case else CASES)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

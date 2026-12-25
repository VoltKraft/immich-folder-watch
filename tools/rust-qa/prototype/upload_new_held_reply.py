"""Exercise uploadNew changes to a file while its original request awaits a response."""
import argparse
from hashlib import sha256
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upload_new_stop as watch
from upload_new_final_inventory import mappings


class HeldReply(watch.UploadPeer):
    def respond(self, code, data):
        if code == 201 and len(self.server.receipts) == 1:
            self.server.received.set()
            if not self.server.release.wait(30):
                return super().respond(503, {})
        return super().respond(code, data)


def trial(worker, area, peer, replace):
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
                 serverUrl=f"http://127.0.0.1:{peer.server_port}/api", maxBatchSize=1,
                 batchIntervalSeconds=1, sources=[dict(path=str(media), mode="uploadNew", extensions=[".jpg"])])
    assert call("save", draft)["sources"][0]["mode"] == "uploadNew"
    path = media / "live.jpg"
    with watch.monitoring(argv, env) as (proc, reports):
        initial = watch.wait_report(reports, lambda r: r["unchanged"] == 1 and not r["pending"])
        assert not initial["failed"] and not peer.receipts
        path.write_bytes(b"first")
        assert peer.received.wait(20) and not mappings(area)
        before = path.stat()
        target = area / "replacement" if replace else path
        target.write_bytes(b"final")
        os.utime(target, ns=(before.st_atime_ns, before.st_mtime_ns))
        if replace:
            target.replace(path)
        after = path.stat()
        assert os.path.samestat(before, after) != replace
        assert (after.st_size, after.st_mtime_ns) == (before.st_size, before.st_mtime_ns)
        # Stop with the original reply held. The next process must read the new bytes.
        proc.stdin.write("stop\n")
        proc.stdin.flush()
        peer.release.set()
        assert proc.wait(timeout=25) == 0
    assert peer.receipts == [(201, b"first")], peer.receipts
    rows = mappings(area)
    assert not rows, ("Stale mapping after the first response", rows)
    expected = [(path.name, sha256(b"final").hexdigest(), 0, 0)]
    for count in (1, 0):
        report = call("scan")
        assert report["uploaded"] == count and not report["failed"] and not report["pending"], report
        assert mappings(area) == expected
    assert peer.receipts == [(201, b"first"), (201, b"final")]
    assert path.read_bytes() == b"final" and baseline.read_bytes() == b"offline"
    return dict(nativeWatchSources=initial["nativeWatchSources"], requests=len(peer.receipts),
                afterRestart=expected, repeatedUploads=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    if not __debug__ or sys.platform != "linux":
        parser.error("Use Linux with assertions enabled")
    worker = args.worker.resolve(strict=True)
    result = dict(revision=worker.with_name("REVISION.txt").read_text().strip(),
                  workerSha256=sha256(worker.read_bytes()).hexdigest())
    for name in ("inPlace", "replacement"):
        with ThreadingHTTPServer(("127.0.0.1", 0), HeldReply) as peer, tempfile.TemporaryDirectory() as work:
            peer.receipts, peer.reject = [], threading.Event()
            peer.received, peer.release = threading.Event(), threading.Event()
            server = threading.Thread(target=peer.serve_forever)
            server.start()
            try:
                result[name] = trial(worker, Path(work), peer, name == "replacement")
            finally:
                peer.release.set()
                peer.shutdown()
                server.join()
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()

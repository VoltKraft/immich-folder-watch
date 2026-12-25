"""Observe completed attempts across real one-file batches in one ordinary watch session."""
import argparse
import json
import os
from pathlib import Path
import queue
import runpy
import subprocess
import tempfile
import threading
import time
from http.server import ThreadingHTTPServer

flow = runpy.run_path(str(Path(__file__).with_name("sync_flow.py")))


class Peer(flow["Peer"]):
    def do_POST(self):
        if self.path == "/api/assets":
            if len(self.server.uploads) == 1:
                # Make the intervening download old enough to pass local-file debounce.
                time.sleep(1)
            if self.server.fail_next:
                self.server.fail_next = False
                self.body()
                return self.reply(400, {})
            if not self.server.assets and not self.server.uploads:
                # A download will intervene between the first two upload batches.
                self.server.assets["remote"] = dict(name="remote.jpg", album="flat",
                                                    bytes=b"private remote original", trashed=False)
        super().do_POST()


def trial(worker, home, peer):
    media, mirror = home / "local", home / "mirror"
    media.mkdir()
    mirror.mkdir()
    for i in range(3):
        (media / f"local-{i}.jpg").write_bytes(bytes([i]))
    base = [worker, "--profile", str(home / "profile")]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    def call(action, data=None):
        p = subprocess.run([*base, action], input=json.dumps(data) if data else None,
                           text=True, capture_output=True, env=env, check=True, timeout=15)
        return json.loads(p.stdout)
    draft = dict(call("describe"), serverUrl=f"http://127.0.0.1:{peer.server_port}/api", apiKey=flow["KEY"],
                 allowInsecureHttp=True, batchIntervalSeconds=1, maxBatchSize=1, maxAttempts=1, sources=[
                     {"path": str(media), "mode": "uploadAll", "extensions": [".jpg"]},
                     {"path": str(mirror), "mode": "sync", "albumName": "Flat", "extensions": [".jpg"]}])
    call("save", draft)
    with subprocess.Popen([*base, "watch", "--progress"], env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True) as proc:
        lines = queue.Queue()
        def read():
            for line in proc.stdout:
                lines.put(json.loads(line))
            lines.put(None)
        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        active, summary = [], []
        def until(condition):
            end = time.monotonic() + 20
            while time.monotonic() < end:
                msg = lines.get(timeout=max(.01, end - time.monotonic()))
                assert msg is not None, proc.stderr.read()
                if transfer := msg.get("transfer"):
                    assert "operation" in transfer, f"No processed count on active {transfer['direction']}"
                    c = transfer["operation"]
                    assert c["direction"] == transfer["direction"] and 0 <= c["processed"] < c["total"]
                    active.append((Path(transfer["path"]).name, c["direction"], c["processed"], c["total"]))
                if "uploaded" in msg:
                    summary.append(msg)
                    if condition(msg):
                        return msg
            raise AssertionError("Worker did not reach the expected operation")
        try:
            end = until(lambda r: len(peer.uploads) == 3 and not r["pending"])
            files = [a for a in active if a[0].startswith("local-")]
            assert len(files) == 3 and [x[2] for x in files] == [0, 1, 2], active
            assert [x[3] for x in files] == [3, 3, 3], active
            pulls = [i for i, x in enumerate(active) if x[1] == "download"]
            assert pulls == [1] and active[1][2:] == (0, 1), active
            completed = {"direction": "upload", "processed": 3, "total": 3}
            assert end["operation"] == completed and not end["syncError"], end
            empty = until(lambda r: r["pending"] == 0 and r["uploaded"] == 0)
            assert empty["operation"] == completed
            peer.fail_next = True
            (media / "failed.jpg").write_bytes(b"rejected")
            error = until(lambda r: r["failed"] and r.get("syncError"))
            assert active[-1] == ("failed.jpg", "upload", 0, 1)
            assert error["operation"] == {"direction": "upload", "processed": 1, "total": 1}
            assert "failed.jpg" in error["syncError"], error
            (media / "failed.jpg").unlink()
            idle = until(lambda r: r["failed"] == 0 and not r["pending"])
            assert idle["syncError"] == error["syncError"] and idle["operation"] == error["operation"]
            (media / "new.jpg").write_bytes(b"new operation")
            new = until(lambda r: r["uploaded"] == 1)
            assert active[-1] == ("new.jpg", "upload", 0, 1) and new["syncError"] is None
            return {"uploadBatches": len(files), "activeProcessed": [x[2] for x in files], "total": 3,
                    "downloadBetweenUploadBatches": True, "failedAttemptCounted": True,
                    "emptyScanRetainedCountsAndError": True, "nextOperationStartedAtZero": True}
        finally:
            proc.stdin.write("stop\n")
            proc.stdin.flush()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
            reader.join(3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer:
        peer.assets, peer.albums = {}, {"flat": "Flat"}
        peer.broken = peer.fail_next = False
        peer.uploads, peer.originals, peer.trash, peer.details = [], [], [], []
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            print(json.dumps(trial(args.worker.resolve(), Path(tmp), peer), indent=2))
        finally:
            peer.shutdown()
            thread.join()


if __name__ == "__main__":
    main()

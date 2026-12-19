"""Verify that unavailable originals do not strand other downloads in the live worker."""
import argparse
from contextlib import closing
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import queue
import runpy
import sqlite3
import subprocess
import tempfile
import threading
import time


ordered = runpy.run_path(str(Path(__file__).with_name("download_order.py")))
asset = ordered["asset"]
FRESH = {
    "later": asset("one", "later.jpg", 2024),
    "earlier": asset("two", "earlier.jpg", 2022),
    "middle": asset("one", "middle.jpg", 2023),
}


class Peer(ordered["OrderedPeer"]):
    def do_GET(self):
        if not self.path.endswith("/original") or self.headers.get("x-api-key") != ordered["KEY"]:
            return super().do_GET()
        identifier = self.path.split("/")[3]
        peer = self.server
        if identifier in peer.missing:
            peer.originals.append(identifier)
            peer.events.append(("original", identifier))
            peer.failed.append(identifier)
            if len(peer.failed) == 3:
                # The next inventory now has three new originals across two sources.
                peer.assets = {**peer.assets, **FRESH}
            if peer.old and len(peer.failed) == 5:
                # Let the old worker finish after observing the blocked downloads.
                peer.missing.clear()
            return self.reply(404, {})
        peer.served.append(identifier)
        if identifier == "later" and not peer.old:
            peer.missing.discard("repairable")
        return super().do_GET()


def trial(worker, home, peer, old):
    first, second = home / "first", home / "second"
    session = ordered["Session"](worker, home, peer, [first, second], batch=1)
    peer.old = old
    peer.missing = {"offline", "repairable"}
    peer.failed, peer.served = [], []
    peer.assets = {"offline": asset("one", "offline.jpg", 2018),
                   "repairable": asset("two", "repairable.jpg", 2019)}
    outcome = {"repairable", *FRESH}
    if old:
        outcome.add("offline")
    reports = queue.Queue()
    with subprocess.Popen([*session.argv, "watch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, text=True, env=session.env) as child:
        def read():
            for line in child.stdout:
                reports.put(json.loads(line))
            reports.put(None)

        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        try:
            deadline = time.monotonic() + 40
            downloaded = 0
            while downloaded < len(outcome):
                report = reports.get(timeout=max(0, deadline - time.monotonic()))
                assert report is not None, child.stderr.read()
                assert report["downloaded"] <= 1 and report["uploaded"] == 0, report
                downloaded += report["downloaded"]
            child.stdin.write("stop\n")
            child.stdin.flush()
            assert child.wait(timeout=10) == 0, child.stderr.read()
        finally:
            if child.poll() is None:
                child.kill()
                child.wait()
            reader.join(2)

    requests = list(peer.originals)
    if old:
        assert requests[:5] == ["offline"] * 5, requests
        assert peer.served == ["offline", "repairable", "earlier", "middle", "later"], requests
    else:
        assert requests[:7] == ["offline", "repairable", "offline", "earlier", "middle", "later",
                                "repairable"], requests
        assert peer.served == ["earlier", "middle", "later", "repairable"], requests
        assert not (first / "offline.jpg").exists()
    # A limit on successes alone would allow unbounded failed requests in a single pass.
    batches = []
    for kind, identifier in peer.events:
        if (kind, identifier) == ("list", "one"):
            batches.append([])
        elif kind == "original":
            batches[-1].append(identifier)
    assert all(len(batch) <= 1 for batch in batches), batches
    assert not peer.uploads and not peer.trash
    database = home / "profile" / "active" / "sync-state.db"
    with closing(sqlite3.connect(database)) as db:
        rows = db.execute("SELECT asset_id, relative_path FROM sync_entries ORDER BY asset_id").fetchall()
    assert rows == [(key, peer.assets[key]["name"]) for key in sorted(outcome)], rows
    for key in outcome:
        original = peer.assets[key]
        folder = first if original["album"] == "one" else second
        assert (folder / original["name"]).read_bytes() == original["bytes"], key
    return {"oldControl": old, "attemptsPerPass": batches, "downloadedOriginals": peer.served,
            "savedMappings": rows, "workerPid": child.pid}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--old", action="store_true", help="Expect the previous starvation behavior")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer, tempfile.TemporaryDirectory() as temp:
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            print(json.dumps(trial(args.worker.resolve(strict=True), Path(temp), peer, args.old), indent=2))
        finally:
            peer.shutdown()
            thread.join()


if __name__ == "__main__":
    main()

"""Exercise global download ordering, overlaps and inventory races with the product worker."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import threading
from http.server import ThreadingHTTPServer

flow = runpy.run_path(str(Path(__file__).with_name("sync_flow.py")))
KEY = flow["KEY"]


class OrderedPeer(flow["Peer"]):
    def do_POST(self):
        if self.path != "/api/search/metadata":
            return super().do_POST()
        if self.headers.get("x-api-key") != KEY:
            return self.reply(401, {})
        query = json.loads(self.body())
        album = None if query.get("isNotInAlbum") else query["albumIds"][0]
        self.server.events.append(("list", album))
        if self.server.after_listing:
            self.server.after_listing(album)
        if album in self.server.unavailable:
            return self.reply(503, {})
        rows = [
            {"id": identifier, "originalFileName": asset["name"], "fileCreatedAt": asset["created"],
             "fileModifiedAt": asset["modified"]}
            for identifier, asset in self.server.assets.items() if asset["album"] == album and not asset["trashed"]
        ]
        return self.reply(200, {"assets": {"items": rows, "nextPage": None}})

    def do_GET(self):
        if self.path.endswith("/original"):
            self.server.events.append(("original", self.path.split("/")[3]))
        return super().do_GET()


def day(year):
    return f"{year}-01-01T00:00:00Z" if year else None


def asset(album, name, created=None, modified=None):
    return {"album": album, "name": name, "created": day(created), "modified": day(modified),
            "bytes": ("private original " + album + name).encode(), "trashed": False}


class Session:
    def __init__(self, worker, folder, peer, paths, order="oldestFirst", batch=2, selection=("One", "Two")):
        self.argv = [str(worker), "--profile", str(folder / "profile")]
        self.env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
        self.env["NO_PROXY"] = "127.0.0.1"
        peer.events, peer.originals, peer.details, peer.trash, peer.uploads = [], [], [], [], []
        peer.unavailable, peer.after_listing = set(), None
        peer.albums = {"one": "One", "two": "Two"}
        for path in paths:
            path.mkdir(parents=True, exist_ok=True)
        loaded = self.call("describe")[0]
        draft = dict(loaded, serverUrl=f"http://127.0.0.1:{peer.server_port}/api", allowInsecureHttp=True,
                     apiKey=KEY, batchIntervalSeconds=1, maxBatchSize=batch, transferOrder=order,
                     sources=[{"path": str(path), "albumName": name, "mode": "sync", "extensions": [".jpg"]}
                              for path, name in zip(paths, selection, strict=True)])
        self.call("save", payload=draft)

    def call(self, *args, payload=None, ok=True):
        p = subprocess.run([*self.argv, *args], capture_output=True, text=True,
                           input=json.dumps(payload) if payload else None, env=self.env, timeout=35)
        assert KEY not in p.stdout + p.stderr
        assert (p.returncode == 0) == ok, (args, p.returncode, p.stdout, p.stderr)
        lines = p.stdout.splitlines() if p.stdout.strip() else p.stderr.splitlines()
        return [json.loads(line) for line in lines]


def ordering(worker, home, peer, order):
    first, second = home / "first", home / "second"
    s = Session(worker, home, peer, [first, second], order)
    peer.assets = {
        "unknown-one": asset("one", "z-last.jpg"),
        "middle-one": asset("one", "z-middle.jpg", 2024, 2030),
        "new": asset("one", "new.jpg", 2026, 2020),
        "adopted": asset("one", "already.jpg", 1990),
        "unknown-two": asset("two", "a-last.jpg"),
        "middle-two": asset("two", "a-middle.jpg", 2024),
        "old": asset("two", "old.jpg", None, 2022),
    }
    (first / "already.jpg").write_bytes(peer.assets["adopted"]["bytes"])
    messages = s.call("scan", "--progress")
    result = messages[-1]
    assert result["downloaded"] == 6 and result["uploaded"] == result["failed"] == result["pending"] == 0, messages
    expected = (["old", "middle-one", "middle-two", "new"] if order == "oldestFirst"
                else ["new", "middle-one", "middle-two", "old"]) + ["unknown-one", "unknown-two"]
    assert [x for x in peer.originals if x != "adopted"] == expected, peer.events
    assert peer.originals.count("adopted") == 1
    starts = [msg["transfer"] for msg in messages[:-1] if msg["transfer"]]
    assert [Path(msg["path"]).name for msg in starts] == [peer.assets[x]["name"] for x in expected], starts
    assert [(msg["position"], msg["candidates"]) for msg in starts] == [(1, 6), (2, 6), (1, 4), (2, 4), (1, 2), (2, 2)], starts
    assert all(msg["direction"] == "download" for msg in starts)
    assert all(msg == {"transfer": None} for msg in messages[1:-1:2])
    enumerated, in_batch = set(), []
    for event, arg in peer.events:
        if event == "list":
            if arg == "one":
                assert len(in_batch) <= 2
                enumerated, in_batch = set(), []
            enumerated.add(arg)
        else:
            assert enumerated == {"one", "two"}, peer.events
            if arg != "adopted":
                in_batch.append(arg)
    assert len(in_batch) <= 2
    for record in peer.assets.values():
        assert ((first if record["album"] == "one" else second) / record["name"]).read_bytes() == record["bytes"]
    peer.originals.clear()
    again, = s.call("scan")
    assert again["downloaded"] == 0 and not peer.originals and not peer.uploads
    return expected



def comparison_budget(worker, home, peer):
    root = home / "verified existing photos"
    s = Session(worker, home, peer, [root], batch=2, selection=("One",))
    peer.assets = {str(i): asset("one", f"{i}.jpg", 2025) for i in range(7)}
    for i in range(5):
        record = peer.assets[str(i)]
        (root / record["name"]).write_bytes(record["bytes"])
    messages = s.call("scan", "--progress")
    result = messages[-1]
    assert result["downloaded"] == 2 and result["failed"] == result["uploaded"] == 0, result
    assert sorted(peer.originals) == sorted(peer.assets) and not peer.uploads
    scans = []
    for event, value in peer.events:
        if event == "list":
            scans.append([0, 0])
        elif event == "original":
            scans[-1][int(value) < 5] += 1
    assert len(scans) >= 3 and all(new <= 2 and compared <= 2 for new, compared in scans), scans
    starts = [m["transfer"] for m in messages if m.get("transfer")]
    assert [Path(m["path"]).name for m in starts] == ["5.jpg", "6.jpg"], starts
    return scans


def excluded_asset(worker, home, peer):
    root = home / "filtered library"
    s = Session(worker, home, peer, [root], selection=("",))
    obstruction = root / "One"
    obstruction.write_bytes(b"unrelated local file with the remote directory name")
    peer.assets = {"excluded": asset("one", "excluded.txt", 2026), "selected": asset("two", "selected.jpg", 2025)}
    result, = s.call("scan")
    assert result["downloaded"] == 1 and not result["failed"] and peer.originals == ["selected"], result
    assert (root / "Two" / "selected.jpg").read_bytes() == peer.assets["selected"]["bytes"]
    assert obstruction.read_bytes() == b"unrelated local file with the remote directory name"

def races(worker, home, peer):
    first, second = home / "first", home / "second"
    s = Session(worker, home, peer, [first, second])
    peer.assets = {"mapped": asset("one", "mapped.jpg", 2020)}
    assert s.call("scan")[-1]["downloaded"] == 1
    peer.originals.clear()
    peer.assets["mapped"]["trashed"] = True
    peer.assets["new"] = asset("one", "new.jpg", 2024)
    peer.unavailable.add("two")
    result = s.call("scan", ok=False)[-1]
    assert result["failed"] and result["downloaded"] == 1 and peer.originals == ["new"], result
    assert (first / "mapped.jpg").read_bytes() == peer.assets["mapped"]["bytes"] and not peer.details and not peer.trash

    peer.unavailable.clear()
    offline = home / "temporarily offline"
    second.rename(offline)
    try:
        missing = s.call("scan", ok=False)[-1]
        assert missing.get("failed") or missing.get("error"), missing
        assert (first / "mapped.jpg").read_bytes() == peer.assets["mapped"]["bytes"]
        assert not peer.details and not peer.trash
    finally:
        offline.rename(second)
    peer.assets["mapped"]["trashed"] = False
    peer.assets["race"] = asset("one", "race.jpg", 2026)
    peer.originals.clear()
    peer.events.clear()
    def edit(album):
        if album == "two":
            (first / "race.jpg").write_bytes(b"edited during the later album listing")
            peer.after_listing = None
    peer.after_listing = edit
    messages = s.call("scan", "--progress", ok=False)
    result = messages[-1]
    assert result["failed"] and result["downloaded"] == 0 and not any(m.get("transfer") for m in messages)
    later_sweeps = [i for i, e in enumerate(peer.events) if e == ("list", "one") and i]
    first_sweep = peer.events[:later_sweeps[0]] if later_sweeps else peer.events
    assert ("original", "race") not in first_sweep, peer.events
    assert (first / "race.jpg").read_bytes() == b"edited during the later album listing"
    assert not peer.uploads


def overlap(worker, home, peer):
    root = home / "shared"
    s = Session(worker, home, peer, [root, root], "newestFirst")
    peer.assets = {"earlier": asset("one", "shared.jpg", 2024), "later": asset("two", "shared.jpg", 2026)}
    report, = s.call("scan")
    assert report["downloaded"] == 1 and not report["failed"] and peer.originals == ["later"], (report, peer.originals)
    assert (root / "shared.jpg").read_bytes() == peer.assets["later"]["bytes"]
    peer.originals.clear()
    report, = s.call("scan")
    assert report["downloaded"] == report["uploaded"] == 0 and not peer.originals and not peer.trash, report

    nested = home / "nested roots" / "library"
    s = Session(worker, home / "nested roots", peer, [nested, nested / "Two"], selection=("", "Two"))
    peer.assets = {"shared": asset("two", "nested.jpg", 2025)}
    report, = s.call("scan")
    assert report["downloaded"] == 1 and not report["failed"] and peer.originals == ["shared"], (report, peer.events)
    assert (nested / "Two" / "nested.jpg").read_bytes() == peer.assets["shared"]["bytes"] and not peer.uploads


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    with ThreadingHTTPServer(("127.0.0.1", 0), OrderedPeer) as peer, tempfile.TemporaryDirectory() as temp:
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            home = Path(temp)
            results = {order: ordering(worker, home / order, peer, order) for order in ("oldestFirst", "newestFirst")}
            compared = comparison_budget(worker, home / "budget", peer)
            excluded_asset(worker, home / "selected", peer)
            races(worker, home / "races", peer)
            overlap(worker, home / "overlap", peer)
            print(json.dumps({"orders": results, "batch": 2, "existingAdoptionExcluded": True,
                              "newAndComparedPerSweep": compared, "excludedAlbumFileDidNotBlockSelectedPhoto": True,
                              "incompletePeerPreservedLocalFile": True, "concurrentEditPreserved": True,
                              "missingRootPreservedLocalFile": True, "identicalAndNestedRootsDownloadedOnce": True}, indent=2))
        finally:
            peer.shutdown()
            thread.join()


if __name__ == "__main__":
    main()

"""Exercise watched single-file renames with a real worker and private HTTP peer."""
import argparse
from contextlib import closing, contextmanager
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import queue
import runpy
import sqlite3
import subprocess
import tempfile
import threading
import time

flow = runpy.run_path(str(Path(__file__).with_name("sync_flow.py")))
KEY = flow["KEY"]


class Peer(flow["Peer"]):
    def do_POST(self):
        if self.path != "/api/search/metadata":
            if self.path == "/api/assets":
                self.body()
                self.server.uploads.append(True)
                return self.reply(503, {})
            return super().do_POST()
        query = json.loads(self.body())
        if self.headers.get("x-api-key") != KEY or query["page"] != 1:
            return self.reply(403, {})
        album = None if query.get("isNotInAlbum") else query["albumIds"][0]
        items = [{"id": key, "originalFileName": val["name"], "fileCreatedAt": flow["CREATED"],
                  "fileModifiedAt": flow["MODIFIED"]} for key, val in self.server.assets.items()
                 if not val["trashed"] and album in val["members"]]
        self.reply(200, {"assets": {"items": items, "nextPage": None}})

    def do_PUT(self):
        body = json.loads(self.body())
        if self.headers.get("x-api-key") != KEY or self.path != "/api/albums/b/assets" or body != {"ids": ["photo"]}:
            return self.reply(400, {})
        self.server.attempts += 1
        if self.server.refuse_assignment:
            return self.reply(503, {})
        self.server.assets["photo"]["members"].add("b")
        self.reply(200, [{"id": "photo", "success": True}])

    def do_DELETE(self):
        body = json.loads(self.body())
        if self.headers.get("x-api-key") != KEY:
            return self.reply(401, {})
        self.server.deletes.append((self.path, body))
        if self.path != "/api/assets" or body != {"ids": ["filter"], "force": False}:
            return self.reply(400, {})
        self.server.assets["filter"]["trashed"] = True
        self.reply(200, {})


def trial(worker, directory, server):
    media, profile = directory / "media", directory / "profile"
    media.mkdir()
    (media / "B").mkdir()
    server.albums = {"a": "A", "b": "B"}
    server.assets = {asset: {"name": asset + ".jpg", "bytes": ("synthetic " + asset).encode(),
                             "members": {"a"}, "trashed": False} for asset in ("photo", "filter", "foreign", "stale")}
    server.originals, server.uploads, server.deletes = [], [], []
    server.attempts = 0
    server.refuse_assignment = True
    argv = [str(worker), "--profile", str(profile)]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"

    def call(action, value=None):
        run = subprocess.run([*argv, action], input=None if value is None else json.dumps(value),
                             text=True, capture_output=True, timeout=30, env=env)
        assert run.returncode == 0, (action, run.stdout, run.stderr)
        return json.loads(run.stdout)

    def mappings():
        with closing(sqlite3.connect(profile / "active" / "sync-state.db")) as db:
            return {Path(name): (asset, rowid, album, direction, status)
                    for name, asset, rowid, album, direction, status in db.execute(
                        "SELECT relative_path,asset_id,rowid,album_name,direction,status FROM sync_entries")}

    @contextmanager
    def watching():
        process = subprocess.Popen([*argv, "watch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, text=True, env=env)
        reports = queue.Queue()

        def read():
            for line in process.stdout:
                reports.put(json.loads(line))
            reports.put(None)

        threading.Thread(target=read, daemon=True).start()

        def observe(predicate):
            end = time.monotonic() + 20
            last = None
            while time.monotonic() < end:
                last = reports.get(timeout=15)
                assert last is not None, process.stderr.read()
                if predicate(last):
                    return
            raise AssertionError(("watch observation timed out", last, mappings(), server.deletes))

        try:
            observe(lambda r: not r["failed"] and not r["pending"])
            yield observe
            process.stdin.write("stop\n")
            process.stdin.flush()
            assert process.wait(timeout=15) == 0, process.stderr.read()
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()

    call("save", dict(call("describe"), serverUrl=f"http://127.0.0.1:{server.server_port}/api",
                      allowInsecureHttp=True, apiKey=KEY, batchIntervalSeconds=1, sources=[
                          {"path": str(media), "mode": "sync", "albumName": "", "extensions": [".jpg"]}]))
    assert call("scan")["downloaded"] == 4
    source, renamed, moved = (Path("A/photo.jpg"), Path("A/caption.jpg"), Path("B/caption.jpg"))
    initial = mappings()[source]
    assert initial[0] == "photo" and initial[2:] == ("A", 1, 0)
    # A backup program can restore a different file with the old length and
    # modification time while the watcher is closed.
    stale = media / "A/stale.jpg"
    saved = directory / "original.jpg"
    stamp = stale.stat()
    stale.rename(saved)
    stale.write_bytes(b"?" * stamp.st_size)
    os.utime(stale, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
    with watching() as observe:
        stale.unlink()
        observe(lambda r: any("differs from the mapped Immich original" in e for e in r["errors"]))
        assert not server.deletes and mappings()[Path("A/stale.jpg")][-1] == 0
        saved.rename(stale)
        observe(lambda r: not r["failed"])
        (media / source).rename(media / renamed)
        observe(lambda r: not r["failed"] and mappings().get(renamed) == initial)
    assert call("scan")["downloaded"] == 0
    assert not (media / source).exists() and server.originals.count("photo") == 1
    with watching() as observe:
        (media / renamed).rename(media / moved)
        observe(lambda r: r["failed"] and server.attempts > 0)
        assert mappings()[renamed] == initial and moved not in mappings()
        assert server.assets["photo"]["members"] == {"a"} and not server.uploads
        server.refuse_assignment = False
        target = (initial[0], initial[1], "B", 1, 0)
        observe(lambda r: not r["failed"] and mappings().get(moved) == target)
        # The retained A membership is still mirrored by the normal album pull.
        observe(lambda r: not r["failed"] and (media / source).is_file())
        assert (media / moved).read_bytes() == (media / source).read_bytes() == b"synthetic photo"
        assert server.assets["photo"]["members"] == {"a", "b"}
        filtered = Path("A/filter.jpg")
        (media / filtered).rename(media / "A/filter.txt")
        observe(lambda _: server.assets["filter"]["trashed"] and mappings()[filtered][-1] == 1)
        # With two memberships a filtered rename must preserve the server asset.
        (media / moved).rename(media / "B/caption.txt")
        observe(lambda r: r["failed"] > 0)
        assert server.deletes == [("/api/assets", {"ids": ["filter"], "force": False})]
        (media / "B/caption.txt").rename(media / moved)
        observe(lambda r: not r["failed"] and mappings().get(moved) == target)
        # A new file with identical bytes, length and timestamp is not a rename.
        old = media / "A/foreign.jpg"
        stamp = old.stat()
        old.rename(directory / "outside.jpg")
        lookalike = media / "A/different.jpg"
        lookalike.write_bytes((directory / "outside.jpg").read_bytes())
        os.utime(lookalike, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
        observe(lambda r: r["failed"] > 0)
        assert Path("A/different.jpg") not in mappings() and mappings()[Path("A/foreign.jpg")][0] == "foreign"
        assert not server.assets["foreign"]["trashed"]
        lookalike.unlink()
        (directory / "outside.jpg").rename(old)
        observe(lambda r: not r["failed"])
    assert not server.uploads and set(server.assets["photo"]["members"]) == {"a", "b"}
    assert mappings()[moved] == target and call("scan")["downloaded"] == 0
    return {"renamedWithoutUpload": True, "mappingRowidPreserved": True, "restartPreservedName": True,
            "failedAssignmentPreservedMapping": True, "priorMembershipRetained": True,
            "filteredRenameTrashed": True, "ambiguousFilteredRenamePreserved": True,
            "sameLengthTimestampReplacementRefused": True, "replacementAcrossRestartKeptRemoteOriginal": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as server, tempfile.TemporaryDirectory() as temp:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            print(json.dumps(trial(args.worker.resolve(), Path(temp), server), indent=2))
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()

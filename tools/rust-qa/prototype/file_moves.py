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
import sys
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
        if album is not None and album == getattr(self.server, "unavailable_album", None):
            return self.reply(503, {})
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
        ids = body.get("ids", [])
        if (self.path != "/api/assets" or len(ids) != 1 or ids[0] not in self.server.allowed_trash
                or body != {"ids": ids, "force": False}):
            return self.reply(400, {})
        self.server.assets[ids[0]]["trashed"] = True
        self.reply(200, {})


def trial(worker, directory, server):
    media, profile = directory / "media", directory / "profile"
    media.mkdir()
    (media / "B").mkdir()
    server.albums = {"a": "A", "b": "B"}
    server.assets = {asset: {"name": asset + ".jpg", "bytes": ("synthetic " + asset).encode(),
                             "members": {"a"}, "trashed": False} for asset in ("photo", "filter", "foreign", "stale")}
    server.originals, server.uploads, server.deletes, server.details = [], [], [], []
    server.attempts = 0
    server.allowed_trash = {"filter"}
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
                    return last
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
    unchanged_without_read = None
    if sys.platform == "linux":
        # With strictatime or relatime, reading bytes advances an atime older
        # than mtime. Check a real read first so a noatime mount cannot pass.
        path = media / source
        stamps = (1_000_000_000, path.stat().st_mtime_ns)
        os.utime(path, ns=stamps)
        with path.open("rb") as control:
            assert control.read(1)
        if path.stat().st_atime_ns != stamps[0]:
            os.utime(path, ns=stamps)
            assert call("scan")["downloaded"] == 0
            assert path.stat().st_atime_ns == stamps[0], "unchanged restart read media contents"
            unchanged_without_read = True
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

    left, right = directory / "left", directory / "right"
    left.mkdir()
    right.mkdir()
    server.albums = {"a": "A", "b": "B", "elsewhere": "Outside configured sources"}
    server.assets = {k: {"name": k + ".jpg", "bytes": ("multi " + k).encode(),
                         "members": {"a"}, "trashed": False}
                     for k in ("unique", "extension", "shared", "cross", "unverified", "nested", "dual")}
    server.assets["shared"]["members"].add("elsewhere")
    server.assets["dual"]["members"].add("b")
    for asset, name in [("sharp", "Straße.jpg"), ("double-s", "Strasse.jpg")]:
        server.assets[asset] = {"name": name, "bytes": asset.encode(),
                                "members": {"a"}, "trashed": False}
    server.allowed_trash = {"unique", "extension"}
    server.deletes.clear()

    def select(other=None):
        paths = [(left, "A")]
        if other is not None:
            paths.append((other, "B"))
        call("save", dict(call("describe"), sources=[
            {"path": str(path), "mode": "sync", "albumName": title, "extensions": [".jpg"]}
            for path, title in paths]))

    select()
    assert call("scan")["downloaded"] == 9
    for asset in ("sharp", "double-s"):
        name = server.assets[asset]["name"]
        assert (left / name).read_bytes() == server.assets[asset]["bytes"]
        assert mappings()[Path(name)][0] == asset
    assert call("scan")["downloaded"] == 0
    with watching() as observe:
        (left / "shared.jpg").rename(left / "shared.txt")
        observe(lambda r: any("other sources or albums make deletion ambiguous" in e for e in r["errors"]))
        assert not server.deletes
        (left / "shared.txt").rename(left / "shared.jpg")
        observe(lambda r: not r["failed"])

    select(right)
    with watching() as observe:
        initial = mappings()[Path("unique.jpg")]
        (left / "unique.jpg").rename(left / "new-name.jpg")
        observe(lambda r: not r["failed"] and mappings().get(Path("new-name.jpg")) == initial)
        (left / "new-name.jpg").unlink()
        observe(lambda _: server.assets["unique"]["trashed"])
        (left / "extension.jpg").rename(left / "extension.txt")
        observe(lambda _: server.assets["extension"]["trashed"])

        # The other root retains its original mapping after a remote removal
        # from album B. Sole current server membership cannot override that row.
        server.assets["dual"]["members"].remove("b")
        (left / "dual.jpg").rename(left / "dual.txt")
        observe(lambda r: any("other sources or albums make deletion ambiguous" in e for e in r["errors"]))
        assert not server.assets["dual"]["trashed"] and (right / "dual.jpg").is_file()
        (left / "dual.txt").rename(left / "dual.jpg")
        server.assets["dual"]["members"].add("b")
        observe(lambda r: not r["failed"])

        shared = left / "shared.jpg"
        timestamp = shared.stat()
        shared.unlink()
        observe(lambda r: any("other sources or albums make deletion ambiguous" in e for e in r["errors"]))
        assert not server.assets["shared"]["trashed"] and mappings()[Path("shared.jpg")][-1] == 0
        shared.write_bytes(server.assets["shared"]["bytes"])
        os.utime(shared, ns=(timestamp.st_atime_ns, timestamp.st_mtime_ns))
        observe(lambda r: not r["failed"])

        server.unavailable_album = "elsewhere"
        (left / "unverified.jpg").rename(left / "unverified.txt")
        observe(lambda r: any("503" in e for e in r["errors"]))
        assert not server.assets["unverified"]["trashed"]
        (left / "unverified.txt").rename(left / "unverified.jpg")
        server.unavailable_album = None
        observe(lambda r: not r["failed"])

        cross = left / "cross.jpg"
        moved_cross = right / cross.name
        original_info = cross.stat()
        original_bytes = cross.read_bytes()
        assert original_bytes == server.assets["cross"]["bytes"]
        def cross_rows():
            with closing(sqlite3.connect(profile / "active" / "sync-state.db")) as db:
                db.row_factory = sqlite3.Row
                return [dict(row) for row in db.execute(
                    "SELECT rowid, * FROM sync_entries WHERE relative_path = ? ORDER BY rowid", (cross.name,))]
        initial_cross, = cross_rows()
        assert (Path(initial_cross["source_path"]), initial_cross["asset_id"], initial_cross["status"]) == (left, "cross", 0)
        deletes_before = list(server.deletes)
        reasons = {str(cross) + ": " + reason for reason in (
            "other changes, sources or memberships make local deletion ambiguous; remote original retained",
            "local unlink was not observed; remote original retained")}
        cross.rename(moved_cross)
        report = observe(lambda r: any(reason in reasons for reason in r["errors"]))
        refusal = next(e for e in report["errors"] if e in reasons)
        assert not cross.exists() and os.path.samestat(original_info, moved_cross.stat())
        assert moved_cross.read_bytes() == original_bytes == server.assets["cross"]["bytes"]
        assert not server.assets["cross"]["trashed"] and cross_rows() == [initial_cross] and server.deletes == deletes_before
        moved_cross.rename(cross)
        observe(lambda r: not r["failed"])
        assert not moved_cross.exists() and os.path.samestat(original_info, cross.stat()) and cross.read_bytes() == original_bytes
        assert cross_rows() == [initial_cross] and server.deletes == deletes_before

    inner = left / "inner"
    inner.mkdir()
    select(inner)
    with watching() as observe:
        (left / "nested.jpg").rename(left / "nested.txt")
        observe(lambda r: any("other sources or albums make deletion ambiguous" in e for e in r["errors"]))
        assert not server.assets["nested"]["trashed"] and mappings()[Path("nested.jpg")][-1] == 0
    assert [r[1]["ids"] for r in server.deletes] == [["unique"], ["extension"]]
    return {"renamedWithoutUpload": True, "mappingRowidPreserved": True, "restartPreservedName": True,
            "failedAssignmentPreservedMapping": True, "priorMembershipRetained": True,
            "filteredRenameTrashed": True, "ambiguousFilteredRenamePreserved": True,
            "sameLengthTimestampReplacementRefused": True, "replacementAcrossRestartKeptRemoteOriginal": True,
            "unchangedRestartWithoutFileRead": unchanged_without_read,
            "multiSourceRenameAndTrash": True, "multiSourceFilteredRenameTrashed": True,
            "unconfiguredSecondMembershipRetained": True, "singleFlatSecondMembershipRetained": True,
            "failedMembershipInventoryRetained": True,
            "otherSourceMappingRetained": True,
            "crossSourceMoveRetained": True, "overlappingSourceRetained": True,
            "crossSourceControl": {"rowId": initial_cross["rowid"], "fileId": original_info.st_ino,
                                   "reason": refusal.removeprefix(str(cross) + ": "), "additionalDeletes": 0},
            "distinctOrdinalFilenamesRetained": True}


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

"""Run both directions of the ordinary sync worker with disposable media and an HTTP peer."""
import argparse
import email
import hashlib
from email import policy
import json
import os
from pathlib import Path
import queue
import sqlite3
import subprocess
import tempfile
import threading
import time
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer


KEY = "local-synthetic-sync-token"
COLLECTION = "synthetic-album"
EXISTING = b"synthetic original from server\n"
NEW = b"synthetic new local original\n"
CREATED = "2020-02-03T04:05:06.0000000Z"
MODIFIED = "2020-02-04T04:05:06.0000000Z"


class TransferGate:
    """Hold each media response until the client observer sees the in-flight file."""
    def __init__(self):
        self.started = {kind: threading.Event() for kind in ("upload", "download")}
        self.resume = {kind: threading.Event() for kind in self.started}

    def hold(self, kind):
        self.started[kind].set()
        if not self.resume[kind].wait(30):
            raise TimeoutError(f"No observer released the {kind} response")


class Peer(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, value):
        raw = isinstance(value, bytes)
        body = value if raw else json.dumps(value).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/octet-stream" if raw else "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("x-api-key") != KEY:
            return self.reply(401, {})
        if self.path == "/api/albums":
            self.server.album_reads = getattr(self.server, "album_reads", 0) + 1
            return self.reply(200, [{"id": key, "albumName": val} for key, val in list(self.server.albums.items())])
        parts = self.path.split("/")
        if parts[1:3] == ["api", "assets"] and len(parts) in (4, 5):
            row = self.server.assets.get(parts[3])
            if row is None:
                return self.reply(404, {})
            if len(parts) == 4:
                self.server.details.append(parts[3])
                return self.reply(200, {"id": parts[3], "isTrashed": row["trashed"]})
            if parts[4] == "original":
                self.server.originals.append(parts[3])
                if gate := getattr(self.server, "transfer_gate", None):
                    gate.hold("download")
                return self.reply(200, row["bytes"])
        return self.reply(404, {})

    def body(self):
        return self.rfile.read(int(self.headers.get("Content-Length", 0)))

    def do_POST(self):
        body = self.body()
        if self.headers.get("x-api-key") != KEY:
            return self.reply(401, {})
        if self.path == "/api/albums":
            title = json.loads(body)["albumName"]
            if title in self.server.albums.values():
                return self.reply(409, {})
            identifier = f"owned-{len(self.server.creates) + 1}"
            self.server.creates.append(identifier)
            self.server.albums[identifier] = title
            return self.reply(201, {"id": identifier, "albumName": title})
        if self.path == "/api/search/metadata":
            query = json.loads(body)
            if query["page"] != 1:
                return self.reply(503, {})
            if query.get("isNotInAlbum"):
                selection = None
            elif len(query.get("albumIds", [])) == 1 and query["albumIds"][0] in self.server.albums:
                selection = query["albumIds"][0]
            else:
                return self.reply(400, {})
            if self.server.broken:
                # One valid page followed by a failed second page must never be
                # mistaken for a successful, complete empty inventory.
                return self.reply(200, {"assets": {"items": [{"id": "incomplete-first-page",
                    "originalFileName": "partial.jpg"}], "nextPage": "2"}})
            rows = [{"id": identifier, "originalFileName": row["name"],
                     "fileCreatedAt": row.get("created", CREATED), "fileModifiedAt": row.get("modified", MODIFIED)}
                    for identifier, row in self.server.assets.items()
                    if row["album"] == selection and not row["trashed"]]
            return self.reply(200, {"assets": {"items": rows, "nextPage": None}})
        if self.path == "/api/assets":
            message = email.message_from_bytes(
                b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + body,
                policy=policy.default)
            parts = {p.get_param("name", header="content-disposition"): p for p in message.iter_parts()}
            file = parts["assetData"]
            data = file.get_payload(decode=True)
            self.server.uploads.append(data)
            self.server.assets["local-id"] = {
                "name": file.get_filename(), "bytes": data, "trashed": False, "album": None,
            }
            if gate := getattr(self.server, "transfer_gate", None):
                gate.hold("upload")
            return self.reply(201, {"id": "local-id"})
        return self.reply(404, {})

    def do_PUT(self):
        body = self.body()
        if self.headers.get("x-api-key") != KEY:
            return self.reply(401, {})
        if self.path == f"/api/albums/{COLLECTION}/assets" and json.loads(body) == {"ids": ["local-id"]}:
            self.server.assets["local-id"]["album"] = COLLECTION
            return self.reply(200, [{"id": "local-id", "success": True}])
        return self.reply(404, {})

    def do_PATCH(self):
        title = json.loads(self.body())["albumName"]
        album = self.path.rsplit("/", 1)[-1]
        if self.headers.get("x-api-key") != KEY or album not in self.server.albums:
            return self.reply(403, {})
        self.server.renames.append((album, title))
        self.server.albums[album] = title
        self.reply(200, {})

    def do_DELETE(self):
        body = self.body()
        if self.path.startswith("/api/albums/") and self.headers.get("x-api-key") == KEY:
            album = self.path.rsplit("/", 1)[-1]
            if album not in self.server.albums:
                return self.reply(404, {})
            self.server.removals.append(album)
            del self.server.albums[album]
            return self.reply(200, {})
        query = json.loads(body)
        if self.headers.get("x-api-key") != KEY:
            return self.reply(401, {})
        if self.path == "/api/assets" and query.get("force") is False and query["ids"] == ["local-id"]:
            self.server.assets["local-id"]["trashed"] = True
            self.server.trash.append(query["ids"][0])
            return self.reply(200, {})
        return self.reply(400, {})


def scan_with_progress(argv, env, peer, media):
    gate = peer.transfer_gate = TransferGate()
    with subprocess.Popen([*argv, "scan", "--progress"], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, encoding="utf-8", env=env) as proc:
        reports = queue.Queue()
        def read():
            for line in proc.stdout:
                reports.put(json.loads(line))
        reader = threading.Thread(target=read, daemon=True)
        reader.start()
        try:
            for kind, filename in (("download", "remote.jpg"), ("upload", "local.jpg")):
                assert gate.started[kind].wait(15), f"Missing {kind} request"
                active = reports.get(timeout=5)["transfer"]
                assert active["direction"] == kind and Path(active["path"]) == media / filename, active
                assert 1 <= active["position"] <= active["candidates"], active
                assert proc.poll() is None
                gate.resume[kind].set()
                assert reports.get(timeout=5) == {"transfer": None}
            result = reports.get(timeout=10)
            assert proc.wait(timeout=5) == 0, proc.stderr.read()
            reader.join(3)
            assert reports.empty() and not reader.is_alive()
            return result
        finally:
            for event in gate.resume.values():
                event.set()
            peer.transfer_gate = None
            if proc.poll() is None:
                proc.kill()


def trial(worker, folder, peer):
    profile, media = folder / "profile", folder / "media"
    media.mkdir()
    argv = [str(worker), "--profile", str(profile)]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"

    def call(action, payload=None):
        run = subprocess.run([*argv, action], input=None if payload is None else json.dumps(payload),
                             text=True, capture_output=True, timeout=30, env=env)
        assert KEY not in run.stdout + run.stderr
        assert run.returncode == 0, (action, run.stdout, run.stderr)
        return json.loads(run.stdout)

    def rows():
        with closing(sqlite3.connect(profile / "active" / "sync-state.db")) as db:
            return db.execute("""SELECT relative_path, asset_id, direction, status
                                 FROM sync_entries ORDER BY relative_path""").fetchall()

    draft = dict(call("describe"), serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                 allowInsecureHttp=True, apiKey=KEY, batchIntervalSeconds=1,
                 sources=[{"path": str(media), "mode": "sync", "albumName": "Summer", "extensions": [".jpg"]}])
    call("save", draft)
    (media / "local.jpg").write_bytes(NEW)
    first = scan_with_progress(argv, env, peer, media)
    assert first["uploaded"] == first["downloaded"] == 1 and first["failed"] == 0, first
    assert peer.uploads == [NEW] and peer.assets["local-id"]["album"]
    assert (media / "remote.jpg").read_bytes() == EXISTING
    expected_time = 1580702706 if os.name != "nt" else 1580789106
    assert int((media / "remote.jpg").stat().st_mtime) == expected_time
    expected = [("local.jpg", "local-id", 0, 0), ("remote.jpg", "remote-id", 1, 0)]
    assert rows() == expected
    second = call("scan")
    assert second["uploaded"] == second["downloaded"] == 0 and second["failed"] == 0, second
    assert rows() == expected and peer.uploads == [NEW]

    peer.albums["winter"] = "Winter"
    peer.assets["remote-id"]["trashed"] = True
    changed = dict(call("describe"), sources=[dict(draft["sources"][0], albumName="Winter")])
    call("save", changed)
    call("scan")
    assert (media / "remote.jpg").read_bytes() == EXISTING and rows() == expected
    assert peer.details == [] and peer.trash == []
    peer.assets["remote-id"]["trashed"] = False
    call("save", dict(call("describe"), sources=draft["sources"]))

    watch = subprocess.Popen([*argv, "watch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, env=env)
    reports = queue.Queue()

    def read():
        for line in watch.stdout:
            reports.put(json.loads(line))
        reports.put(None)

    threading.Thread(target=read, daemon=True).start()

    def observe(predicate):
        end = time.monotonic() + 20
        while time.monotonic() < end:
            report = reports.get(timeout=15)
            if report is None:
                raise AssertionError(watch.stderr.read())
            if predicate(report):
                return report
        raise AssertionError("sync worker did not reach the expected state")

    try:
        observe(lambda report: report["failed"] == 0 and report["pending"] == 0)
        peer.broken = True
        observe(lambda report: report["failed"] > 0)
        assert rows() == expected and peer.trash == [] and not peer.details
        assert (media / "remote.jpg").read_bytes() == EXISTING
        assert not (media / "partial.jpg").exists()
        peer.broken = False
        observe(lambda report: report["failed"] == 0)

        # A same-name replacement cannot inherit the old album's deletion authority.
        prior_albums = peer.albums
        peer.albums = {("replacement" if key == COLLECTION else key): title for key, title in prior_albums.items()}
        peer.assets["remote-id"]["album"] = None
        observe(lambda report: "remote-id" in peer.details and report["failed"] > 0)
        assert (media / "remote.jpg").read_bytes() == EXISTING and rows() == expected
        peer.albums = prior_albums
        peer.assets["remote-id"]["album"] = COLLECTION
        observe(lambda report: report["failed"] == 0)

        (media / "local.jpg").unlink()
        observe(lambda _: peer.trash == ["local-id"])
        assert rows()[0] == ("local.jpg", "local-id", 0, 1)
        peer.assets["remote-id"]["trashed"] = True
        observe(lambda _: not (media / "remote.jpg").exists())
        assert rows()[1] == ("remote.jpg", "remote-id", 1, 1)
        watch.stdin.write("stop\n")
        watch.stdin.flush()
        assert watch.wait(timeout=15) == 0, watch.stderr.read()
    finally:
        if watch.poll() is None:
            watch.kill()
            watch.wait()
    return {"uploaded": 1, "downloaded": 1, "liveUploadAndDownloadProgress": True,
            "duplicateTransfersAfterRestart": 0,
            "incompleteInventoryPreservedBoth": True, "sameNameReplacementPreservedOriginal": True,
            "trashRequests": peer.trash, "tombstones": len(rows()), "restoredTimestamp": expected_time}


def folder_trial(worker, folder, peer):
    profile, media = folder / "profile", folder / "media"
    folder.mkdir()
    media.mkdir()
    for child in ["Foreign", "Unused"]:
        (media / child).mkdir()
    peer.albums = {"foreign": "Foreign", "other": "Unused", "taken": "Occupied", "ocean": "Ocean"}
    peer.assets = {"water": {"name": "water.jpg", "bytes": EXISTING, "album": "ocean", "trashed": False}}
    peer.originals.clear()
    argv = [str(worker), "--profile", str(profile)]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env["NO_PROXY"] = "127.0.0.1"

    def call(action, value=None):
        run = subprocess.run([*argv, action], input=None if value is None else json.dumps(value),
                             text=True, capture_output=True, timeout=30, env=env)
        assert run.returncode == 0, (action, run.stdout, run.stderr)
        return json.loads(run.stdout)

    def one(sql):
        with closing(sqlite3.connect(profile / "active" / "sync-state.db")) as db:
            return db.execute(sql).fetchone()[0]

    draft = dict(call("describe"), serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
         allowInsecureHttp=True, apiKey=KEY, batchIntervalSeconds=1, sources=[{
             "path": str(media), "mode": "sync", "albumName": "", "extensions": [".jpg"],
             "excludeDirectories": ["Hidden"]}])
    call("save", draft)
    initial = call("scan")
    assert initial["downloaded"] == 1 and (media / "Ocean" / "water.jpg").read_bytes() == EXISTING
    clock = one("SELECT last_successful_sync_utc FROM sync_account_status")
    # Restore an interrupted shipping-format repair intent. The original version
    # of the metadata and digest must still match before changing the held file.
    target_time = "2020-02-06T04:05:06.0000000+00:00"
    with closing(sqlite3.connect(profile / "active" / "sync-state.db")) as db:
        db.row_factory = sqlite3.Row
        row = db.execute("SELECT * FROM sync_entries WHERE asset_id='water'").fetchone()
        original = {key: row[column] for key, column in [
            ("AccountScope", "account_scope"), ("SourcePath", "source_path"), ("RelativePath", "relative_path"),
            ("AssetId", "asset_id"), ("AlbumName", "album_name"), ("FileSize", "file_size"),
            ("LastWriteTimeUtc", "last_write_time_utc"), ("Direction", "direction"), ("Status", "status"),
            ("LastSynchronizedAtUtc", "last_synchronized_at_utc"), ("TombstoneExpiresAtUtc", "tombstone_expires_at_utc")]}
        repair = dict(OriginalEntry=original, CreationTimeUtc=target_time, LastWriteTimeUtc=target_time,
                      ContentSha256=hashlib.sha256(EXISTING).hexdigest().upper())
        db.execute("INSERT INTO sync_timestamp_repairs VALUES (?,?,?,?)",
                   (row["account_scope"], row["source_key"], row["relative_path_key"], json.dumps(repair)))
        db.commit()
    peer.assets["water"].update(created=target_time, modified=target_time)
    # A queued repair and an old mapping must respect the new source settings
    # even when the exact original has since entered the remote trash.
    water = media / "Ocean" / "water.jpg"
    previous_time = water.stat().st_mtime_ns
    detail_count = len(peer.details)
    peer.assets["water"]["trashed"] = True
    for edit in ({"excludeDirectories": ["Ocean"]}, {"albumName": "Foreign"},
                 {"excludeFileNames": ["water.jpg"]}, {"extensions": [".png"]}):
        call("save", dict(call("describe"), sources=[dict(draft["sources"][0], **edit)]))
        call("scan")
        assert water.read_bytes() == EXISTING and water.stat().st_mtime_ns == previous_time
        assert one("SELECT status FROM sync_entries WHERE asset_id='water'") == 0
        assert one("SELECT count(*) FROM sync_timestamp_repairs") == 1
        assert len(peer.details) == detail_count and peer.originals == ["water"]
    peer.assets["water"]["trashed"] = False
    call("save", dict(call("describe"), sources=draft["sources"]))
    assert call("scan")["downloaded"] == 0
    assert int((media / "Ocean" / "water.jpg").stat().st_mtime) == 1580961906
    assert one("SELECT count(*) FROM sync_timestamp_repairs") == 0
    assert one("SELECT last_successful_sync_utc FROM sync_account_status") == clock
    assert peer.originals == ["water"], peer.originals

    watch = subprocess.Popen([*argv, "watch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, env=env)
    reports = queue.Queue()
    def read():
        for line in watch.stdout:
            reports.put(json.loads(line))
        reports.put(None)
    threading.Thread(target=read, daemon=True).start()
    def observe(predicate):
        last = None
        end = time.monotonic() + 20
        while time.monotonic() < end:
            last = reports.get(timeout=15)
            if last is None:
                raise AssertionError(watch.stderr.read())
            if predicate(last):
                return
        raise AssertionError(("album or timestamp observation timed out", last, peer.renames, peer.removals))
    try:
        observe(lambda r: r["failed"] == 0 and r["pending"] == 0)
        peer.albums["ocean"] = "Sea"
        observe(lambda r: (media / "Sea" / "water.jpg").is_file() and r["failed"] == 0)
        assert not (media / "Ocean").exists()
        assert one("SELECT relative_path FROM sync_entries WHERE asset_id='water'") == str(Path("Sea") / "water.jpg")
        # A normal remote date edit must repair locally without downloading again.
        peer.assets["water"].update(created=CREATED, modified=MODIFIED)
        expected = 1580702706 if os.name != "nt" else 1580789106
        observe(lambda r: r["failed"] == 0 and int((media / "Sea" / "water.jpg").stat().st_mtime) == expected)
        assert peer.originals == ["water"]
        assert one("SELECT last_successful_sync_utc FROM sync_account_status") == clock
        (media / "New").mkdir()
        observe(lambda _: peer.albums.get("owned-1") == "New")
        assert one("SELECT album_id FROM owned_albums") == "owned-1"
        (media / "New").rename(media / "Moved")
        observe(lambda _: ("owned-1", "Moved") in peer.renames)
        (media / "Moved").rmdir()
        observe(lambda _: "owned-1" in peer.removals)
        (media / "Foreign").rename(media / "Local label")
        (media / "Unused").rmdir()
        observe(lambda r: r["pending"] == 0)
        assert peer.albums["foreign"] == "Foreign" and peer.albums["other"] == "Unused"
        (media / "Owned conflict").mkdir()
        observe(lambda _: peer.albums.get("owned-2") == "Owned conflict")
        (media / "Owned conflict").rename(media / "Occupied")
        observe(lambda r: r["failed"] > 0)
        assert peer.albums["owned-2"] == "Owned conflict" and peer.albums["taken"] == "Occupied"
        assert peer.renames == [("owned-1", "Moved")] and peer.removals == ["owned-1"]
        assert one("SELECT count(*) FROM owned_albums") == 0
        (media / "Keep album").mkdir()
        observe(lambda _: peer.albums.get("owned-3") == "Keep album")
        (media / "Keep album").rename(folder / "outside")
        observe(lambda _: one("SELECT count(*) FROM owned_albums") == 0)
        peer.albums["ocean"] = "Hidden"
        start = peer.album_reads
        observe(lambda r: peer.album_reads >= start + 2 and r["failed"] == 0)
        assert peer.albums["owned-3"] == "Keep album" and peer.removals == ["owned-1"]
        assert (media / "Sea" / "water.jpg").read_bytes() == EXISTING and not (media / "Hidden").exists()
        watch.stdin.write("stop\n")
        watch.stdin.flush()
        assert watch.wait(timeout=15) == 0, watch.stderr.read()
    finally:
        if watch.poll() is None:
            watch.kill()
            watch.wait()
    return {"ownershipMoves": peer.renames, "ownershipRemovals": peer.removals,
            "remoteRenamePreservedBytes": (media / "Sea" / "water.jpg").read_bytes() == EXISTING,
            "existingAlbumsPreserved": True, "conflictingRenameRefused": True, "interruptedRepairResumed": True,
            "timestampsRepairedWithoutMediaGET": True, "transferClockPreserved": True,
            "outOfScopeFilesMappingsAndRepairsPreserved": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--flat-only", action="store_true")
    args = parser.parse_args()
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as server, tempfile.TemporaryDirectory() as temp:
        server.albums = {COLLECTION: "Summer"}
        server.creates, server.renames, server.removals, server.originals = [], [], [], []
        server.assets = {"remote-id": {"name": "remote.jpg", "bytes": EXISTING, "album": COLLECTION, "trashed": False}}
        server.broken = False
        server.album_reads = 0
        server.trash, server.details, server.uploads = [], [], []
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            result = trial(args.worker.resolve(), Path(temp), server)
            if not args.flat_only:
                result["folders"] = folder_trial(args.worker.resolve(), Path(temp) / "folder-mode", server)
            print(json.dumps(result, indent=2))
        finally:
            server.shutdown()
            thread.join()


if __name__ == "__main__":
    main()

"""Check local-only album removals with real workers on disposable private media."""
import argparse
from contextlib import ExitStack, closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import sqlite3
import tempfile
import threading

helpers = runpy.run_path(str(Path(__file__).with_name("overlap_delete.py")))
watching, source = helpers["watching"], helpers["source"]
KEY = helpers["KEY"]
ORIGINAL = b"Original published in two private albums."
RECOVERY = ".ifw-internal-album-removals"


def open_shared_writer(path):
    if os.name != "nt":
        return path.open("r+b", buffering=0)
    # The Windows CRT's default sharing excludes rename. Request the normal
    # read/write/delete sharing of an editor that follows a moved file handle.
    import ctypes
    from ctypes import wintypes
    import msvcrt
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    create.restype = wintypes.HANDLE
    handle = create(str(path), 0xc0000000, 7, None, 3, 0, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    return os.fdopen(msvcrt.open_osfhandle(handle, os.O_RDWR | os.O_BINARY), "r+b", buffering=0)


class Peer(helpers["Peer"]):
    def do_GET(self):
        peer = self.server
        if self.headers.get("x-api-key") == KEY:
            if self.path == "/api/assets/photo/original" and peer.on_original:
                action, peer.on_original = peer.on_original, None
                action()
            if self.path == "/api/assets/photo" and peer.wrong_detail:
                peer.details.append("wrong-id")
                return self.reply(200, {"id": "some-other-asset", "isTrashed": False})
        return super().do_GET()

    def refuse_mutation(self):
        self.server.mutations.append([self.command, self.path])
        self.body()
        return self.reply(403, {})

    do_DELETE = do_PATCH = do_PUT = refuse_mutation

    def do_POST(self):
        if self.path != "/api/search/metadata":
            return self.refuse_mutation()
        query = json.loads(self.body())
        if self.headers.get("x-api-key") != KEY:
            return self.reply(401, {})
        peer = self.server
        album, = query["albumIds"]
        if album not in peer.albums:
            return self.reply(404, {})
        if query["page"] != 1:
            return self.reply(503, {})
        if peer.incomplete == album:
            return self.reply(200, {"assets": {"items": [{"id": "partial", "originalFileName": "partial.jpg"}],
                                               "nextPage": "2"}})
        if album == "one" and peer.after_comparison:
            action, peer.after_comparison = peer.after_comparison, None
            action()
        rows = [{"id": asset, "originalFileName": row["name"]} for asset, row in peer.assets.items()
                if album in row["albums"] and not row["trashed"]]
        return self.reply(200, {"assets": {"items": rows, "nextPage": None}})


def statuses(root):
    with closing(sqlite3.connect(root / "profile" / "active" / "sync-state.db")) as db:
        rows = db.execute("SELECT source_path, status FROM sync_entries WHERE asset_id='photo'").fetchall()
    return {Path(path).name.lower(): status for path, status in rows}


def run_case(worker, case, root, peer):
    first, second = root / "first", root / "second"
    sources = [source(first, "sync", "One"), source(second, "sync", "Two")]
    local, other = first / "photo.jpg", second / "photo.jpg"
    row = peer.assets["photo"]
    with ExitStack() as resources:
        observe = resources.enter_context(watching(worker, root, peer, sources))
        observe(lambda _: local.exists() and other.exists() and len(statuses(root)) == 2, "both private copies")
        assert local.read_bytes() == other.read_bytes() == ORIGINAL
        if case == "cold":
            pass
        elif case == "replaced-album":
            peer.albums = {"replacement": "One", "two": "Two"}
            observe(lambda r: r["failed"] and peer.details, "refusal after album replacement")
        elif case == "unreadable-peer":
            peer.incomplete = "two"
            row["albums"] = {"two"}
            for _ in range(2):
                observe(lambda r: r["failed"], "incomplete peer album")
                assert local.read_bytes() == ORIGINAL and statuses(root)["first"] == 0
        else:
            if case == "restore-membership":
                peer.on_original = lambda: row.update(albums={"one", "two"})
            elif case == "occupied-name":
                def add_occupant():
                    peer.assets["new-asset"] = {"name": "photo.jpg", "albums": {"one"},
                                                "bytes": b"Different server original.", "trashed": False}
                peer.on_original = add_occupant
            elif case == "wrong-id":
                peer.wrong_detail = True
            elif case in ("restore-after-hash", "held-writer"):
                if case == "restore-after-hash":
                    action = lambda: row.update(albums={"one", "two"})
                else:
                    writer = resources.enter_context(open_shared_writer(local))
                    def action():
                        before = local.stat()
                        writer.write(b"E" * len(ORIGINAL))
                        os.utime(local, ns=(before.st_atime_ns, before.st_mtime_ns))
                def arm_after_download():
                    peer.after_comparison = action
                peer.on_original = arm_after_download
            elif case == "occupied-recovery":
                (first / RECOVERY).write_bytes(b"Keep the occupied recovery name.")
            elif case == "edit":
                def edit():
                    before = local.stat()
                    with local.open("r+b") as editing:
                        editing.write(b"E" * len(ORIGINAL))
                    os.utime(local, ns=(before.st_atime_ns, before.st_mtime_ns))
                peer.on_original = edit
            row["albums"] = {"two"}
            observe(lambda r: peer.details and (r["failed"] or not local.exists()), "membership decision")
            if case in ("stable", "held-writer"):
                assert not local.exists(), "confirmed membership loss left the first file in place"
            elif case in ("edit", "restore-membership", "occupied-name"):
                assert peer.on_original is None, "the worker never requested the original before deciding"
            if case in ("restore-membership", "restore-after-hash"):
                assert row["albums"] == {"one", "two"}
            if case == "held-writer":
                assert peer.on_original is None and peer.after_comparison is None
                stored, = (first / RECOVERY).glob("*/photo.jpg")
                assert stored.read_bytes() == b"E" * len(ORIGINAL)
                writer.seek(0)
                writer.write(b"W" * len(ORIGINAL))
                os.fsync(writer.fileno())
                assert stored.read_bytes() == b"W" * len(ORIGINAL)
            if case == "occupied-recovery":
                assert (first / RECOVERY).read_bytes() == b"Keep the occupied recovery name."
            if case == "occupied-name":
                assert peer.assets["new-asset"]["albums"] == {"one"}
            if case == "wrong-id":
                assert "wrong-id" in peer.details
    if case == "cold":
        row["albums"] = {"two"}
        with watching(worker, root, peer, sources) as observe:
            observe(lambda r: r["failed"] and peer.details, "cold start without historical album ID")
    expected = int(case in ("stable", "held-writer"))
    assert statuses(root) == {"first": expected, "second": 0}, statuses(root)
    if expected == 0:
        assert local.read_bytes() == (b"E" * len(ORIGINAL) if case == "edit" else ORIGINAL)
    else:
        assert not local.exists()
        stored, = (first / RECOVERY).glob("*/photo.jpg")
        assert len(stored.parent.name) == 32 and int(stored.parent.name, 16) >= 0
        assert stored.read_bytes() == (b"W" * len(ORIGINAL) if case == "held-writer" else ORIGINAL)
    assert not peer.mutations, peer.mutations
    assert other.read_bytes() == row["bytes"] == ORIGINAL and not row["trashed"]
    return {"firstLocalCopy": "moved to recovery" if expected else "preserved", "otherCopyIntact": True,
            "remoteOriginalIntact": True, "serverMutations": peer.mutations}


def execute(worker, case):
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer, tempfile.TemporaryDirectory() as tmp:
        peer.albums = {"one": "One", "two": "Two"}
        peer.assets = {"photo": {"name": "photo.jpg", "albums": {"one", "two"}, "bytes": ORIGINAL, "trashed": False}}
        peer.mutations, peer.details, peer.originals = [], [], []
        peer.incomplete, peer.wrong_detail, peer.on_original, peer.after_comparison = None, False, None, None
        peer.finish_download = threading.Event()
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            return run_case(worker, case, Path(tmp), peer)
        finally:
            peer.shutdown()
            thread.join()


def main():
    cases = ["stable", "replaced-album", "restore-membership", "restore-after-hash", "held-writer",
             "edit", "occupied-name", "occupied-recovery", "wrong-id", "cold", "unreadable-peer"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--case", choices=cases)
    args = parser.parse_args()
    worker = args.worker.resolve(strict=True)
    with worker.open("rb") as binary:
        result = {"workerSha256": hashlib.file_digest(binary, "sha256").hexdigest()}
    failures = {}
    for case in [args.case] if args.case else cases:
        try:
            result[case] = execute(worker, case)
        except AssertionError as err:
            failures[case] = str(err)
    if failures:
        result["failures"] = failures
    print(json.dumps(result, indent=2))
    return bool(failures)


if __name__ == "__main__":
    raise SystemExit(main())

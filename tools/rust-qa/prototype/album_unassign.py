"""Check local-only album removals with real workers on disposable private media."""
import argparse
from contextlib import ExitStack, closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import runpy
import sqlite3
import subprocess
import tempfile
import threading

helpers = runpy.run_path(str(Path(__file__).with_name("overlap_delete.py")))
watching, source = helpers["watching"], helpers["source"]
KEY = helpers["KEY"]
ORIGINAL = b"Original published in two private albums."
RECOVERY = ".ifw-internal-album-removals"
MOVED = {"stable", "cold", "held-writer", "separate-inbox", "album-folders", "occupied-recovery-cleared"}
BIND_CASES = {"directory-bind", "file-bind", "flat-file-bind"}
VOLUME_CASES = {"other-volume", "other-volume-file"}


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
            asset = getattr(peer, "observed_asset", "photo")
            if self.path == f"/api/assets/{asset}/original" and peer.on_original:
                action, peer.on_original = peer.on_original, None
                action()
            if self.path == f"/api/assets/{asset}" and peer.wrong_detail:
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
        if query.get("isNotInAlbum"):
            return self.reply(200, {"assets": {"items": [], "nextPage": None}})
        peer = self.server
        album, = query["albumIds"]
        if album not in peer.albums:
            return self.reply(404, {})
        if query["page"] != 1:
            if hasattr(peer, "failed_pages"):
                peer.failed_pages.append(album)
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


def mapping_rows(root, database=None):
    uri = (database or root / "profile/active/sync-state.db").as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        return db.execute("SELECT rowid, * FROM sync_entries ORDER BY rowid").fetchall()


def late_mount(case, root, third, local, other, resources):
    target = third / "nested" / "alias"
    original = local.parent
    if case == "flat-file-bind":
        target, original = other, local
    elif case == "directory-bind" or case == "other-volume":
        target.mkdir()
    else:
        target = target.with_suffix(".jpg")
        target.touch()
        original = local

    def mount(*args):
        subprocess.run(["mount", *args], check=True)
        resources.callback(subprocess.run, ["umount", args[-1]], check=True)

    def expose():
        if case == "other-volume":
            mount("-t", "tmpfs", "-o", "size=1m", "tmpfs", str(target))
        elif case == "other-volume-file":
            alternate = root / "foreign"
            alternate.mkdir()
            mount("-t", "tmpfs", "-o", "size=1m", "tmpfs", str(alternate))
            witness = alternate / "control.jpg"
            witness.write_bytes(b"Different volume.")
            mount("--bind", str(witness), str(target))
        else:
            mount("--bind", str(original), str(target))
    return target, expose


def run_case(worker, case, root, peer):
    first, second = root / "first", root / "second"
    sources = [source(first, "sync", "One"), source(second, "sync", "Two")]
    third = root / "third"
    inbox = case in ("separate-inbox", "directory-bind", "file-bind", "deep-inbox", "unsafe-peer-link") or case in VOLUME_CASES
    if inbox:
        sources.append(source(third, "uploadNew"))
        (third / "nested").mkdir()
        (third / "nested" / "control.jpg").write_bytes(b"Unrelated inbox baseline.")
        if case == "separate-inbox":
            os.link(third / "nested" / "control.jpg", root / "other-link.jpg")
    elif case == "album-folders":
        sources.append(dict(source(third, "sync"), excludeDirectories=["One"]))
    local, other = first / "photo.jpg", second / "photo.jpg"
    row = peer.assets["photo"]
    stop_reason = None
    if case == "unsafe-peer-link":
        stop_reason = ("reparse points" if os.name == "nt" else "symbolic links") + " are outside the watch grant"
    elif case == "deep-inbox":
        stop_reason = "watch tree exceeds 128 levels"
    expected_error = (f"Could not preserve all pending uploads before stopping (1 errors): {third}: {stop_reason}"
                      if stop_reason else None)
    occupied = case in {"occupied-recovery", "occupied-recovery-cleared"}
    checkpoint = {} if occupied else None
    with ExitStack() as resources:
        observe = resources.enter_context(watching(worker, root, peer, sources, expected_stop_error=expected_error,
                                                  checkpoint_run=checkpoint))
        observe(lambda _: local.exists() and other.exists() and
                statuses(root) == ({"first": 0, "second": 0, "third": 0} if case == "album-folders"
                                    else {"first": 0, "second": 0}), "private copies")
        assert local.read_bytes() == other.read_bytes() == ORIGINAL
        if stop_reason:
            original_files = [path.stat() for path in (local, other)]
            original_rows = mapping_rows(root)
            assert len(original_rows) == 2
        if case == "cold":
            before_stop = local.stat()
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
            elif occupied:
                before_refusal = local.stat()
                blocked = first / RECOVERY
                blocked.write_bytes(b"Keep the occupied recovery name.")
            elif case == "deep-inbox":
                def grow_tree():
                    branch = third
                    for _ in range(129):
                        branch = branch / "d"
                        branch.mkdir()
                peer.on_original = grow_tree
            elif case == "unsafe-peer-link":
                outside = root / "unwatched"
                outside.mkdir()
                (outside / "original.jpg").write_bytes(b"Private unrelated original.")
                alias = third / "nested" / "redirection"
                def add_untrusted_alias():
                    if os.name == "nt":
                        subprocess.run(["cmd.exe", "/d", "/c", "mklink", "/J", r"third\nested\redirection", "unwatched"],
                                       cwd=root, check=True, capture_output=True)
                    else:
                        alias.symlink_to(outside / "original.jpg")
                peer.on_original = add_untrusted_alias
            elif case in BIND_CASES | VOLUME_CASES:
                # The caller owns a disposable user/mount namespace. Insert
                # the alias after hashing, during the final membership check.
                target, bind_alias = late_mount(case, root, third, local, other, resources)
                def arm_mount():
                    peer.after_comparison = bind_alias
                peer.on_original = arm_mount
            elif case == "edit":
                def edit():
                    before = local.stat()
                    with local.open("r+b") as editing:
                        editing.write(b"E" * len(ORIGINAL))
                    os.utime(local, ns=(before.st_atime_ns, before.st_mtime_ns))
                peer.on_original = edit
            original_calls = len(peer.originals)
            row["albums"] = {"two"}
            report = observe(lambda r: peer.details and
                             (not local.exists() or any(e.startswith(f"{local}: ") for e in r["errors"])),
                             "membership decision")
            if occupied:
                assert report["failed"] == 1 and len(report["errors"]) == 1, report
                assert report["errors"][0].startswith(f"{local}: "), report
                assert report["uploaded"] == report["downloaded"] == 0
                assert statuses(root) == {"first": 0, "second": 0} and not peer.mutations
                assert os.path.samestat(before_refusal, local.stat()) and local.read_bytes() == ORIGINAL
                if case == "occupied-recovery-cleared":
                    blocked = blocked.rename(root / "former-recovery-occupant")
                    recovered = observe(lambda r: not r["failed"] and not local.exists(),
                                        "recovery after the destination became available")
                    assert recovered["uploaded"] == recovered["downloaded"] == 0
                    stored, = (first / RECOVERY).glob("*/photo.jpg")
                    assert os.path.samestat(before_refusal, stored.stat())
            if case in MOVED:
                assert not local.exists(), "confirmed membership loss left the first file in place"
            if case in BIND_CASES:
                alias = target / "photo.jpg" if case == "directory-bind" else target
                assert alias.samefile(local) and alias.read_bytes() == ORIGINAL
                assert any("another source can address this album mirror" in error for error in report["errors"]), report
            if case in VOLUME_CASES:
                assert local.stat().st_dev != target.stat().st_dev
                assert any("another filesystem may expose this album mirror" in error for error in report["errors"]), report
            if case == "deep-inbox":
                assert any(str(local) in error and "exceeds 128 levels" in error for error in report["errors"]), report
            if case == "unsafe-peer-link":
                assert alias.exists() and (outside / "original.jpg").read_bytes() == b"Private unrelated original."
                assert any(str(local) in error and "outside the watch grant" in error for error in report["errors"]), report
                assert len(peer.originals) == original_calls + 1
                for _ in range(2):
                    observe(lambda r: any(e.startswith(f"{local}: ") and "outside the watch grant" in e
                                          for e in r["errors"]), "original body skipped on a later unsafe scan")
                    assert len(peer.originals) == original_calls + 1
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
            if occupied:
                assert blocked.read_bytes() == b"Keep the occupied recovery name."
            if case == "occupied-name":
                assert peer.assets["new-asset"]["albums"] == {"one"}
            if case == "wrong-id":
                assert "wrong-id" in peer.details
    if case == "cold":
        row["albums"] = {"two"}
        with watching(worker, root, peer, sources) as observe:
            observe(lambda r: not r["failed"] and not local.exists(), "membership removed while stopped")
        stored, = (first / RECOVERY).glob("*/photo.jpg")
        assert os.path.samestat(before_stop, stored.stat())
    expected = int(case in MOVED)
    rows = {"first": expected, "second": 0}
    if case == "album-folders":
        rows["third"] = 0
        assert (third / "Two" / "photo.jpg").read_bytes() == ORIGINAL
    if inbox:
        assert (third / "nested" / "control.jpg").read_bytes() == b"Unrelated inbox baseline."
    if case == "separate-inbox":
        assert (root / "other-link.jpg").samefile(third / "nested" / "control.jpg")
    assert statuses(root) == rows, statuses(root)
    if expected == 0:
        assert local.read_bytes() == (b"E" * len(ORIGINAL) if case == "edit" else ORIGINAL)
    else:
        assert not local.exists()
        stored, = (first / RECOVERY).glob("*/photo.jpg")
        assert re.fullmatch(r"[a-f0-9]{32}(?:[a-f0-9]{32})?", stored.parent.name), stored.parent.name
        assert stored.read_bytes() == (b"W" * len(ORIGINAL) if case == "held-writer" else ORIGINAL)
    assert not peer.mutations, peer.mutations
    assert other.read_bytes() == row["bytes"] == ORIGINAL and not row["trashed"]
    result = {"firstLocalCopy": "moved to recovery" if expected else "preserved", "otherCopyIntact": True,
              "remoteOriginalIntact": True, "serverMutations": peer.mutations}
    if occupied:
        receipt, = checkpoint["receipts"]
        sealed = root / "profile/backups" / f"ifw-backup-{int(receipt['sequence']):016x}" / "snapshot.db"
        assert hashlib.sha256(sealed.read_bytes()).hexdigest() == receipt["databaseSha256"]
        saved = mapping_rows(root, sealed)
        assert len(saved) == 2 and saved == mapping_rows(root)
        result["refusedFile"] = local.name
        result["fileErrors"] = report["errors"]
        result["stopCheckpoint"] = {"matchingRows": len(saved), "databaseSha256": receipt["databaseSha256"],
                                    "sequence": receipt["sequence"], "watchExitCode": checkpoint["exitCode"]}
        if case == "occupied-recovery-cleared":
            with watching(worker, root, peer, sources) as observe:
                reopened = observe(lambda r: not r["failed"], "unchanged restart after local recovery")
            assert reopened["uploaded"] == reopened["downloaded"] == 0
            assert mapping_rows(root) == saved and not peer.mutations
            assert not local.exists() and os.path.samestat(before_refusal, stored.stat())
            assert stored.read_bytes() == other.read_bytes() == row["bytes"] == ORIGINAL
            result["reopenedTransfers"] = [reopened["uploaded"], reopened["downloaded"]]
    if stop_reason:
        assert mapping_rows(root) == original_rows and row["albums"] == {"two"}
        for path, before in zip((local, other), original_files, strict=True):
            after = path.stat()
            assert os.path.samestat(before, after) and before.st_mtime_ns == after.st_mtime_ns
        result["finalInventory"] = {"stopExit": 1, "source": "third", "reason": stop_reason,
                                    "sameFiles": True, "completeMappingRowsPreserved": True}
    if case == "unsafe-peer-link":
        result["additionalOriginalRequestsAcrossTwoRefusedScans"] = len(peer.originals) - original_calls - 1
    return result


def execute(worker, case):
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer, tempfile.TemporaryDirectory() as tmp:
        peer.albums = {"one": "One", "two": "Two"}
        peer.assets = {"photo": {"name": "photo.jpg", "albums": {"one", "two"}, "bytes": ORIGINAL, "trashed": False}}
        peer.mutations, peer.details, peer.originals = [], [], []
        peer.incomplete, peer.wrong_detail, peer.on_original, peer.after_comparison = None, False, None, None
        peer.hold_next_inventory = False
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
             "edit", "occupied-name", "occupied-recovery", "occupied-recovery-cleared", "wrong-id", "cold", "unreadable-peer",
             "separate-inbox", "album-folders", "unsafe-peer-link"]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--case", choices=[*cases, *sorted(BIND_CASES | VOLUME_CASES), "deep-inbox"],
                        help="Run bind cases inside a disposable Linux mount namespace")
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

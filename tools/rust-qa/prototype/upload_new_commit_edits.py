"""Edit an admitted uploadNew file while SQLite cannot complete its mapping.

On Linux run with python3 -IB and the extracted worker path. The observer
holds a read transaction, never writes the database and uses a loopback peer.
The 107e3955 package missed in-place, atomic, previous and live edits.
An edit made after the worker reported completion is outside this test.
"""
import argparse
from contextlib import closing
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upload_new_stop as watch
from upload_new_final_inventory import digest, mappings
from upload_new_held_edits import write


CASES = ("in-place", "atomic", "previous", "live", "unchanged", "new-time")
STAMP = 1700000001


def replace_on_ntfs(other, path):
    """Replace the open, delete-shared target in one rename on Server 2025."""
    import ctypes as c
    from ctypes import wintypes as w

    class Rename(c.Structure):
        _fields_ = [("flags", w.DWORD), ("parent", w.HANDLE),
                    ("length", w.DWORD), ("first", w.WCHAR)]

    kernel = c.WinDLL("kernel32", use_last_error=True)
    open_file = kernel.CreateFileW
    open_file.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE]
    open_file.restype = w.HANDLE
    set_info = kernel.SetFileInformationByHandle
    set_info.argtypes = [w.HANDLE, c.c_int, w.LPVOID, w.DWORD]
    set_info.restype = w.BOOL
    close = kernel.CloseHandle
    close.argtypes = [w.HANDLE]
    close.restype = w.BOOL

    # FileRenameInfoEx counts the UTF-16 bytes excluding the trailing NUL.
    encoded = str(path.absolute()).encode("utf-16le")
    size = max(c.sizeof(Rename), Rename.first.offset + len(encoded) + c.sizeof(w.WCHAR))
    raw = c.create_string_buffer(size)
    header = Rename.from_buffer(raw)
    header.flags = 0x1 | 0x2  # REPLACE_IF_EXISTS | POSIX_SEMANTICS
    header.length = len(encoded)
    c.memmove(c.addressof(raw) + Rename.first.offset, encoded, len(encoded))
    # DELETE, SHARE_ALL, OPEN_EXISTING, OPEN_REPARSE_POINT
    handle = open_file(str(other), 0x10000, 7, None, 3, 0x00200000, None)
    if handle == w.HANDLE(-1).value:
        raise c.WinError(c.get_last_error())
    try:
        if not set_info(handle, 22, raw, size):
            raise c.WinError(c.get_last_error())
    finally:
        if not close(handle):
            raise c.WinError(c.get_last_error())


class CommitPeer(watch.UploadPeer):
    def respond(self, code, data):
        if code == 201 and data["id"] == digest(b"sent"):
            self.server.received.set()
            if not self.server.release.wait(30):
                return super().respond(503, {})
        if code == 201 and data["id"] == digest(b"edit"):
            self.server.edited.set()
        return super().respond(code, data)


def block_commit(area, path, peer, proc, case):
    db = area / "profile/active/sync-state.db"
    journal = db.with_name(db.name + "-journal")
    before = path.stat()
    original = path.read_bytes()
    assert original == b"sent" and before.st_ino
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as reader:
        assert reader.execute("PRAGMA journal_mode").fetchone() == ("delete",)
        reader.execute("BEGIN")
        query = "SELECT relative_path,asset_id FROM sync_entries"
        previous = reader.execute(query).fetchall()
        assert previous == ([(path.name, digest(b"prev"))] if case == "previous" else [])
        assert not journal.exists()
        peer.release.set()
        # A rollback-mode writer can journal the old pages but needs our
        # shared read lock released before it can commit the new row.
        deadline = time.monotonic() + 3
        while True:
            try:
                size = journal.stat().st_size
            except FileNotFoundError:
                size = 0
            if size > 512:
                break
            assert time.monotonic() < deadline, "No mapping journal after successful reply"
            time.sleep(0.0005)
        if case == "atomic":
            other = area / "replacement.jpg"
            write(other, b"edit", STAMP)
            donor = other.stat()
            if os.name == "nt":
                replace_on_ntfs(other, path)
            else:
                other.replace(path)
            assert os.path.samestat(donor, path.stat()) and not other.exists()
        elif case != "unchanged":
            write(path, b"edit", STAMP + int(case == "new-time"))
        after = path.stat()
        current = path.read_bytes()
        assert current == (b"sent" if case == "unchanged" else b"edit") and after.st_ino
        assert before.st_size == after.st_size
        assert (before.st_mtime_ns == after.st_mtime_ns) == (case != "new-time")
        assert os.path.samestat(before, after) == (case != "atomic")
        # Windows reports creation time here. Compare the bytes and file IDs on both platforms.
        if os.name != "nt" and case != "unchanged":
            assert after.st_ctime_ns != before.st_ctime_ns
        if case != "live":
            proc.stdin.write("stop\n")
            proc.stdin.flush()
        assert reader.execute(query).fetchall() == previous and journal.exists()
        reader.execute("ROLLBACK")
    return dict(journalBytes=size,
                before=dict(file=before.st_ino, sha256=digest(original), mtimeNs=before.st_mtime_ns),
                after=dict(file=after.st_ino, sha256=digest(current), mtimeNs=after.st_mtime_ns))


def trial(worker, area, peer, case):
    media = area / "media"
    media.mkdir()
    baseline = media / "baseline.jpg"
    baseline.write_bytes(b"offline")
    path = media / "live.jpg"
    argv = [worker, "--profile", area / "profile"]
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    env.update(HOME=str(area), NO_PROXY="127.0.0.1")

    def call(verb, draft=None):
        result = subprocess.run([*argv, verb], env=env, input=json.dumps(draft) if draft else "",
                                text=True, capture_output=True, check=True, timeout=30)
        return json.loads(result.stdout)

    draft = dict(call("describe"), apiKey=watch.flow["KEY"], allowInsecureHttp=True,
                 serverUrl=f"http://127.0.0.1:{peer.server_port}/api", maxBatchSize=1,
                 batchIntervalSeconds=1, maxAttempts=1,
                 sources=[dict(path=str(media), mode="uploadNew", extensions=[".jpg"])])
    source, = call("save", draft)["sources"]
    assert source["mode"] == "uploadNew" and not source.get("deleteAfterUpload", False)
    with watch.monitoring(argv, env) as (proc, reports):
        initial = watch.wait_report(reports, lambda r: r["unchanged"] == 1 and not r["pending"])
        assert not initial["failed"] and not peer.receipts
        if case == "previous":
            write(path, b"prev", STAMP - 1)
            watch.wait_report(reports, lambda r: r["uploaded"] == 1 and not r["pending"])
            assert peer.receipts == [(201, b"prev")]
        write(path, b"sent", STAMP)
        assert peer.received.wait(20), peer.receipts
        evidence = block_commit(area, path, peer, proc, case)
        if case == "live":
            peer.edited.wait(10)
            assert watch.stop(proc) == 0
        else:
            assert proc.wait(timeout=25) == 0

    current = b"sent" if case == "unchanged" else b"edit"
    assert path.read_bytes() == current and baseline.read_bytes() == b"offline"
    target = [(path.name, digest(current), 0, 0)]
    expected = ([(201, b"prev")] if case == "previous" else []) + [(201, b"sent")]
    after_stop = mappings(area)
    if case == "live":
        expected.append((201, current))
    committed = [(path.name, digest(b"sent"), 0, 0)]
    passed = peer.receipts == expected and after_stop == (target if case == "live" else committed)
    scans = []
    for count in (int(case not in ("unchanged", "live")), 0):
        if count:
            expected.append((201, current))
        report = call("scan")
        rows = mappings(area)
        assert not (report["failed"] or report["pending"] or report["downloaded"]), report
        scans.append(dict(uploaded=report["uploaded"], mappings=rows))
        passed &= report["uploaded"] == count and rows == target and peer.receipts == expected
    assert path.read_bytes() == current and baseline.read_bytes() == b"offline"
    return dict(passed=passed, nativeWatchSources=initial["nativeWatchSources"],
                periodicOnlySources=initial["periodicOnlySources"], **evidence,
                received=[(code, body.decode("ascii")) for code, body in peer.receipts],
                expectedId=digest(current), afterStop=after_stop, scans=scans)


def run(worker, cases=CASES, *, root=None):
    """Keep the original, replacement and SQLite database on the caller's test volume."""
    if not __debug__:
        raise ValueError("The uploadNew observer requires enabled assertions.")
    result = dict(workerSha256=digest(worker.read_bytes()), cases={})
    for case in cases:
        with ThreadingHTTPServer(("127.0.0.1", 0), CommitPeer) as peer, tempfile.TemporaryDirectory(dir=root) as work:
            peer.receipts, peer.reject = [], threading.Event()
            peer.received, peer.release, peer.edited = threading.Event(), threading.Event(), threading.Event()
            server = threading.Thread(target=peer.serve_forever)
            server.start()
            try:
                result["cases"][case] = trial(worker, Path(work), peer, case)
            finally:
                peer.release.set()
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
    missed = [case for case, evidence in result["cases"].items() if not evidence["passed"]]
    if missed:
        sys.exit("Upload or mapping mismatch in " + ", ".join(missed))


if __name__ == "__main__":
    main()

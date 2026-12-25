"""Check Linux one-shot workers when both SQLite sidecars move during upload."""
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
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from worker_flow import KEY, PHOTO, Peer
from worker_wal_close import digest


class UploadPeer(Peer):
    def do_POST(self):
        self.server.posts += 1
        super().do_POST()

    def accept_original(self, original):
        peer = self.server
        peer.uploads.append(original)
        if len(peer.uploads) == 1:
            if peer.move:
                # The worker still has both files open when the reply arrives.
                for path, held in peer.pair:
                    path.rename(held)
            if peer.reject:
                return self.respond(503, {})
        return self.respond(201, {"id": "synthetic-photo-id"})


def committed_frames(wal, shm):
    # Read only after worker exit. mxFrame points to the last commit, not
    # necessarily the last physical frame in a reused WAL.
    index = shm.read_bytes()[:96]
    assert len(index) == 96 and index[:48] == index[48:] and index[12] == 1
    frames = int.from_bytes(index[16:20], sys.byteorder)
    if frames:
        with wal.open("rb") as stream:
            header = stream.read(32)
            page = int.from_bytes(header[8:12], "big")
            assert 512 <= page <= 65536 and page & (page - 1) == 0
            stream.seek(32 + (frames - 1) * (24 + page))
            frame = stream.read(24)
            assert len(stream.read(page)) == page
        assert frame[8:16] == header[16:24] == index[32:40]
        assert int.from_bytes(frame[4:8], "big") == int.from_bytes(index[20:24], sys.byteorder) > 0
    return frames


def trial(worker, folder, peer, case):
    profile, media = folder / "profile", folder / "media"
    media.mkdir()
    database = profile / "active/sync-state.db"
    marker = database.parent / "interrupted-wal.v1"
    peer.pair = [(database.with_name(f"{database.name}-{s}"), folder / s) for s in ("wal", "shm")]
    peer.uploads, peer.posts = [], 0
    peer.move, peer.reject = case["moved"], case["rejected"]
    env = dict(HOME=str(folder), TMPDIR=str(folder), PATH="/usr/bin:/bin",
               LANG="C.UTF-8", NO_PROXY="127.0.0.1")

    def call(*args, draft=None, stdout=subprocess.PIPE):
        result = subprocess.run([worker, "--profile", profile, *args], text=True, env=env,
                                input=json.dumps(draft) if draft else "", timeout=40,
                                stdout=stdout, stderr=subprocess.PIPE)
        output = result.stdout or ""
        assert KEY not in output + result.stderr, args
        return result.returncode, [json.loads(line) for line in output.splitlines()], result.stderr

    def success(*args, draft=None):
        code, rows, error = call(*args, draft=draft)
        assert code == 0 and not error, args
        return rows

    original, = success("describe")
    saved, = success("save", draft=dict(
        original, serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
        allowInsecureHttp=True, apiKey=KEY, batchIntervalSeconds=1, maxAttempts=1,
        sources=[dict(path=str(media), mode="uploadAll", extensions=[".jpg"])]))
    success("scan", "--checkpoint")
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
    assert not marker.exists() and not list(profile.glob("ifw-restored-*")) and not peer.posts
    (media / "sample.jpg").write_bytes(PHOTO)
    args = (case["verb"], "--expect-revision", saved["revision"])
    if case["brokenStdout"]:
        # Close the reader before spawn. The direct scan emits its only
        # summary after the server has replied and the upload has committed.
        reader, writer = os.pipe()
        os.close(reader)
        with os.fdopen(writer, "wb") as stream:
            code, rows, error = call(*args, stdout=stream)
    else:
        code, rows, error = call(*args)

    copies = list(profile.glob("ifw-restored-*"))
    exports = [row["dotnetExport"] for row in rows if "dotnetExport" in row]
    case.update(exit=code, marker=marker.exists(), exports=len(exports), copies=len(copies), posts=peer.posts)
    assert peer.posts == 1 and peer.uploads == [PHOTO], "expected exactly one original POST"
    if peer.move:
        assert all(not path.exists() and held.is_file() for path, held in peer.pair)
        frames = committed_frames(*(held for _, held in peer.pair))
        case["committedFrames"] = frames
        assert code == 1 and not copies and not exports and marker.is_file(), "unsafe shutdown"
        receipt = marker.read_bytes()
        assert receipt
        files = [database, database.parent / "config.yaml", *(held for _, held in peer.pair)]
        before = [digest(path) for path in files]
        attempts = ("scan", "export-for-dotnet", "describe", "scan")
        for verb in attempts:
            status, records, diagnostic = call(verb)
            assert status == 1 and not records, verb
            assert json.loads(diagnostic)["error"] == (
                "Before restarting, restore the original SQLite files or recover a sealed backup."
            ), verb
            assert marker.read_bytes() == receipt and [digest(path) for path in files] == before
            assert all(not path.exists() for path, _ in peer.pair)
            assert peer.posts == 1 and peer.uploads == [PHOTO] and not list(profile.glob("ifw-restored-*"))
        case.update(blockedAttempts=len(attempts), posts=peer.posts)
        if not frames:
            # A failed upload can leave an empty WAL. Restoring that same
            # pair must allow retrying the original after a transient 503.
            assert peer.reject and peer.pair[0][1].stat().st_size == 0
        for path, held in peer.pair:
            held.rename(path)
    else:
        assert not marker.exists()
        assert code == int(peer.reject or case["brokenStdout"])
        if peer.reject:
            assert "pending or failed" in json.loads(error)["error"]
        if case["verb"] == "export-for-dotnet" and not peer.reject:
            export, = exports
            copy, = copies
            assert copy == Path(export["directory"]) and export["lastSuccessfulSync"]
            assert digest(copy / "sync-state.db") == export["databaseSha256"]
            assert digest(copy / "config.yaml") == export["configSha256"]
        else:
            assert not copies and not exports
            if not peer.reject and not case["brokenStdout"]:
                report, = rows
                assert report["uploaded"] == 1 and not report["failed"]

    scan, sealed = success("scan", "--checkpoint")
    assert scan["uploaded"] == int(peer.reject) and scan["unchanged"] == int(not peer.reject)
    assert not any(scan[key] for key in ("downloaded", "failed", "pending"))
    assert scan["lastSuccessfulSync"] and sealed["checkpoint"] and not marker.exists()
    assert peer.posts == 1 + int(peer.reject) and peer.uploads == [PHOTO] * peer.posts
    assert list(profile.glob("ifw-restored-*")) == copies
    case.update(cleanRetry=True, posts=peer.posts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    if not __debug__ or sys.platform != "linux" or os.getuid() == 0:
        parser.error("Use ordinary Linux user privileges and enabled assertions")
    os.umask(0o077)
    worker = args.worker.resolve(strict=True)
    identity = digest(worker)
    cases = []
    with ThreadingHTTPServer(("127.0.0.1", 0), UploadPeer) as peer:
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            for verb, broken in (("export-for-dotnet", False), ("scan", False), ("scan", True)):
                for rejected in ((False,) if broken else (False, True)):
                    for moved in (False, True):
                        case = dict(verb=verb, brokenStdout=broken, rejected=rejected, moved=moved)
                        cases.append(case)
                        with tempfile.TemporaryDirectory(prefix="ifw-one-shot-") as folder:
                            try:
                                trial(worker, Path(folder), peer, case)
                            except AssertionError as error:
                                line = traceback.extract_tb(error.__traceback__)[-1].lineno
                                case["failure"] = str(error) or f"assertion failed at line {line}"
        finally:
            peer.shutdown()
            thread.join()
    assert digest(worker) == identity
    print(json.dumps(dict(worker=identity, cases=cases), indent=2))
    if any("failure" in case for case in cases):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

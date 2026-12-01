"""Reopen the duplicate rows written by an older native worker and edit the shared original."""
import argparse
from contextlib import closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import tempfile
import threading

flow = runpy.run_path(str(Path(__file__).with_name("worker_flow.py")))


def verify(previous, worker, area, peer):
    profile, parent = area / "profile", area / "Pictures"
    child = parent / "Camera"
    child.mkdir(parents=True)
    photo = child / "photo.jpg"
    photo.write_bytes(b"synthetic first exposure")
    file_id = photo.stat().st_ino
    env = dict(os.environ, HOME=str(area), XDG_DATA_HOME=str(area / "data"),
               XDG_CONFIG_HOME=str(area / "config"), NO_PROXY="127.0.0.1")

    def run(exe, action, draft=None, *, expect_refusal=False):
        response = subprocess.run([exe, "--profile", profile, action], env=env, text=True, capture_output=True,
                                  input=None if draft is None else json.dumps(draft), timeout=45)
        assert flow["KEY"] not in response.stdout + response.stderr
        if expect_refusal:
            assert response.returncode == 1 and "scan ended with pending or failed files" in response.stderr
        else:
            response.check_returncode()
        return json.loads(response.stdout)

    database = profile / "active/sync-state.db"
    def rows():
        with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
            return list(db.execute("SELECT rowid,source_path,relative_path,asset_id,file_size,last_write_time_utc "
                                   "FROM sync_entries ORDER BY rowid"))

    drafts = [dict(path=str(folder), mode="uploadAll", extensions=[".jpg"], includeSubdirectories=True)
              for folder in (parent, child)]
    run(previous, "save", dict(run(previous, "describe"), sources=drafts, apiKey=flow["KEY"],
        serverUrl=f"http://127.0.0.1:{peer.server_port}/api", allowInsecureHttp=True, batchIntervalSeconds=1))
    peer.upload_receipt = {"id": "previous-original"}
    first = run(previous, "scan")
    old = rows()
    assert first["uploaded"] == 2 and not first["failed"] and peer.uploads == [photo.read_bytes()] * 2
    assert len(old) == 2 and all(r[3] == "previous-original" for r in old)
    assert {Path(r[1]) / r[2] for r in old} == {photo}
    peer.uploads.clear()
    assert run(worker, "scan")["failed"] == 0 and not peer.uploads and rows() == old
    if os.name == "nt":
        renamed = photo.with_name("PHOTO.jpg")
        photo.rename(renamed)
        photo = renamed
    photo.write_bytes(b"a different original after opening the new package")
    peer.upload_receipt = {"id": "new-original"}
    changed = run(worker, "scan")
    new = rows()
    assert changed["uploaded"] == 1 and not changed["failed"] and peer.uploads == [photo.read_bytes()], changed
    assert [r[:3] for r in new] == [r[:3] for r in old]
    assert all(r[3] == "new-original" and r[4] == photo.stat().st_size for r in new)
    peer.uploads.clear()
    restart = run(worker, "scan")
    assert not (restart["failed"] or peer.uploads) and rows() == new

    # Historical duplicate owners keep the original even when both now request deletion.
    current = run(worker, "describe")
    for source in current["sources"]:
        source["deleteAfterUpload"] = True
    run(worker, "save", current)
    saved_sources = run(worker, "describe")["sources"]
    assert len(saved_sources) == 2 and all(source["deleteAfterUpload"] for source in saved_sources)
    keep = run(worker, "scan")
    assert not (keep["failed"] or peer.uploads) and rows() == new
    assert photo.is_file() and photo.stat().st_ino == file_id

    # Conflicting stored asset IDs require human reconciliation before any remote write.
    with closing(sqlite3.connect(database)) as db:
        db.execute("UPDATE sync_entries SET asset_id=? WHERE rowid=?", ("separate-original", new[-1][0]))
        db.commit()
    conflict = rows()
    retained = b"later contents while the stored owners disagree"
    photo.write_bytes(retained)
    refused = run(worker, "scan", expect_refusal=True)
    assert refused["failed"] and not peer.uploads and rows() == conflict
    assert photo.read_bytes() == retained and photo.stat().st_ino == file_id
    return {"previousPosts": first["uploaded"], "postsAfterEdit": changed["uploaded"],
            "postsAfterRestart": restart["uploaded"], "previousRowIds": [r[0] for r in old],
            "newAssetIds": [r[3] for r in new], "conflictingIdsKept": [r[3] for r in conflict],
            "keptWithTwoHistoricalOwnersRequestingDeletion": True,
            "caseOnlyRename": os.name == "nt", "originalFileId": file_id}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("previous", type=Path)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as work, ThreadingHTTPServer(("127.0.0.1", 0), flow["Peer"]) as peer:
        peer.uploads, peer.rejected_key_requests = [], 0
        server = threading.Thread(target=peer.serve_forever)
        server.start()
        try:
            report = verify(args.previous.resolve(strict=True), args.worker.resolve(strict=True), Path(work), peer)
        finally:
            peer.shutdown()
            server.join()
    report["workerSha256"] = hashlib.sha256(args.worker.read_bytes()).hexdigest()
    report["previousWorkerSha256"] = hashlib.sha256(args.previous.read_bytes()).hexdigest()
    text = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    print(text, end="")

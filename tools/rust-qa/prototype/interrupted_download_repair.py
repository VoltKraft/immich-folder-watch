"""Interrupt a Linux download date repair after the file time changes and before SQLite completion."""
import argparse
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checkpoint
import sync_flow


TARGET = "2021-06-17T12:13:14.0000000+00:00"
TARGET_NS = (checkpoint.utc_ticks(TARGET) - checkpoint.utc_ticks("1970-01-01T00:00:00.0000000+00:00")) * 100
# Leave time to observe the new timestamp during the second content check.
ORIGINAL = b"synthetic-photo!" * (1024 * 1024)
DIGEST = hashlib.sha256(ORIGINAL).hexdigest()


def snapshot(path):
    """Leave crash recovery on the original database to the next worker."""
    with tempfile.TemporaryDirectory() as work:
        for ending in ("", "-wal", "-shm", "-journal"):
            src = path.with_name(path.name + ending)
            if src.exists():
                shutil.copyfile(src, Path(work) / src.name)
        return checkpoint.database(Path(work) / path.name)


def interrupt(argv, env, photo):
    assert photo.stat().st_mtime_ns != TARGET_NS
    with subprocess.Popen([*argv, "scan"], env=env, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        try:
            deadline = time.monotonic() + 40
            while photo.stat().st_mtime_ns != TARGET_NS:
                if child.poll() is not None or time.monotonic() > deadline:
                    raise RuntimeError("Missed the change to the downloaded file time")
                time.sleep(.0005)
            child.kill()
            child.communicate(timeout=10)
            assert child.returncode == -signal.SIGKILL
        finally:
            if child.poll() is None:
                child.kill()


def trial(worker, home, peer, exclude):
    media = home / "media"
    media.mkdir()
    profile = home / "profile"
    db = profile / "active/sync-state.db"
    photo = media / "Ocean/water.jpg"
    argv = [str(worker), "--profile", str(profile)]
    env = dict(HOME=str(home), PATH=os.defpath, LANG="C.UTF-8", NO_PROXY="127.0.0.1")

    def call(action, draft=None):
        output = subprocess.run([*argv, action], env=env, input=json.dumps(draft) if draft else "",
                                text=True, capture_output=True, check=True, timeout=40)
        return json.loads(output.stdout)

    def save_selection(change):
        desired = dict(source, **change)
        call("save", dict(call("describe"), sources=[desired]))
        saved, = call("describe")["sources"]
        assert {k: saved[k] for k in desired} == desired

    peer.albums = {"ocean": "Ocean", "other": "Other"}
    peer.assets = {"water": dict(name=photo.name, bytes=ORIGINAL, album="ocean", trashed=False)}
    peer.creates, peer.renames, peer.removals, peer.originals = [], [], [], []
    peer.trash, peer.details, peer.uploads, peer.broken = [], [], [], False
    source = dict(path=str(media), mode="sync", albumName="", extensions=[".jpg"],
                  excludeDirectories=[], excludeFileNames=[])
    call("save", dict(call("describe"), sources=[source], serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                      allowInsecureHttp=True, apiKey=sync_flow.KEY, batchIntervalSeconds=1))
    first = call("scan")
    assert first["downloaded"] == 1 and not first["failed"]
    before = snapshot(db)
    original, = before["sync_entries"]
    assert original["direction"] == 1 and original["status"] == 0 and original["asset_id"] == "water"
    assert len(before["sync_account_status"]) == 1 and not before["sync_timestamp_repairs"]
    assert checkpoint.sha(photo) == DIGEST
    inode = photo.stat().st_ino
    peer.assets["water"].update(created=TARGET, modified=TARGET)
    interrupt(argv, env, photo)

    assert photo.stat().st_mtime_ns == TARGET_NS and photo.stat().st_ino == inode
    assert checkpoint.sha(photo) == DIGEST
    pending = snapshot(db)
    repair, = pending["sync_timestamp_repairs"]
    assert pending == dict(before, sync_timestamp_repairs=[repair])
    intent = json.loads(repair["repair_json"])
    assert intent["ContentSha256"].lower() == DIGEST
    entry = intent["OriginalEntry"]
    expected = {field: original[column] for field, column in checkpoint.FIELDS.items()}
    for key in ("LastWriteTimeUtc", "LastSynchronizedAtUtc"):
        # The repair JSON omits trailing zeros from the seven-digit SQLite fraction.
        stamp = expected[key]
        assert stamp.endswith("+00:00")
        expected[key] = stamp[:-6].rstrip("0").rstrip(".") + "+00:00"
    assert entry == expected
    assert intent["LastWriteTimeUtc"] == intent["CreationTimeUtc"] == TARGET.replace(".0000000", "")
    edits = []
    if exclude:
        for change in (dict(excludeDirectories=["Ocean"]), dict(albumName="Other"),
                       dict(excludeFileNames=[photo.name]), dict(extensions=[".png"])):
            save_selection(change)
            paused = call("scan")
            assert not any(paused[k] for k in ("downloaded", "uploaded", "failed"))
            assert snapshot(db) == pending and photo.stat().st_mtime_ns == TARGET_NS
            edits.append(change)
        save_selection({})

    for _ in range(2):
        scan = call("scan")
        assert not any(scan[k] for k in ("downloaded", "uploaded", "failed", "pending"))
        assert snapshot(db) == dict(before, sync_entries=[dict(original, last_write_time_utc=TARGET)])
        assert photo.stat().st_mtime_ns == TARGET_NS and photo.stat().st_ino == inode
        assert checkpoint.sha(photo) == DIGEST
    assert peer.originals == ["water"] and not peer.uploads and not peer.trash
    return dict(excludedBy=edits, target=TARGET, direction=entry["Direction"], originalSha256=DIGEST,
                downloads=len(peer.originals), uploads=len(peer.uploads), restarts=2, clockPreserved=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    worker = parser.parse_args().worker.resolve(strict=True)
    if not __debug__ or sys.platform != "linux":
        parser.error("Use Linux and enable Python assertions")
    cases = []
    for exclude in (False, True):
        with ThreadingHTTPServer(("127.0.0.1", 0), sync_flow.Peer) as peer, tempfile.TemporaryDirectory() as work:
            thread = threading.Thread(target=peer.serve_forever, daemon=True)
            thread.start()
            try:
                cases.append(trial(worker, Path(work), peer, exclude))
            finally:
                peer.shutdown()
                thread.join()
    print(json.dumps(dict(workerSha256=checkpoint.sha(worker), cases=cases), indent=2))


if __name__ == "__main__":
    main()

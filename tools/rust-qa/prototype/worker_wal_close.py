"""Verify ordinary and checkpoint shutdown against a displaced SQLite sidecar on Linux."""
import argparse
from contextlib import closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import struct
import subprocess
import sys
import tempfile
import threading
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from worker_flow import KEY, PHOTO, Peer


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def checkpoint_locked(stream, pid):
    import fcntl

    # Linux x64 struct flock. SQLite's unix VFS locks the checkpoint byte
    # at UNIX_SHM_BASE + WAL_CKPT_LOCK. F_GETLK never takes the lock.
    layout = "hhqqi4x"
    offset = (22 + 8) * 4 + 1
    query = struct.pack(layout, fcntl.F_RDLCK, os.SEEK_SET, offset, 1, 0)
    conflict = fcntl.fcntl(stream.fileno(), fcntl.F_GETLK, query)
    kind, origin, start, length, owner = struct.unpack(layout, conflict)
    return (kind == fcntl.F_WRLCK and owner == pid and origin == os.SEEK_SET
            and start <= offset < start + length)


def stop_with_reader(process, database, index, move):
    # Closing another descriptor of the same inode releases POSIX locks.
    # Keep it open until the read transaction and the connection are gone.
    with index.open("rb") as stream, closing(sqlite3.connect(
            database.as_uri() + "?mode=ro", uri=True)) as reader:
        reader.execute("BEGIN")
        assert reader.execute("SELECT COUNT(*) FROM sqlite_schema").fetchone()[0] > 0
        assert not checkpoint_locked(stream, process.pid)
        process.stdin.write("stop\n")
        process.stdin.flush()
        deadline = time.monotonic() + 5
        while not checkpoint_locked(stream, process.pid):
            assert time.monotonic() < deadline and process.poll() is None, "Missed checkpoint lock"
            time.sleep(0.0005)
        move()
        assert checkpoint_locked(stream, process.pid), "Lost checkpoint lock"
        output = process.communicate(timeout=20)
        assert not checkpoint_locked(stream, process.pid) and reader.in_transaction
        return output


def trial(worker, folder, peer, checkpoint, suffix, replacement, first=None, busy=False):
    profile, media = folder / "profile", folder / "media"
    media.mkdir()
    peer.uploads = []
    env = dict(HOME=str(folder), TMPDIR=str(folder), PATH="/usr/bin:/bin",
               LANG="C.UTF-8", NO_PROXY="127.0.0.1")
    args = [str(worker), "--profile", str(profile)]

    def call(*command, draft=None, refused=False):
        result = subprocess.run([*args, *command], text=True, capture_output=True, env=env,
                                input=json.dumps(draft) if draft else "", timeout=30)
        assert KEY not in result.stdout + result.stderr, command
        if refused:
            assert result.returncode == 1 and not result.stdout, command
            assert json.loads(result.stderr)["error"] == (
                "Before restarting, restore the original SQLite files or recover a sealed backup."
            ), command
            return
        assert result.returncode == 0, command
        return [json.loads(line) for line in result.stdout.splitlines()]

    original, = call("describe")
    call("save", draft=dict(original, serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                            allowInsecureHttp=True, apiKey=KEY, batchIntervalSeconds=1,
                            sources=[dict(path=str(media), mode="uploadAll", extensions=[".jpg"])]))
    if first:
        _, initial = call("scan", "--checkpoint")
        sealed = initial["checkpoint"]
    else:
        call("scan")
    database = profile / "active/sync-state.db"
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
    if first:
        saved, = call("describe")
    (media / "sample.jpg").write_bytes(PHOTO)
    command = [*args, "watch"]
    if checkpoint:
        command.append("--checkpoint")
    sidecar = database.with_name(f"{database.name}-{suffix}")
    held = folder / "original"
    backups = profile / "backups"
    with subprocess.Popen(command, env=env, text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE) as process:
        deadline = threading.Timer(45, process.kill)
        deadline.start()
        try:
            for line in process.stdout:
                report = json.loads(line)
                assert not report["failed"] and "checkpoint" not in report
                if report["uploaded"]:
                    break
            else:
                raise AssertionError("The watcher stopped before reporting the upload")
            assert report["uploaded"] == 1 and peer.uploads == [PHOTO]
            clock = report["lastSuccessfulSync"]
            assert clock
            before = set(backups.iterdir())
            index = database.with_name(f"{database.name}-shm")

            def move_pair():
                sidecar.rename(held)
                index.rename(folder / "index")
                assert not sidecar.exists() and not index.exists()

            if busy:
                assert checkpoint and suffix == "wal" and (first or replacement == "intact")
                stdout, stderr = stop_with_reader(process, database, index, move_pair if first else lambda: None)
            else:
                if first:
                    move_pair()
                else:
                    sidecar.rename(held)
                if replacement != "absent":
                    data = held.read_bytes() if replacement == "identical" else b"unrelated file"
                    sidecar.write_bytes(data)
                    inode = sidecar.stat().st_ino
                stdout, stderr = process.communicate("stop\n", timeout=20)
        finally:
            deadline.cancel()
            if process.poll() is None:
                process.kill()
    case = dict(checkpoint=checkpoint, sidecar=suffix, replacement=replacement, exit=process.returncode)
    assert process.returncode == 1 and KEY not in stdout + stderr, case
    control = busy and not first
    expected = ("the active database is busy during shutdown" if control
                else "could not confirm a clean shutdown of the active database")
    assert json.loads(stderr)["error"] == expected
    assert all("checkpoint" not in json.loads(line) for line in stdout.splitlines())
    if busy:
        # The checkpoint seals a backup before waiting for the reader.
        after = set(backups.iterdir())
        assert before < after and len(after) == len(before) + 1
        before = after
        case.update(checkpointLockObserved=True, readerHeld=True)
    else:
        assert set(backups.iterdir()) == before
    if control:
        assert index.exists() and sidecar.exists()
        assert not (database.parent / "interrupted-wal.v1").exists()
        case.update(sidecar="neither")
    elif replacement == "absent":
        assert not sidecar.exists()
    else:
        assert sidecar.stat().st_ino == inode and sidecar.read_bytes() == data
        sidecar.rename(folder / "replacement")
    marker = database.parent / "interrupted-wal.v1"
    if first:
        case.update(sidecar="both", first=first)
        config = database.parent / "config.yaml"
        receipt = marker.read_bytes()
        assert receipt
        state = (digest(config), digest(database))
        for operation in (first, "describe", "scan", "save", "watch", "scan"):
            call(operation, draft=saved if operation == "save" else None, refused=True)
            assert not sidecar.exists() and not index.exists()
            assert marker.read_bytes() == receipt and set(backups.iterdir()) == before
            assert (digest(config), digest(database)) == state and peer.uploads == [PHOTO]
        result, = call("restore-copy", sealed["sequence"])
        copy = result["restoredCopy"]
        assert all(copy[key] == value for key, value in sealed.items())
        root = Path(copy["directory"])
        assert root.parent == profile
        assert digest(root / "config.yaml") == sealed["configSha256"]
        assert digest(root / "sync-state.db") == sealed["databaseSha256"]
        assert marker.read_bytes() == receipt and set(backups.iterdir()) == before
        assert (digest(config), digest(database)) == state and peer.uploads == [PHOTO]
        assert not sidecar.exists() and not index.exists()
        case["verifiedRecoveryCopy"] = True
        (folder / "index").rename(index)
        sidecar.write_bytes(held.read_bytes())
        call("scan", refused=True)
        assert peer.uploads == [PHOTO] and set(backups.iterdir()) == before
        sidecar.rename(folder / "copy")
    if not control:
        held.rename(sidecar)
    restored, = call("describe")
    if first:
        assert marker.read_bytes() == receipt
    assert restored["lastSuccessfulSync"] == clock
    scan, receipt = call("scan", "--checkpoint")
    assert scan["unchanged"] == 1 and not any(scan[k] for k in ("uploaded", "downloaded", "failed", "pending"))
    assert receipt["checkpoint"] and peer.uploads == [PHOTO]
    assert not marker.exists()
    assert all(not database.with_name(f"{database.name}-{name}").exists() for name in ("wal", "shm"))
    return dict(case, restoredClock=True, cleanRetry=True, uploads=len(peer.uploads))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--separated-pair", action="store_true",
                        help="Also retry before restoring both missing SQLite sidecars")
    parser.add_argument("--busy-checkpoint", action="store_true",
                        help="Observe the Linux x64 checkpoint lock with a live SQLite reader")
    args = parser.parse_args()
    if args.busy_checkpoint and (sys.platform != "linux" or os.uname().machine != "x86_64" or struct.calcsize("P") != 8):
        parser.error("The checkpoint lock observer requires Linux x64")
    if not __debug__ or sys.platform != "linux" or os.getuid() == 0:
        parser.error("Use ordinary Linux user privileges and enabled assertions")
    os.umask(0o077)
    worker = args.worker.resolve(strict=True)
    identity = digest(worker)
    cases = []
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer:
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            for checkpoint in (False, True):
                for suffix in ("wal", "shm"):
                    for replacement in ("absent", "identical", "unrelated"):
                        with tempfile.TemporaryDirectory(prefix="ifw-close-") as folder:
                            cases.append(trial(worker, Path(folder), peer, checkpoint, suffix, replacement))
                if args.separated_pair:
                    for first in ("describe", "scan"):
                        with tempfile.TemporaryDirectory(prefix="ifw-pair-") as folder:
                            cases.append(trial(worker, Path(folder), peer, checkpoint, "wal", "absent", first))
            if args.busy_checkpoint:
                for first in (None, "describe", "scan"):
                    with tempfile.TemporaryDirectory(prefix="ifw-busy-") as folder:
                        mode = "absent" if first else "intact"
                        cases.append(trial(worker, Path(folder), peer, True, "wal", mode, first, busy=True))
        finally:
            peer.shutdown()
            thread.join()
    assert digest(worker) == identity
    print(json.dumps(dict(worker=identity, cases=cases), indent=2))


if __name__ == "__main__":
    main()

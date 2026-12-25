"""Verify ordinary and checkpoint shutdown against a displaced SQLite sidecar on Linux."""
import argparse
from contextlib import closing
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import threading

sys.path.insert(0, str(Path(__file__).resolve().parent))
from worker_flow import KEY, PHOTO, Peer


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def trial(worker, folder, peer, checkpoint, suffix, replacement):
    profile, media = folder / "profile", folder / "media"
    media.mkdir()
    peer.uploads = []
    env = dict(HOME=str(folder), TMPDIR=str(folder), PATH="/usr/bin:/bin",
               LANG="C.UTF-8", NO_PROXY="127.0.0.1")
    args = [str(worker), "--profile", str(profile)]

    def call(*command, draft=None):
        result = subprocess.run([*args, *command], text=True, capture_output=True, env=env,
                                input=json.dumps(draft) if draft else "", timeout=30)
        assert KEY not in result.stdout + result.stderr and result.returncode == 0, command
        return [json.loads(line) for line in result.stdout.splitlines()]

    original, = call("describe")
    call("save", draft=dict(original, serverUrl=f"http://127.0.0.1:{peer.server_port}/api",
                            allowInsecureHttp=True, apiKey=KEY, batchIntervalSeconds=1,
                            sources=[dict(path=str(media), mode="uploadAll", extensions=[".jpg"])]))
    call("scan")
    database = profile / "active/sync-state.db"
    with closing(sqlite3.connect(database)) as connection:
        assert connection.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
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
    assert json.loads(stderr)["error"] == "could not confirm a clean shutdown of the active database"
    assert all("checkpoint" not in json.loads(line) for line in stdout.splitlines())
    assert set(backups.iterdir()) == before
    if replacement == "absent":
        assert not sidecar.exists()
    else:
        assert sidecar.stat().st_ino == inode and sidecar.read_bytes() == data
        sidecar.rename(folder / "replacement")
    held.rename(sidecar)
    restored, = call("describe")
    assert restored["lastSuccessfulSync"] == clock
    scan, receipt = call("scan", "--checkpoint")
    assert scan["unchanged"] == 1 and not any(scan[k] for k in ("uploaded", "downloaded", "failed", "pending"))
    assert receipt["checkpoint"] and peer.uploads == [PHOTO]
    assert all(not database.with_name(f"{database.name}-{name}").exists() for name in ("wal", "shm"))
    return dict(case, restoredClock=True, cleanRetry=True, uploads=len(peer.uploads))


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
    with ThreadingHTTPServer(("127.0.0.1", 0), Peer) as peer:
        thread = threading.Thread(target=peer.serve_forever)
        thread.start()
        try:
            for checkpoint in (False, True):
                for suffix in ("wal", "shm"):
                    for replacement in ("absent", "identical", "unrelated"):
                        with tempfile.TemporaryDirectory(prefix="ifw-close-") as folder:
                            cases.append(trial(worker, Path(folder), peer, checkpoint, suffix, replacement))
        finally:
            peer.shutdown()
            thread.join()
    assert digest(worker) == identity
    print(json.dumps(dict(worker=identity, cases=cases), indent=2))


if __name__ == "__main__":
    main()

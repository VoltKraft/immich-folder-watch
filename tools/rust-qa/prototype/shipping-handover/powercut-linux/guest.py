"""Drive the ordinary package on two independently mounted synthetic ext4 disks."""
from contextlib import closing, contextmanager
from http.server import ThreadingHTTPServer
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading
import traceback

from worker_flow import Peer

SEED = Path("/mnt/ifw")
MEDIA = Path("/qa/run/media")
DEST = MEDIA.parent / "portable profile"
ACTIVE = DEST / "active"
SOURCE = Path.home() / ".var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch"
REGISTRY = Path.home() / ".local/share/immich-folder-watch-imports"
NEW = b"one new original after an acknowledged legacy import\n"


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def emit(kind, value):
    print(json.dumps(dict(kind=kind, value=value)), flush=True)


def worker(*args, reject=False, destination=DEST):
    result = subprocess.run(["/usr/local/bin/immich-folder-watch-worker", "--profile", destination, *args],
                            capture_output=True, text=True, timeout=60)
    if reject:
        require(result.returncode != 0 and not result.stdout, "Expected refusal")
        return json.loads(result.stderr)["error"]
    require(result.returncode == 0, (args, result.stderr))
    return [json.loads(line) for line in result.stdout.splitlines()]


def rows(directory):
    db = directory / "sync-state.db"
    wal = directory / "sync-state.db-wal"
    uri = db.as_uri() + ("?mode=ro" if wal.exists() else "?mode=ro&immutable=1")
    with closing(sqlite3.connect(uri, uri=True)) as conn:
        conn.row_factory = sqlite3.Row
        require(conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok", "SQLite integrity")
        tables = ("sync_entries", "sync_account_status", "sync_timestamp_repairs", "owned_albums")
        return {t: [dict(row) for row in conn.execute(f"SELECT rowid, * FROM {t} ORDER BY rowid")] for t in tables}


@contextmanager
def stopped_family(active):
    """Observe a stopped copy without letting SQLite rebuild the original WAL index."""
    def fingerprints(directory):
        files = {}
        for suffix in ("", "-wal", "-shm", "-journal"):
            path = directory / ("sync-state.db" + suffix)
            try:
                info = path.lstat()
            except FileNotFoundError:
                if not suffix:
                    raise
                continue
            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Unexpected SQLite family member")
            files[path.name] = (info.st_dev, info.st_ino, info.st_mtime_ns, info.st_size,
                                hashlib.sha256(path.read_bytes()).digest())
        return files

    original = fingerprints(active)
    with tempfile.TemporaryDirectory(prefix="ifw-before-retry-") as name:
        copy = Path(name)
        try:
            for member in original:
                shutil.copyfile(active / member, copy / member)
            copied = fingerprints(copy)
            if (fingerprints(active) != original or copied.keys() != original.keys()
                    or any(item[3:] != original[key][3:] or item[:2] == original[key][:2]
                           for key, item in copied.items())):
                raise ValueError("Stopped SQLite family changed during copy")
            yield copy
        finally:
            if fingerprints(active) != original:
                raise ValueError("Stopped SQLite family changed during observation")


def identity(path):
    return [path.stat().st_ino, sha(path), path.stat().st_mtime_ns]


def main(stage):
    os.umask(0o077)
    cfg = json.loads((SEED / "contract.json").read_text())
    require(sha(Path("/usr/local/bin/immich-folder-watch-worker")) == cfg["worker"], "Packaged executable")
    mounts = {p: subprocess.check_output(["findmnt", "-n", "-o", "UUID", "-T", p], text=True).strip()
              for p in ("/tmp/home", "/qa")}
    require(mounts == cfg["filesystems"] and len(set(mounts.values())) == 2, mounts)
    emit("boot", dict(id=Path("/proc/sys/kernel/random/boot_id").read_text().strip(), mounts=mounts,
                      worker=cfg["worker"], trial=cfg["trial"], stage=stage))
    for args in (["list", "--app", "--columns=application"], ["ps", "--columns=application"]):
        inventory = subprocess.run(["/usr/bin/flatpak", *args], text=True, capture_output=True, timeout=10)
        require(inventory.returncode == 0 and not inventory.stdout.strip(),
                (args, inventory.returncode, inventory.stdout, inventory.stderr))
    db = SOURCE / "sync-state.db"
    old = MEDIA / "shipping.jpg"
    new = MEDIA / "after-import.jpg"
    if stage == "import":
        SOURCE.mkdir(parents=True)
        MEDIA.mkdir(parents=True)
        REGISTRY.parent.mkdir(parents=True, exist_ok=True)
        require(not REGISTRY.exists() and not DEST.exists(), "Expected an unused import registry and destination")
        for name in cfg["source"]:
            shutil.copyfile(SEED / name, SOURCE / name)
        shutil.copyfile(SEED / old.name, old)
        os.utime(old, ns=(cfg["oldMtimeNs"], cfg["oldMtimeNs"]))
        # The donor and old original are independently durable pre-existing data.
        os.sync()
    donor = {p.name: identity(p) for p in (db, SOURCE / "config.yaml", old)}
    require({n: donor[n][1] for n in cfg["source"]} == cfg["source"] and
            donor[old.name][1:] == [cfg["oldSha256"], cfg["oldMtimeNs"]], "Original donor and media")
    require(rows(SOURCE) == cfg["before"], "Shipping SQLite mapping and clock")
    if stage == "import":
        emit("baseline", donor)
        result, = worker("import-legacy", SOURCE)
        require(result["alreadyImported"] is False, result)
        emit("ack", result)
        signal.pause()
        return
    recorded = json.loads((SEED / "observed.json").read_text())
    require(donor == recorded["import"]["baseline"], "The original donor or media changed across boots")
    receipt = recorded["import"]["ack"]["importedProfile"]
    require(DEST.is_dir() and not DEST.with_name(receipt["stagingName"]).exists(), "Published directory")
    for record in (REGISTRY / "installed-profile-v1.json", DEST / "legacy-import.json"):
        require(json.loads(record.read_text()) == receipt, "Stored acknowledgement at " + str(record))
    interrupted = cfg.get("lostUploadResponse", False)
    if interrupted and stage == "recover":
        with stopped_family(ACTIVE) as copied:
            before = rows(copied)
            require(before == cfg["before"] and sha(ACTIVE / "config.yaml") == cfg["source"]["config.yaml"]
                    and identity(new) == recorded["transfer"]["baseline"]["new"], "Pre-retry database, clock and source file")
        emit("beforeRetry", dict(rows=before, old=identity(old), new=identity(new), configSha256=sha(ACTIVE / "config.yaml")))
    repeat, = worker("import-legacy", SOURCE)
    require(repeat == dict(importedProfile=receipt, alreadyImported=True), "Idempotent handover")
    other = DEST.with_name("second-destination")
    refusal = worker("import-legacy", SOURCE, destination=other, reject=True)
    require("already exists" in refusal and not other.exists(), refusal)
    require(sha(ACTIVE / "config.yaml") == cfg["source"]["config.yaml"], "Imported YAML")
    handler = Peer
    if interrupted:
        from upload_relay import Relay
        handler = Relay
    with ThreadingHTTPServer(("127.0.0.1", cfg["port"]), handler) as peer:
        if interrupted:
            peer.origin = open("/dev/virtio-ports/org.ifw.origin", "r+b", buffering=0)
        peer.uploads, peer.rejected_key_requests, peer.upload_receipt = [], 0, {"id": "after-import-id"}
        threading.Thread(target=peer.serve_forever, daemon=True).start()
        if stage == "transfer":
            require(rows(ACTIVE) == cfg["before"], "All original rows after import power cut")
            settings, = worker("describe")
            original_clock = cfg["before"]["sync_account_status"][0]["last_successful_sync_utc"]
            require(settings["lastSuccessfulSync"] == original_clock, "Shipping account clock")
            first, = worker("scan")
            require(first["unchanged"] == 1 and not any(first[k] for k in ("uploaded", "failed", "pending", "downloaded"))
                    and not peer.uploads, first)
            with new.open("xb") as stream:
                stream.write(NEW)
                stream.flush()
                os.fsync(stream.fileno())
            fd = os.open(MEDIA, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            emit("baseline", dict(old=identity(old), new=identity(new), duplicateRefusal=refusal, scan=first))
            scan, result = worker("scan", "--checkpoint")
            require(not interrupted, "The worker returned before the host cut the unanswered upload")
            require(scan["uploaded"] == 1 and scan["unchanged"] == 1 and not any(scan[k] for k in ("failed", "pending", "downloaded"))
                    and peer.uploads == [NEW], (scan, len(peer.uploads)))
            emit("ack", dict(scan=scan, checkpoint=result["checkpoint"], uploadSha256=hashlib.sha256(NEW).hexdigest()))
            signal.pause()
            return
        require(identity(new) == recorded["transfer"]["baseline"]["new"] and new.read_bytes() == NEW, "New original")
        if interrupted:
            retry, generation = worker("scan", "--checkpoint")
            require(retry["uploaded"] == 1 and retry["unchanged"] == 1
                    and not any(retry[k] for k in ("downloaded", "failed", "pending"))
                    and peer.uploads == [{"id": "after-import-id", "status": "duplicate"}], retry)
            emit("retry", dict(scan=retry, checkpoint=generation["checkpoint"], responses=peer.uploads))
            peer.uploads.clear()
            selected = generation["checkpoint"]
        else:
            selected = recorded["transfer"]["ack"]["checkpoint"]
        restored, = worker("restore-copy", selected["sequence"])
        copy = restored["restoredCopy"]
        for k in ("sequence", "profileId", "configSha256", "databaseSha256"):
            require(copy[k] == selected[k], "Reopened checkpoint " + k)
        path = Path(copy["directory"])
        require(path.parent == DEST and sha(path / "config.yaml") == copy["configSha256"] == sha(ACTIVE / "config.yaml")
                and sha(path / "sync-state.db") == copy["databaseSha256"], "Checkpoint file digests")
        current = rows(ACTIVE)
        require(rows(path) == current, "All recovered rows and rowids")
        old_record, new_record = current["sync_entries"]
        require(old_record == cfg["before"]["sync_entries"][0] and new_record["asset_id"] == "after-import-id"
                and new_record["relative_path"] == new.name, "Old and new transfer identities")
        old_clock, = cfg["before"]["sync_account_status"]
        clock, = current["sync_account_status"]
        require(clock["rowid"] == old_clock["rowid"] and clock["account_scope"] == old_clock["account_scope"]
                and clock["last_successful_sync_utc"] > old_clock["last_successful_sync_utc"], "Transfer clock")
        opened, = worker("describe")
        scan, = worker("scan")
        require(opened["lastSuccessfulSync"] == clock["last_successful_sync_utc"] and scan["unchanged"] == 2 and
                not any(scan[k] for k in ("uploaded", "failed", "pending", "downloaded")) and not peer.uploads
                and rows(ACTIVE) == current and rows(SOURCE) == cfg["before"], "Fresh ordinary restart")
        emit("recovered", dict(scan=scan, repeatedUploads=len(peer.uploads), restored=copy,
                               rows=current, duplicateRefusal=refusal, new=identity(new), old=identity(old)))
        peer.shutdown()
        if interrupted:
            peer.origin.close()


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception:
        emit("error", traceback.format_exc())
        raise

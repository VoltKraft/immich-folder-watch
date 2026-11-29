"""Observe one acknowledged save or its recovery on an isolated guest ext4 disk."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import sqlite3
import subprocess
import sys
import time
import traceback

SEED = Path("/mnt/ifw")
BIN = Path("/usr/local/libexec/ifw-powercut")
ROOT = Path("/home/runner/work/immich-folder-watch/immich-folder-watch")
STORE = ROOT / "artifacts/rust"
MARK = b"ifw-recovery-profile-v1"
GEN_DIR = "ifw-backup-{:016x}"
HISTORY = "ifw-applied-0000000000000192"
TABLES = ("owned_albums", "sync_account_status", "sync_entries", "sync_timestamp_repairs")


def require(test, detail):
    if not test:
        raise RuntimeError(detail)


def emit(kind, value):
    print(json.dumps(dict(kind=kind, value=value), separators=(",", ":"), ensure_ascii=True), flush=True)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def ident(path):
    st = path.stat()
    return [os.major(st.st_dev), os.minor(st.st_dev), st.st_ino, st.st_nlink]


def logical(connection):
    require(connection.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity")
    tables = connection.execute("SELECT name FROM sqlite_schema WHERE type='table' ORDER BY name").fetchall()
    require([t for (t,) in tables] == list(TABLES), "Unexpected tables")
    return dict(schema=connection.execute("SELECT type,name,sql FROM sqlite_schema ORDER BY type,name").fetchall(),
                version=connection.execute("PRAGMA user_version").fetchone()[0],
                rows={t: connection.execute(f"SELECT rowid,* FROM {t} ORDER BY rowid").fetchall() for t in TABLES})


def invoke(binary, *args):
    p = subprocess.run([BIN / binary, *map(str, args)], cwd=ROOT, capture_output=True, timeout=45)
    require(p.returncode == 0, (binary, p.returncode, p.stdout, p.stderr))
    return dict(stdout=p.stdout.decode("utf-8"), stderr=p.stderr.decode("utf-8"), result=json.loads(p.stdout))


def immutable(db):
    with closing(sqlite3.connect(db.as_uri() + "?immutable=1", uri=True)) as c:
        return logical(c)


def observe(area):
    p = area / "profile"
    paths = [p, area / "backups", p / "sync-state.db", p / "writer.lock", p / HISTORY / "exchange.yaml", p / "config.yaml"]
    files = [p / HISTORY / "exchange.yaml", p / "config.yaml", p / HISTORY / "apply.manifest", area / "guard"]
    for sequence in (2, 402):
        directory = area / "backups" / GEN_DIR.format(sequence)
        require({x.name for x in directory.iterdir()} == {"config.yaml", "snapshot.db", "recovery.manifest"},
                "Unexpected recovery members")
        files.extend(sorted(directory.iterdir()))
    require(not (p / "settings-transactions").exists() and not list(p.glob("ifw-preparing-*")), "Pending entry")
    ids = [ident(path) for path in paths]
    encoded = b"".join(((major << 32) | minor).to_bytes(8, "big") + ino.to_bytes(16, "big")
                       for major, minor, ino, _ in ids)
    intent = (p / HISTORY / "apply.manifest").read_bytes()
    require(len(intent) == 324 and intent[:8] == b"IFWAPL01" and intent[-len(encoded):] == encoded,
            "Durable intent differs from the six native IDs")
    return dict(ids={str(path.relative_to(area)): val for path, val in zip(paths, ids, strict=True)},
                files={str(path.relative_to(area)): [ident(path), sha(path)] for path in files})


def main():
    os.umask(0o077)
    journal, stage = sys.argv[1:]
    cfg = json.loads((SEED / "contract.json").read_text())
    expect = cfg["cases"][journal]
    area = STORE / f"worker-backup-native/x86_64-unknown-linux-gnu/product-startup/{journal}/publication"
    p, backups = area / "profile", area / "backups"
    yaml, source = p / "config.yaml", p / "sync-state.db"
    require(os.getuid() == 19001 and os.geteuid() == 19001, "Expected synthetic unprivileged user")
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    fs = subprocess.check_output(["findmnt", "-n", "-o", "FSTYPE,UUID,MAJ:MIN,TARGET", "-T", STORE], text=True).split()
    require(fs[:2] == ["ext4", cfg["filesystems"][journal]] and fs[3] == str(STORE), "Unexpected test disk")
    require(sha(BIN / "storage_startup") == cfg["programs"]["storage_startup"] and
            sha(BIN / "initialize_profile") == cfg["programs"]["initialize_profile"], "Unexpected ELF")
    emit("boot", dict(id=boot, fs=fs, journal=journal, stage=stage, uid=os.getuid(), trial=cfg["trial"],
                      kernel=os.uname().release, architecture=os.uname().machine, programs=cfg["programs"]))
    if stage == "publish":
        area.mkdir(parents=True, mode=0o700)
        for d in (p, backups, p / "Média", p / "second"):
            d.mkdir(mode=0o700)
        for d in (p, area):
            (d / "qa.marker").write_bytes(MARK)
        (area / "guard").write_bytes(bytes.fromhex(cfg["guard"]))
        shutil.copyfile(SEED / "original.yaml", yaml)
        shutil.copyfile(SEED / (journal + ".db"), source)
        require(sha(source) == expect["donor"] and sha(yaml) == cfg["original"], "Donor mismatch")
        os.sync()
        with yaml.open("rb") as held, closing(sqlite3.connect(source)) as keeper:
            require(keeper.execute("PRAGMA journal_mode=" + journal).fetchone() == (journal,), "Journal selection")
            if journal == "wal":
                keeper.execute("PRAGMA wal_autocheckpoint=0")
                keeper.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            prior = sha(source)
            old_rows = logical(keeper)
            updated = keeper.execute("UPDATE sync_entries SET file_size=8742 WHERE relative_path='download.bin'")
            require(updated.rowcount == 1, "Expected one fixture activity row")
            keeper.commit()
            state = logical(keeper)
            require(state != old_rows, "Expected changed committed data")
            if journal == "wal":
                require(sha(source) == prior and Path(str(source) + "-wal").stat().st_size > 32, "Expected WAL-only edit")
            emit("baseline", dict(oldId=ident(yaml), guard=sha(area / "guard"), oldRows=old_rows,
                                  committed=state, mainBefore=prior, mainAfter=sha(source),
                                  walBytes=Path(str(source) + "-wal").stat().st_size if journal == "wal" else None))
            applied = invoke("storage_startup", "--publish-settings", area, journal, 2, expect["id"], cfg["original"], cfg["account"])
            ack = time.monotonic_ns()
            result = applied["result"]
            require(result["sequence"] == 402 and bytes(result["published"]).hex() == expect["new"] and
                    bytes(result["original"]).hex() == cfg["original"], "Unexpected application acknowledgement")
            require(os.path.samestat(os.fstat(held.fileno()), (p / HISTORY / "exchange.yaml").stat()) and
                    held.read() == (SEED / "original.yaml").read_bytes(), "Held original changed")
            inventory = observe(area)
            emit("ack", dict(applied=applied, inventory=inventory, sampleNs=time.monotonic_ns() - ack))
            # This process retains the real WAL writer and the old YAML descriptor until power loss.
            while True:
                signal.pause()
    elif stage == "recover":
        before = observe(area)
        require((p / HISTORY / "exchange.yaml").read_bytes() == (SEED / "original.yaml").read_bytes()
                and yaml.read_bytes() == (SEED / (journal + ".yaml")).read_bytes(), "Unexpected YAML after boot")
        wrong = subprocess.run([BIN / "storage_startup", "--resume-publish", area, "402", expect["id"], "00" * 32],
                               cwd=ROOT, capture_output=True, timeout=45)
        refusal = dict(exit=wrong.returncode, stdout=wrong.stdout.decode(), stderr=wrong.stderr.decode())
        require(refusal["exit"] == 1 and "ConfigApprovalMismatch" in refusal["stderr"] and observe(area) == before,
                ("Incorrect digest refusal", refusal))
        capture = invoke("storage_startup", "--resume-publish", area, 402, expect["id"], expect["new"])
        editor = invoke("storage_startup", "--reopen-published", area, expect["new"])
        checked = {}
        for seq in (2, 402):
            backup = backups / GEN_DIR.format(seq)
            verified = invoke("initialize_profile", "--verify-set", area, seq, expect["id"])
            require(bytes(verified["result"]["dbSha256"]).hex() == sha(backup / "snapshot.db")
                    and bytes(verified["result"]["configSha256"]).hex() == cfg["original"], "Generation digest")
            checked[str(seq)] = dict(verified=verified, logical=immutable(backup / "snapshot.db"))
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as db:
            require(db.execute("PRAGMA journal_mode").fetchone() == (journal,), "Journal after boot")
            live = logical(db)
        after = observe(area)
        require(before == after, "Recovery changed retained names or sealed files")
        emit("recovered", dict(before=before, after=after, wrongDigest=refusal, confirmed=capture, editor=editor, checked=checked, live=live))
    else:
        raise ValueError(stage)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        emit("error", traceback.format_exc())
        raise

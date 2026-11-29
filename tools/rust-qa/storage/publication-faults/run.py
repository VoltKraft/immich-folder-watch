"""Interrupt a source-bound release storage_startup at real Linux renameat2 boundaries."""
import argparse
from contextlib import closing
import fcntl
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import sqlite3
import subprocess

SCRIPT_DIR = Path(__file__).resolve().parent
REPO = SCRIPT_DIR.parents[3]
OUTPUT = REPO / "artifacts/rust/rw03-linux-publication-faults"
MARK = b"ifw-recovery-profile-v1"
GENERATION = 402
DONOR = REPO / "artifacts/rust/rw03-startup-oracle-local/continued-worker-lease-01/product-startup"
ACCOUNT = json.loads((REPO / "rust/tests/fixtures/legacy/linux/sqlite/sensitive.expected.json").read_bytes())["Account"]
CASES = ("control", "after-reserve", "before-exchange", "after-exchange", "before-retire", "after-retire")


def require(value, detail):
    if not value:
        raise ValueError(detail)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def save(path, value):
    with path.open("x") as f:
        json.dump(value, f, sort_keys=True, indent=2)
        f.write("\n")


def observe(file):
    meta = file.stat()
    return [meta.st_dev, meta.st_ino, meta.st_nlink, meta.st_size, sha(file.read_bytes())]


def snapshot(root):
    return {str(p.relative_to(root)): observe(p) for p in sorted(root.rglob("*")) if p.is_file()}


def logical(db):
    require(db.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "SQLite integrity check failed")
    tables = [x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")]
    require(set(tables) == {"owned_albums", "sync_entries", "sync_account_status", "sync_timestamp_repairs"},
            "Unexpected SQLite schema")
    return {str(t): db.execute(f"SELECT rowid,* FROM {t} ORDER BY rowid").fetchall() for t in tables}


def private(dir):
    dir.mkdir(mode=0o700)
    (dir / "qa.marker").write_bytes(MARK)
    return dir


def run_release(app, args, area, label):
    proc = subprocess.run([str(app), *map(str, args)], cwd=REPO, check=False, timeout=30, capture_output=True)
    (area / (label + ".stdout")).write_bytes(proc.stdout)
    (area / (label + ".stderr")).write_bytes(proc.stderr)
    if proc.returncode != 0:
        raise ValueError((label, proc.returncode, proc.stderr.decode()[-350:]))
    return json.loads(proc.stdout)


def trace(app, args, area, label):
    env = dict(os.environ, IFW_PUBLICATION_AREA=str(area), IFW_PUBLICATION_ELF=str(app), IFW_PUBLICATION_STOP=label,
               LANG="C", LC_ALL="C", DEBUGINFOD_URLS="")
    command = ["gdb", "-q", "-nx", "-nh", "--batch", "-iex", "set auto-load off", "-iex",
               "set debuginfod enabled off", "-x", str(SCRIPT_DIR / "observe_syscalls.py"), "--args", str(app), *map(str, args)]
    with (area / (label + ".gdb")).open("xb") as log:
        proc = subprocess.run(command, cwd=REPO, timeout=60, stdout=log, stderr=subprocess.STDOUT, env=env)
    require(proc.returncode == 0, f"Debugger failed for {label}; see {log.name}")
    data = json.loads((area / (label + "-syscalls.json")).read_bytes())
    require(data["stopped"] and data["writerBusyAtStop"] and (data["signal"] == "9" or label.startswith("fail-")),
            "Missing exact stop or retained writer lock")
    return data


def check_lock(profile):
    with (profile / "writer.lock").open("r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)


def compare_generation(folder, pre_copy, profile_bytes):
    require({p.name for p in folder.iterdir()} == {"config.yaml", "recovery.manifest", "snapshot.db"},
            "Unexpected rollback members")
    require((folder / "config.yaml").read_bytes() == profile_bytes, "Rollback config changed")
    for p in folder.iterdir():
        require(p.read_bytes() == (pre_copy / p.name).read_bytes(), "Backup changed since before publication")


def one(root, app, journal, case):
    area = private(root / case)
    phase = private(area / "profile")
    backups = area / "backups"
    backups.mkdir(mode=0o700)
    for name in ("Média", "second"):
        (phase / name).mkdir(mode=0o700)
    donor = DONOR / journal / "backups/ifw-backup-0000000000000066"
    source, yaml = phase / "sync-state.db", phase / "config.yaml"
    shutil.copyfile(donor / "snapshot.db", source)
    raw = (donor / "config.yaml").read_bytes()
    yaml.write_bytes(raw)
    old = observe(yaml)
    id_value = sha(f"synthetic-publication/{journal}/{case}".encode())
    publish = ["--publish-settings", area, journal, 2, id_value, sha(raw), ACCOUNT]
    pending = phase / "settings-transactions"
    history = phase / f"ifw-applied-{GENERATION:016x}"
    sealed = backups / f"ifw-backup-{GENERATION:016x}"
    with yaml.open("rb", buffering=0) as held, closing(sqlite3.connect(source)) as keeper:
        require(keeper.execute(f"PRAGMA journal_mode={journal}").fetchone() == (journal,), "Incorrect journal")
        keeper.execute("PRAGMA wal_autocheckpoint=0")
        original_db = sha(source.read_bytes())
        require(keeper.execute("UPDATE sync_entries SET file_size=8742 WHERE relative_path='download.bin'").rowcount == 1,
                "Missing synthetic activity row")
        keeper.commit()
        if journal == "wal":
            require(sha(source.read_bytes()) == original_db and Path(str(source) + "-wal").stat().st_size > 32,
                    "Expected committed activity only in the WAL")
        before_start = logical(keeper)
        if case == "control":
            initial = run_release(app, publish, area, "publish")
        else:
            initial = trace(app, publish, area, case)
        check_lock(phase)
        checked = (area / "checked.yaml").read_bytes()
        approved = sha(checked)
        require(checked != raw, "Expected an actual settings edit")
        resume = ["--resume-publish", area, GENERATION, id_value, approved]
        compare_generation(sealed, area / "before-publication", raw)
        pre_start = backups / "ifw-backup-0000000000000002"
        require((pre_start / "config.yaml").read_bytes() == raw, "Pre-start configuration changed")
        with closing(sqlite3.connect((pre_start / "snapshot.db").as_uri() + "?immutable=1", uri=True)) as db:
            require(logical(db) == before_start, "Pre-start backup differs from the independent state before publication")
        saved = snapshot(backups)
        require(len(saved) == 6, "Expected two complete backups")
        with closing(sqlite3.connect((sealed / "snapshot.db").as_uri() + "?immutable=1", uri=True)) as db:
            at_backup = logical(db)
            require(at_backup == logical(keeper), "Live database differs from the sealed checkpoint")
            require(db.execute("SELECT file_size FROM sync_entries WHERE relative_path='download.bin'").fetchall() == [(8742,)],
                    "Sealed backup lost committed activity")
        published = case in ("control", "after-exchange", "before-retire", "after-retire")
        archived = case in ("control", "after-retire")
        at_stop = (history if archived else pending)
        require(at_stop.is_dir() and not (pending if archived else history).exists(), "Unexpected reservation state")
        require(yaml.read_bytes() == (checked if published else raw), "Unexpected active document at interruption")
        exchange = at_stop / "exchange.yaml"
        require(exchange.read_bytes() == (raw if published else checked), "Unexpected exchange document")
        actual_old, actual_new = (exchange, yaml) if published else (yaml, exchange)
        require(observe(actual_old) == old and os.path.samestat(os.fstat(held.fileno()), actual_old.stat()),
                "Older settings lost their original file identity")
        new = observe(actual_new)
        before_state = {"active": observe(yaml), "exchange": observe(exchange), "intent": observe(at_stop / "apply.manifest")}
        fault = None
        if case in ("after-reserve", "before-exchange"):
            boundary = "fail-sync-pending" if case == "after-reserve" else "fail-sync-profile"
            fault = trace(app, resume, area, boundary)
            require(before_state == {"active": observe(yaml), "exchange": observe(exchange), "intent": observe(at_stop / "apply.manifest")}
                    and snapshot(backups) == saved and not history.exists(),
                    "Failed pre-exchange fsync changed original settings, reservation or backups")
            check_lock(phase)
        for label in ("resume", "confirm"):
            answer = run_release(app, resume, area, label)
            require(answer["sequence"] == GENERATION and bytes(answer["published"]).hex() == approved
                    and bytes(answer["original"]).hex() == sha(raw) and bytes(answer["snapshot"]).hex() == sha((sealed / "snapshot.db").read_bytes()),
                    "Recovered receipt differs from the sealed generation")
            require(observe(yaml) == new and observe(history / "exchange.yaml") == old and not pending.exists(),
                    "Recovery changed the selected file identities")
            require(observe(history / "apply.manifest") == before_state["intent"], "Intent identity or bytes changed")
        reopened = run_release(app, ["--reopen-published", area, approved], area, "fresh-editor")
        require(reopened == {"sha256": approved, "accountMatched": True} and held.read() == raw and saved == snapshot(backups)
                and logical(keeper) == at_backup, "Fresh editor or protected state differs")
        check_lock(phase)
    return {"case": case, "journal": journal, "first": initial, "fsyncFailure": fault,
            "oldFile": old, "newFile": new, "firstState": before_state, "generations": saved, "fresh": reopened}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path)
    parser.add_argument("sha256")
    parser.add_argument("trial")
    options = parser.parse_args()
    app = options.executable.resolve(strict=True)
    require(app.name == "storage_startup" and app.is_relative_to(REPO / "artifacts/rust")
            and sha(app.read_bytes()) == options.sha256, "Incorrect checkout or release executable")
    require(platform.machine() == "x86_64" and platform.system() == "Linux" and options.trial.isalnum(),
            "Requires native Linux x64 and a fresh trial name")
    os.umask(0o077)
    root = OUTPUT / options.trial
    root.mkdir(mode=0o700, parents=True)
    evidence = {"elfSha256": options.sha256, "kernel": platform.release(),
                "filesystem": subprocess.check_output(["findmnt", "-n", "-o", "FSTYPE", "-T", str(root)], text=True).strip(),
                "harnessSha256": {source.name: sha(source.read_bytes()) for source in (Path(__file__), SCRIPT_DIR / "observe_syscalls.py")},
                "debugger": subprocess.check_output(["gdb", "--version"], text=True).splitlines()[0], "cases": []}
    for journal in ("delete", "wal"):
        dirname = root / journal
        dirname.mkdir(mode=0o700)
        for case in CASES:
            row = one(dirname, app, journal, case)
            save(dirname / case / "checked.json", row)
            evidence["cases"].append(row)
            print(journal, case, flush=True)
    save(root / "result.json", evidence)
    print(sha((root / "result.json").read_bytes()))


if __name__ == "__main__":
    main()

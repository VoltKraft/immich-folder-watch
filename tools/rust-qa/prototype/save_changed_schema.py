"""Verify offline Save after a SQLite schema change between Describe and Save on Linux."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import subprocess
import sys
import tempfile


YAML = "active/config.yaml"
DB = "active/sync-state.db"
WAL = DB + "-wal"
SHM = DB + "-shm"
KEY = "synthetic-save-only"
CASES = {
    "control": "PRAGMA user_version=1",
    "version": "PRAGMA user_version=99",
    "application": "PRAGMA application_id=42",
    "table": "CREATE TABLE future_data(x)",
    "column": "ALTER TABLE sync_entries ADD COLUMN future_metadata TEXT",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def worker_digest(worker):
    digest = hashlib.sha256()
    with worker.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def snapshot(profile):
    """Keep identities as well as bytes to detect replacement with an identical file."""
    identities, contents = {}, {}
    for path in [profile, *profile.rglob("*")]:
        name = path.relative_to(profile).as_posix()
        info = path.lstat()
        assert info.st_uid == os.geteuid() and not info.st_mode & 0o077, name
        identities[name] = info.st_dev.to_bytes(8, "big") + info.st_ino.to_bytes(16, "big")
        if not stat.S_ISDIR(info.st_mode):
            assert stat.S_ISREG(info.st_mode) and info.st_nlink == 1, name
            contents[name] = path.read_bytes()
    return identities, contents


def change(database, mode, sql):
    if mode == "committed-wal":
        # Leave committed frames and their index, without SQLite's last-close checkpoint.
        subprocess.run([sys.executable, "-IB", "-c", """
import os, sqlite3, sys
db = sqlite3.connect(sys.argv[1])
assert db.execute('PRAGMA journal_mode=WAL').fetchone() == ('wal',)
db.execute('PRAGMA wal_autocheckpoint=0')
db.execute(sys.argv[2])
db.commit()
os._exit(0)
""", database, sql], check=True, timeout=15)
    else:
        journal = "wal" if mode == "closed-wal" else "delete"
        with closing(sqlite3.connect(database)) as db:
            assert db.execute("PRAGMA journal_mode=" + journal).fetchone() == (journal,)
            db.execute(sql)
            db.commit()


def check_fixture(home, mode, case, files):
    """Check the committed view on a copy and predict any SQLite read-side SHM rebuild."""
    wal = mode == "committed-wal"
    assert (WAL in files) == (SHM in files) == wal and DB + "-journal" not in files
    assert files[DB][18:20] == (b"\x01\x01" if mode == "delete" else b"\x02\x02")
    copy = home / "comparison.db"
    copy.write_bytes(files[DB])
    if wal:
        assert len(files[WAL]) > 32 and files[SHM]
        assert int.from_bytes(files[DB][60:64], "big") == 1
        for suffix in ("-wal", "-shm"):
            (home / (copy.name + suffix)).write_bytes(files[DB + suffix])
    with closing(sqlite3.connect(copy.as_uri() + "?mode=ro", uri=True)) as db:
        assert db.execute("PRAGMA user_version").fetchone() == (99 if case == "version" else 1,)
        assert db.execute("PRAGMA application_id").fetchone() == (42 if case == "application" else 0,)
        table = db.execute("SELECT name FROM sqlite_schema WHERE name='future_data'").fetchall()
        assert table == ([("future_data",)] if case == "table" else [])
        columns = [row[1] for row in db.execute("PRAGMA table_info(sync_entries)")]
        assert columns and ("future_metadata" in columns) == (case == "column")
    if wal:
        return (home / (copy.name + "-shm")).read_bytes()
    return None


def check_success(before, after, draft, reply):
    """Require the exact edit, original backup and transaction receipt in the private profile."""
    old_ids, old = before
    ids, files = after
    assert old[YAML].count(b"\n  maxAttempts: 5\n") == 1
    assert files[YAML] == old[YAML].replace(b"\n  maxAttempts: 5\n", b"\n  maxAttempts: 7\n")
    assert old_ids[YAML] != ids[YAML]
    assert reply == dict(draft, maxAttempts=7, revision=sha(files[YAML]))
    backup = "backups/settings-" + sha(old[YAML]) + ".yaml"
    receipt, = (files.keys() - old.keys()) - {backup}
    assert backup not in old and files[backup] == old[YAML]
    assert receipt == "backups/settings-receipt-" + sha(files[receipt]) + ".json"
    record = json.loads(files[receipt])
    assert record["format"] == "ifw-prototype-settings-v2" and record["uploadJournals"] == []
    assert bytes(record["profile"]).hex() == draft["profileId"]
    for key, name in (("writer", "active/writer.lock"), ("backupDirectory", "backups"), ("backup", backup)):
        assert bytes(record[key]) == ids[name]
    for key, identity, data in (("original", old_ids[YAML], old[YAML]), ("replacement", ids[YAML], files[YAML])):
        assert record[key] == [list(identity), list(hashlib.sha256(data).digest())]
    for name in ids.keys() - old_ids.keys() - files.keys():
        # The atomic publisher can leave private, empty staging directories.
        assert re.fullmatch(r"(active|backups)/\.ifw-internal-[0-9a-f]{32}", name)


def trial(worker, home, mode, case):
    profile = home / "profile"
    env = {"HOME": str(home), "LANG": "C.UTF-8"}
    for name in ("XDG_RUNTIME_DIR", "XDG_DATA_HOME", "XDG_CONFIG_HOME", "XDG_CACHE_HOME",
                 "FLATPAK_CONFIG_DIR", "FLATPAK_SYSTEM_DIR", "FLATPAK_USER_DIR"):
        (home / name).mkdir(mode=0o700)
        env[name] = str(home / name)

    def invoke(verb, edit=None, error=None):
        result = subprocess.run([worker, "--profile", profile, verb], cwd=home, env=env, timeout=15,
                                capture_output=True, input=json.dumps(edit).encode() if edit else b"")
        assert KEY.encode() not in result.stdout + result.stderr
        assert result.returncode == int(error is not None), (mode, case, verb, result.returncode)
        if error is not None:
            assert not result.stdout and json.loads(result.stderr) == {"error": error}
            return None
        assert not result.stderr
        return json.loads(result.stdout)

    setup = invoke("describe")
    setup.update(serverUrl="https://example.invalid/api", apiKey=KEY, sources=[])
    setup["logging"].update(level="none", target="file")
    saved = invoke("save", setup)
    draft = invoke("describe")
    assert saved == draft and draft["maxAttempts"] == 5 and draft["hasApiKey"]
    assert draft["logging"]["level"] == "none" and not draft["sources"]
    change(profile / DB, mode, CASES[case])
    before = snapshot(profile)
    old_ids, old = before
    assert sha(old[YAML]) == draft["revision"]
    expected_shm = check_fixture(home, mode, case, old)
    error = None
    if case != "control":
        error = "unsupported SQLite schema version 99" if case == "version" else "unsupported v1 table layout"
    reply = invoke("save", dict(draft, maxAttempts=7), error)
    after = snapshot(profile)
    ids, files = after
    for name, identity in old_ids.items():
        if name != YAML or error:
            assert ids[name] == identity, (mode, case, name)
    for name, data in old.items():
        if name != YAML or error:
            assert files[name] == (expected_shm if name == SHM else data), (mode, case, name)
    if error:
        assert ids == old_ids and files.keys() == old.keys()
    else:
        check_success(before, after, draft, reply)
        assert invoke("describe") == reply and snapshot(profile) == after
    return dict(journal=mode, case=case, error=error, originalSha256=sha(old[YAML]),
                savedSha256=sha(files[YAML]), databaseSha256=sha(files[DB]),
                walSha256=sha(files[WAL]) if WAL in files else None,
                shmChanged=old.get(SHM) != files.get(SHM))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--output", type=Path, required=True, help="new JSON file in an existing directory")
    args = parser.parse_args()
    if not __debug__ or sys.platform != "linux":
        parser.error("run on Linux with Python assertions enabled")
    if os.path.lexists(args.output) or not args.output.parent.is_dir():
        parser.error("--output requires a new file in an existing directory")
    os.umask(0o077)
    worker = args.worker.resolve(strict=True)
    digest = worker_digest(worker)
    results = []
    for mode in ("delete", "closed-wal", "committed-wal"):
        for case in CASES:
            with tempfile.TemporaryDirectory(prefix="ifw-save-schema-") as tmp:
                results.append(trial(worker, Path(tmp).resolve(), mode, case))
    assert worker_digest(worker) == digest
    refused = sum(item["error"] is not None for item in results)
    assert len(results) == 15 and refused == 12
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(dict(workerSha256=digest, refused=refused, saved=len(results) - refused,
                       results=results), stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()

"""Open and save imported C# layouts before the first watcher initializes SQLite.

Run on Linux in a private PID and network namespace with a fresh /tmp and
read-only mounts of this prototype directory and rust/tests/fixtures.
"""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / "shipping-handover"))
from first_claim import private_environment, snapshot

SQL = HERE.parents[2] / "rust/tests/fixtures/legacy/linux/sqlite/sensitive.sql"
YAML = HERE / "dotnet/filter-profile.yaml"
KEY = b"synthetic-prototype-test-key"
SCOPE = hashlib.sha256(b"http://127.0.0.1:1/api\n" + KEY).hexdigest()
STORED = "2024-02-29T06:04:05.1234567+00:00"
PROJECTED = "2024-02-29T04:04:05.1234567+00:00"


def stopped(path):
    """Inspect a cleanly closed main file without creating sidecars."""
    assert not list(path.parent.glob(path.name + "-*"))
    with closing(sqlite3.connect(path.as_uri() + "?immutable=1", uri=True)) as db:
        version, = db.execute("PRAGMA user_version").fetchone()
        entries = db.execute("SELECT rowid, * FROM sync_entries ORDER BY rowid").fetchall()
        history = db.execute("SELECT 1 FROM sqlite_schema WHERE name='sync_account_status'").fetchone()
        clocks = dict(db.execute("SELECT * FROM sync_account_status")) if history else None
        return version, entries, clocks


def trial(home, worker, version, history, configured):
    env = private_environment(home)
    profile = home / "profile"
    donor = home / ".var/app/io.github.voltkraft.immich-folder-watch/config/immich-folder-watch"
    donor.mkdir(parents=True)
    (donor.parent.parent / "synthetic-media").mkdir()
    yaml = YAML.read_bytes().replace(b"eventLog", b"file").replace(b"logDirectory: logs", b"logDirectory: ../../logs")
    assert KEY in yaml
    (donor / "config.yaml").write_bytes(yaml if configured else yaml.replace(KEY, b'""'))
    with closing(sqlite3.connect(donor / "sync-state.db")) as db:
        db.executescript(SQL.read_text(encoding="utf-8"))
        prior, = db.execute("SELECT account_scope FROM sync_entries WHERE relative_path='other-account.jpg'").fetchone()
        db.execute("UPDATE sync_entries SET account_scope=?, last_synchronized_at_utc=? WHERE account_scope=?",
                   (SCOPE, PROJECTED, prior))
        # Preserve the fixture's expired tombstone through ordinary startup expiry.
        db.execute("UPDATE sync_entries SET tombstone_expires_at_utc='9999-12-31T23:59:59.9999999+00:00' WHERE status=1")
        db.execute("UPDATE sync_account_status SET account_scope=?, last_successful_sync_utc=? WHERE account_scope=?",
                   (SCOPE, STORED, prior))
        if not history:
            db.execute("DROP TABLE sync_account_status")
            expected_clocks = {}
            for scope, stamp in db.execute(
                "SELECT account_scope, last_synchronized_at_utc FROM sync_entries WHERE status=0"
            ):
                expected_clocks[scope] = max(stamp, expected_clocks.get(scope, ""))
        else:
            expected_clocks = dict(db.execute("SELECT * FROM sync_account_status"))
        db.execute(f"PRAGMA user_version={version}")
        db.commit()
    original = snapshot(donor)
    before = stopped(donor / "sync-state.db")

    def run(*cmd, draft=None):
        result = subprocess.run([worker, "--profile", profile, *cmd], cwd=home, env=env, timeout=30,
                                capture_output=True, input=json.dumps(draft).encode() if draft else b"")
        assert KEY not in result.stdout + result.stderr
        assert result.returncode == 0 and not result.stderr, (version, history, configured, cmd[0], result.stderr)
        return json.loads(result.stdout)

    assert not run("import-legacy", donor)["alreadyImported"]
    database = profile / "active/sync-state.db"
    assert before == stopped(database)
    copy = snapshot(profile / "active")[Path(database.name)]
    expected = STORED if history else PROJECTED
    draft = run("describe")
    assert draft["hasApiKey"] == configured
    assert draft["lastSuccessfulSync"] == (expected if configured else None)
    saved = run("save", draft=dict(draft, apiKey=KEY.decode(), maxAttempts=7))
    assert saved["maxAttempts"] == 7 and saved["lastSuccessfulSync"] == expected
    assert run("describe") == saved and stopped(database) == before
    assert snapshot(profile / "active")[Path(database.name)] == copy
    assert run("watch")["lastSuccessfulSync"] == expected
    backup, = (profile / "backups").glob("ifw-backup-*/snapshot.db")
    assert stopped(backup) == before
    initialized, rows, clocks = stopped(database)
    assert initialized == 1 and rows == before[1] and clocks[SCOPE] == expected
    assert len(expected_clocks) >= 2 and clocks == expected_clocks
    reopened = run("describe")
    assert reopened["lastSuccessfulSync"] == expected and reopened["revision"] == saved["revision"]
    assert snapshot(donor) == original
    return dict(version=version, history=history, configured=configured, lastSuccessfulSync=expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    if not __debug__ or sys.platform != "linux":
        parser.error("run on Linux with Python assertions enabled")
    os.umask(0o077)
    worker = args.worker.resolve(strict=True)
    results = []
    for version in (0, 1):
        for history in (False, True):
            for configured in (True, False):
                with tempfile.TemporaryDirectory(prefix="ifw-save-legacy-") as tmp:
                    results.append(trial(Path(tmp), worker, version, history, configured))
    with worker.open("rb") as binary:
        print(json.dumps(dict(workerSha256=hashlib.file_digest(binary, "sha256").hexdigest(), results=results)))

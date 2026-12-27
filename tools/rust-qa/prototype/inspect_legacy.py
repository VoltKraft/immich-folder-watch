"""Exercise the packaged worker's read-only .NET profile inspection in synthetic storage."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import tempfile


def trial(worker, root):
    profile = root / "selected"
    profile.mkdir()
    home = root / "unused-home"
    env = dict(os.environ, HOME=str(home), XDG_CONFIG_HOME=str(home / "config"),
               XDG_DATA_HOME=str(home / "data"), LOCALAPPDATA=str(home / "local"))
    key = "test-key-must-never-be-printed"
    server = "https://private-profile-preview.example.invalid/api"
    media = root / "private media"

    def run(*args, success=True):
        proc = subprocess.run([worker, *args], env=env, stdin=subprocess.DEVNULL,
                              text=True, capture_output=True, timeout=15)
        assert all(value not in proc.stdout + proc.stderr for value in (key, server, str(media)))
        assert (proc.returncode == 0) == success, (args, proc.stderr)
        assert not home.exists() and not media.exists()
        return json.loads(proc.stdout if success else proc.stderr)

    def inspect():
        return run("inspect-legacy", profile)

    def contents():
        return {p.name: (p.stat().st_ino, hashlib.sha256(p.read_bytes()).hexdigest())
                for p in profile.iterdir()}

    run("inspect-legacy", success=False)
    run("inspect-legacy", root / "absent", success=False)
    run("inspect-legacy", profile, "extra", success=False)
    run("--profile", root / "absent", "inspect-legacy", success=False)
    assert not (root / "absent").exists()
    assert inspect() == {"settings": {"status": "missing"}, "occupiedNames": []}
    config = profile / "config.yaml"
    config.write_text(json.dumps({"immich": {"serverApiUrl": server, "apiKey": key},
                                  "watch": {"sources": [{"path": str(media), "syncMode": "sync"}]}}),
                      encoding="utf-8")
    db = profile / "sync-state.db"
    with closing(sqlite3.connect(db)) as writer:
        assert writer.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        writer.execute("CREATE TABLE observation (n INTEGER)")
        writer.execute("INSERT INTO observation VALUES (7)")
        writer.commit()
        before = contents()
        result = inspect()
        assert set(result["occupiedNames"]) == set(before) == {
            "config.yaml", "sync-state.db", "sync-state.db-shm", "sync-state.db-wal"}
        assert result["settings"] == {"status": "decoded", "watchFolders": 1}
        assert before == contents()
        assert writer.execute("SELECT n FROM observation").fetchall() == [(7,)]
    stopped = contents()
    assert set(inspect()["occupiedNames"]) == set(stopped) == {"config.yaml", "sync-state.db"}
    assert stopped == contents()
    config.write_bytes(b"watch: {}\n# \xff\n")
    lossy = contents()
    assert inspect()["settings"] == {"status": "lossyText"} and contents() == lossy
    config.write_bytes(b"watch: [")
    invalid = contents()
    assert inspect()["settings"] == {"status": "invalidYaml"} and contents() == invalid
    os.link(config, root / "second-name")
    run("inspect-legacy", profile, success=False)
    assert contents() == invalid
    return {"runningWal": result, "closedEntries": sorted(stopped), "invalidYamlReported": True,
            "lossyTextReported": True, "hardLinkedConfigRejected": True, "defaultProfileCreated": False}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="ifw-inspect-legacy-") as directory:
        print(json.dumps(trial(args.worker.resolve(strict=True), Path(directory)), indent=2))

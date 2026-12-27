"""Recheck the two final raw ext4 disks offline using debugfs and SQLite."""
import argparse
import json
from pathlib import Path
import re
import sqlite3
import subprocess
from contextlib import closing
import tempfile
import zipfile

from run import ARCHIVE_SHA, DEFAULT_ARCHIVE, require, sha


def observe(db):
    with closing(sqlite3.connect(db.as_uri() + "?mode=ro", uri=True)) as connection:
        require(connection.execute("PRAGMA integrity_check").fetchall() == [("ok",)], "Offline SQLite integrity")
        schema = connection.execute("SELECT type,name,sql FROM sqlite_schema ORDER BY type,name").fetchall()
        return {table: connection.execute(f'SELECT rowid,* FROM "{table}" ORDER BY rowid').fetchall()
                for kind, table, _ in schema if kind == "table"}, schema


def ext4(disk, command, cwd):
    return subprocess.run(["debugfs", "-R", command, disk], cwd=cwd, check=True, capture_output=True, text=True)


def check(area, archive):
    require(sha(archive) == ARCHIVE_SHA, "Expected original Ubuntu ZIP")
    report = json.loads((area / "result.json").read_bytes())
    checked = {}
    with tempfile.TemporaryDirectory() as temp, zipfile.ZipFile(archive) as z:
        for journal in ("delete", "wal"):
            base = area / journal
            result = report["cases"][journal]
            disk = base / "data.ext4"
            require(sha(disk) == result["dataDiskSha256"], "Raw disk digest")
            prefix = f"/worker-backup-native/x86_64-unknown-linux-gnu/product-startup/{journal}/publication/"
            dest = Path(temp, journal)
            dest.mkdir()
            for name, (_, _, inode, links) in result["nativeIds"].items():
                stdout = ext4(disk, "stat " + prefix + name, dest).stdout
                require(re.search(rf"^Inode: {inode} ", stdout) and re.search(rf"^Links: {links}\b", stdout, re.M),
                        f"Offline ext4 inode/link count differs for {name}")
            for n, (name, expected) in enumerate(result["backupFileDigests"].items()):
                extracted = dest / f"member-{n}"
                ext4(disk, f"dump {prefix}{name} {extracted.name}", dest)
                require(sha(extracted) == expected, "Offline file digest differs: " + name)
            donor = dest / "donor.db"
            donor.write_bytes(z.read(f"product-startup/{journal}/publication/checkpoint-control.db"))
            with closing(sqlite3.connect(donor)) as c:
                row = c.execute("UPDATE sync_entries SET file_size=8742 WHERE relative_path='download.bin'")
                require(row.rowcount == 1, "Offline activity control")
                c.commit()
            expected, schema = observe(donor)
            for n, rel in enumerate(["profile/sync-state.db"] +
                                    [f"backups/ifw-backup-{s:016x}/snapshot.db" for s in (2, 402)]):
                local = dest / f"state-{n}.db"
                ext4(disk, f"dump {prefix}{rel} {local.name}", dest)
                if n == 0:
                    # Reading SQLite may replay an original committed WAL into the disposable host copy.
                    stat = ext4(disk, "stat " + prefix + rel + "-wal", dest)
                    if re.match(r"^Inode: \d+", stat.stdout):
                        ext4(disk, f"dump {prefix}{rel}-wal {local.name}-wal", dest)
                require(observe(local) == (expected, schema), "Offline original donor and physical rowids differ")
            checked[journal] = dict(diskSha256=sha(disk), nativeObjects=len(result["nativeIds"]),
                                    files=len(result["backupFileDigests"]), sqliteFiles=3,
                                    rows={k: len(v) for k, v in expected.items()})
    return dict(resultSha256=sha(area / "result.json"), archiveSha256=ARCHIVE_SHA, cases=checked)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence", type=Path)
    parser.add_argument("--archive", type=Path, default=DEFAULT_ARCHIVE)
    args = parser.parse_args()
    print(json.dumps(check(args.evidence.resolve(strict=True), args.archive.resolve(strict=True)),
                     indent=2, sort_keys=True))

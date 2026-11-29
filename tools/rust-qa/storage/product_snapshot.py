"""Compare the RW-03 snapshot_rows executable with synthetic shipping SQLite state."""

import argparse
from collections import Counter
from contextlib import closing
import hashlib
import json
from pathlib import Path
import platform
import shutil
import sqlite3
import subprocess
import sys
import tempfile

# The local Windows guest uses the isolated embeddable Python distribution.
sys.path.insert(0, str(Path(__file__).resolve().parent))
from evidence import sha256, verify_fixture, write_json


CORPUS = Path(__file__).resolve().parents[3] / "rust/tests/fixtures/legacy"
HISTORY = {"sync_entries": "entry", "sync_account_status": "account"}
TABLES = {**HISTORY, "owned_albums": "album", "sync_timestamp_repairs": "repair"}
# Sealed evidence manifests from the signed 3.0.4 equal-size restart trials.
SIGNED_RUNS = {
    "31ee3b4030b9f7bbe1212b3201b7232163b770afac911b535669e862d8d37e88": "fedora-x64",
    "9823efeb592d9fab968d9e243bb0c7c0f40090c24307c4926193320473b13297": "ubuntu-x64",
    "f9760f3038815004444755a6b0df38c01f7bf737e4eedcb0f6654f6329732f79": "ubuntu-arm64",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_reference(path):
    # Only query a closed, private scratch database. Never open the release-worker originals.
    result = {}
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        require(db.execute("PRAGMA user_version").fetchone() == (1,), "Expected a version 1 database")
        db.row_factory = sqlite3.Row
        for table in TABLES:
            present = db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name=?", (table,))
            if present.fetchone() is not None:
                result[table] = [dict(row) for row in db.execute(f"SELECT rowid,* FROM {table} ORDER BY rowid")]
    return result


def field(value):
    if value is None:
        return "-"
    if type(value) is int:
        return str(value)
    return value.encode("utf-8").hex()


def members(path):
    return {p.name: sha256(p) for p in path.parent.glob(path.name + "*")}


def run_reader(reader, path, *, full=False, refusal=None):
    before = members(path)
    args = [reader, "--all-tables", path] if full else [reader, path]
    scan = subprocess.run(args, capture_output=True, timeout=30, check=False)
    require(before == members(path), f"Snapshot or sidecars changed in {path.name}")
    if refusal is not None:
        require(scan.returncode == 1 and not scan.stdout and scan.stderr.rstrip() == refusal,
                f"Expected the specific refusal for {path.name}, got exit {scan.returncode}: {scan.stderr!r}")
    else:
        require(scan.returncode == 0, f"Snapshot reader failed for {path.name}: {scan.stderr!r}")
    return scan.stdout


def compare_tables(reader, path, rows, *, full):
    tables = TABLES if full else HISTORY
    lines = ["\t".join([tag, *map(field, row.values())]) + "\n"
             for table, tag in tables.items() for row in rows.get(table, [])]
    expected = "".join(lines).encode("ascii")
    require(run_reader(reader, path, full=full) == expected, f"Typed row mismatch in {path.name} (full={full})")
    return {"rowStreamSha256": hashlib.sha256(expected).hexdigest(),
            "rows": {table: len(rows[table]) for table in tables if table in rows}}


def compare(reader, path, rows):
    history = compare_tables(reader, path, rows, full=False)
    complete = compare_tables(reader, path, rows, full=True)
    complete["repairPayloads"] = [
        {"rowid": row["rowid"], "sha256": hashlib.sha256(row["repair_json"].encode("utf-8")).hexdigest()}
        for row in rows.get("sync_timestamp_repairs", [])
    ]
    return {"databaseSha256": sha256(path), **history, "allTables": complete}


def corpus_cases(reader, scratch):
    results = {}
    for family in ("linux", "windows"):
        root = CORPUS / family
        verify_fixture(root, family)
        for mode in ("sensitive", "insensitive"):
            name = f"{family}-{mode}"
            path = scratch / (name + ".db")
            with closing(sqlite3.connect(path)) as db:
                db.executescript((root / "sqlite" / (mode + ".sql")).read_text(encoding="utf-8"))
            rows = read_reference(path)
            fixture = json.loads((root / "sqlite" / (mode + ".expected.json")).read_bytes())
            require({t["Name"] for t in fixture["Snapshot"]["Tables"]} == set(rows) == set(TABLES),
                    f"Expected all four shipping tables in {name}")
            for table in fixture["Snapshot"]["Tables"]:
                actual = [tuple(row[c] for c in table["Columns"]) for row in rows[table["Name"]]]
                require(Counter(actual) == Counter(map(tuple, table["Rows"])), f"Changed C# export in {name}")
            results[name] = compare(reader, path, rows)
    return results


def signed_cases(reader, scratch, source):
    evidence = source / "evidence.sha256"
    digest = sha256(evidence)
    require(digest in SIGNED_RUNS, "Expected a sealed synthetic signed-worker restart trial")
    name = SIGNED_RUNS[digest]
    checksums = {name: checksum for checksum, name in
                 (line.split("  ", 1) for line in evidence.read_text().splitlines())}
    report_file = source / "result.json"
    require(sha256(report_file) == checksums["result.json"], "Release-worker report checksum differs")
    report = json.loads(report_file.read_bytes())
    require(report["passed"] and report["changedContentRestart"]["passed"] and report["userInstallationEmpty"]
            and report["verifiedSigningKey"] == "4ED65AC1C14D559C721C7A8B44B33451708EAD7D",
            "Expected a successful signed release-worker restart")
    results = {}
    for phase in ("original", "restarted"):
        path = scratch / (name + "-" + phase + ".db")
        source_file = source / (phase + ".db")
        shutil.copyfile(source_file, path)
        require(sha256(path) == checksums[source_file.name], "Detached release-worker database checksum differs")
        rows = read_reference(path)
        launch = report["changedContentRestart"]["launches"][phase]
        require(launch["exit"] == 0 and launch["instancesExited"] and launch["originalExited"],
                "Release-worker snapshot lacks a verified shutdown")
        require({r["relative_path"]: r for r in rows["sync_entries"]} == launch["entries"],
                "Physical mappings differ from the recorded release-worker mappings")
        account, = rows["sync_account_status"]
        require(all(account["account_scope"] == r["account_scope"] for r in rows["sync_entries"])
                and account["last_successful_sync_utc"] == launch["lastSync"], "Release-worker account clock differs")
        results[phase] = compare(reader, path, rows)
    return name, {"manifestSha256": digest, "reportSha256": checksums["result.json"], "phases": results}


def optional_table_cases(reader, scratch, corpus):
    old_layouts = {}
    cases = json.loads((CORPUS / "linux/sqlite/sensitive.legacy-schema-cases.json").read_bytes())
    for case in cases:
        if case["UserVersion"] != 1:
            continue
        removed = case["RemovedTables"]
        require(set(removed) <= set(TABLES) - {"sync_entries"}, "Unexpected optional table in the C# fixture")
        layout = scratch / (case["Name"] + ".db")
        shutil.copyfile(corpus, layout)
        with closing(sqlite3.connect(layout)) as db:
            for table in removed:
                db.execute(f"DROP TABLE {table}")
        old_layouts[case["Name"]] = compare(reader, layout, read_reference(layout))
    require(len(old_layouts) == 8, "Expected all eight historical v1 layouts")

    malformed = {}
    for table, column in (("owned_albums", "directory_key"), ("sync_timestamp_repairs", "repair_json")):
        path = scratch / ("invalid-" + table + ".db")
        shutil.copyfile(corpus, path)
        with closing(sqlite3.connect(path)) as db:
            db.execute(f"ALTER TABLE {table} RENAME COLUMN {column} TO unexpected")
        history = compare_tables(reader, path, read_reference(path), full=False)
        run_reader(reader, path, full=True, refusal=b"unsupported v1 table layout")
        malformed[table] = {"history": history, "unchangedFiles": members(path)}
    return old_layouts, malformed


def additional_cases(reader, scratch):
    corpus = scratch / "linux-sensitive.db"
    legacy = scratch / "historical.db"
    shutil.copyfile(corpus, legacy)
    with closing(sqlite3.connect(legacy)) as db:
        db.executescript("""DROP TABLE sync_account_status;
            UPDATE sync_entries SET rowid=-71, source_key='historical/source',
                                    relative_path_key='historical/relative' WHERE rowid=1;""")
    historical = compare(reader, legacy, read_reference(legacy))
    old_layouts, malformed = optional_table_cases(reader, scratch, corpus)

    auxiliary = scratch / "auxiliary.db"
    shutil.copyfile(corpus, auxiliary)
    with closing(sqlite3.connect(auxiliary)) as db:
        db.execute("UPDATE owned_albums SET rowid=-rowid, source_key='Stored Source', directory_key='Album/' || rowid")
        (payload,), = db.execute("SELECT repair_json FROM sync_timestamp_repairs")
        # Preserve semantic JSON while changing literal layout, escaping and key order.
        reformatted = "\n" + json.dumps(json.loads(payload), indent=1, sort_keys=True, ensure_ascii=False) + "\r\n"
        db.execute("""UPDATE sync_timestamp_repairs SET rowid=-71, source_key='Stored Source',
                      relative_path_key='Straße/σς', repair_json=?""", (reformatted,))
        db.commit()
    auxiliary_rows = compare(reader, auxiliary, read_reference(auxiliary))

    future = scratch / "future.db"
    shutil.copyfile(corpus, future)
    with closing(sqlite3.connect(future)) as db:
        db.execute("PRAGMA user_version=99")
    for full in (False, True):
        run_reader(reader, future, full=full, refusal=b"unsupported SQLite schema version 99")

    # Freeze complete committed WAL bytes from an idle synthetic writer. Close it before the trial.
    writer = scratch / "writer.db"
    frozen = scratch / "frozen.db"
    shutil.copyfile(corpus, writer)
    with closing(sqlite3.connect(writer)) as db:
        require(db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",), "WAL mode unavailable")
        db.execute("PRAGMA wal_autocheckpoint=0")
        db.execute("PRAGMA user_version=99")
        require(db.execute("PRAGMA user_version").fetchone() == (99,), "Future version missing from WAL")
        shutil.copyfile(writer, frozen)
        shutil.copyfile(str(writer) + "-wal", str(frozen) + "-wal")
    require(int.from_bytes(frozen.read_bytes()[60:64], "big") == 1, "Main header must still report version 1")
    for full in (False, True):
        run_reader(reader, frozen, full=full, refusal=b"expected a standalone rollback-format snapshot")
    return {"historicalStoredKeysAndMissingAccountTable": historical,
            "historicalV1Layouts": old_layouts, "malformedOptionalTables": malformed,
            "storedAlbumKeysAndLiteralRepairJson": auxiliary_rows,
            "refusedWithoutChanges": {"unsupportedVersion": members(future), "committedWalOnlyVersion": members(frozen)}}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reader", type=Path, required=True, help="compiled snapshot_rows Cargo example")
    parser.add_argument("--signed-run", type=Path, action="append", default=[],
                        help="sealed original or extracted signed-worker evidence directory, repeatable")
    parser.add_argument("--output", type=Path, required=True, help="write comparison receipt")
    args = parser.parse_args()
    reader = args.reader.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix="ifw-rw03-snapshots-") as directory:
        scratch = Path(directory).resolve()
        corpus = corpus_cases(reader, scratch)
        adverse = additional_cases(reader, scratch)
        signed = dict(signed_cases(reader, scratch, source) for source in args.signed_run)
        require(len(signed) == len(args.signed_run), "Duplicate signed-worker evidence directory")
    write_json(args.output, {"host": [platform.system(), platform.machine()], "readerSha256": sha256(reader),
                             "corpus": corpus, "additionalCases": adverse, "signedWorkerRuns": signed})
    print(f"Verified both snapshot views on {len(corpus)} C# corpus snapshots, "
          f"{len(signed) * 2} signed-worker snapshots, eight historical v1 layouts, "
          "two stored-key cases, two malformed optional tables and two file refusals.")


if __name__ == "__main__":
    main()

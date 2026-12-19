"""Verify the closed native repair exchange and its shipping C# control."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3

from evidence import sha256


TABLES = ("owned_albums", "sync_account_status", "sync_entries", "sync_timestamp_repairs")
CASE_MAP_SHA256 = "02c4363688e37251e1169559be56231d6e9c398ba046ea3773cdf037df72cd2f"


def rows(db):
    if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
        raise ValueError("Invalid repair database")
    if db.execute("PRAGMA user_version").fetchone() != (1,):
        raise ValueError("Unexpected repair schema version")
    return {name: db.execute(f"SELECT rowid, * FROM {name} ORDER BY rowid").fetchall() for name in TABLES}


def closed_rows(path):
    if any(Path(str(path) + suffix).exists() for suffix in ("-wal", "-shm", "-journal", ".ifw-repair-qa")):
        raise ValueError("Expected a closed standalone repair database")
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA journal_mode").fetchone() != ("delete",):
            raise ValueError("Expected detached repair evidence")
        return rows(db)


def check_worker_generations(area, signed, actions, digest):
    receipt = area / "worker-receipts.json"
    if sha256(receipt) != digest:
        raise ValueError("The storage worker receipt changed")
    observed = json.loads(receipt.read_bytes())
    if len(observed) != len(actions):
        raise ValueError("Missing queued repair generation")
    for ordinal, (item, (name, code, unchanged)) in enumerate(zip(observed, actions)):
        if item["name"] != name or type(item["failedWrites"]) is not int or item["failedWrites"] != int(code != 0):
            raise ValueError("The storage worker failed-write count differs from the repair outcome")
        views = {}
        for role in ("before", "returned", "reference"):
            path = area / f"worker-{ordinal:02d}" / (role + ".db")
            if sha256(path) != item[role]:
                raise ValueError("The original repair generation changed")
            views[role] = closed_rows(path)
        before, returned, reference = (views[role] for role in ("before", "returned", "reference"))
        if (before == returned) != unchanged:
            raise ValueError("Unexpected change to rows or rowids after the queued repair")
        if any(before[table] != returned[table] for table in ("owned_albums", "sync_account_status")):
            raise ValueError("A queued repair changed ownership or a synchronization clock")
        for table in ("sync_entries", "sync_timestamp_repairs"):
            others_before = [row for row in before[table] if row[1] != signed["Account"]]
            others_returned = [row for row in returned[table] if row[1] != signed["Account"]]
            if others_before != others_returned:
                raise ValueError("A queued repair changed a different account")
        # Allow JSON spelling differences only in the selected account's journal.
        for view in (returned, reference):
            view["sync_timestamp_repairs"] = [
                (*row[:-1], json.loads(row[-1])) if row[1] == signed["Account"] else row
                for row in view["sync_timestamp_repairs"]]
        if returned != reference:
            raise ValueError("The archived shipping and queued repair generations disagree")


def observation(output, writer, os_name, arch, *, queued=False, assembly=None):
    result = json.loads((output / "result.json").read_bytes())
    if (result["os"], result["arch"], result["writerSha256"]) != (os_name, arch, sha256(writer)):
        raise ValueError("Repair trials used a different native target or writer")
    if [case["mode"] for case in result["cases"]] != ["sensitive", "insensitive"]:
        raise ValueError("Missing shipping case mode in repair exchange")
    root = Path(__file__).resolve().parents[3]
    if queued:
        programs = {p.name: sha256(p) for p in (writer, assembly, assembly.with_name("ImmichFolderWatch.Core.dll"))}
        if result["programs"] != programs or {p.name: sha256(p) for p in (output / "programs").iterdir()} != programs:
            raise ValueError("The retained native repair writer or shipping store differs from the build")
        profile = result["workerProfile"]
        if profile not in ("unicode-15.1.0", "unicode-17.0.0", "managed-invariant-10.0.12"):
            raise ValueError("Unknown native repair worker casing profile")
        table = root / "rust/crates/ifw-persistence/src/mapping" / (profile + ".tsv")
        original = table.read_bytes()
        digest = sha256(table)
        if (output / "invariant-uppercase.tsv").read_bytes() != original or result["caseMapSha256"] != digest or result["nativeCasing"] != {
                "scannedScalars": 0x110000 - 0x800, "changedScalars": len(original.splitlines()) - 1,
                "contextBatchChecked": True, "tableSha256": digest}:
            raise ValueError("The native .NET full casing scan differs from the worker's product table")
    elif result["caseMapSha256"] != CASE_MAP_SHA256 or sha256(root / "tools/rust-qa/legacy/casing/unicode-15.1.0.tsv") != CASE_MAP_SHA256:
        raise ValueError("Repair trials used a different Unicode case reference")
    fixtures = root / "rust/tests/fixtures/legacy" / os_name / "sqlite"
    for case in result["cases"]:
        mode = case["mode"]
        area = output / mode
        actions = [
            ("save-empty", 0, False), ("save-idempotent", 0, True),
            ("save-path-case", 0, mode == "insensitive"),
        ]
        if mode == "sensitive":
            actions.append(("clear-distinct-path", 0, False))
        actions.extend([
            ("reject-save-conflict", 3, True), ("reject-pending-conflict", 3, True),
            ("reject-pending-conflict-with-null", 3, True),
            ("reject-wrong-identity", 5, True), ("reject-stale-mapping", 4, True),
            ("clear-stale-with-null", 0, False), ("absent-pending", 0, True),
            ("reject-wrong-identity-when-absent", 5, True), ("reject-missing-mapping", 4, True),
            ("clear-missing-with-null", 0, False), ("complete-shipping-pending", 0, False),
        ])
        checked = [(step["name"], step["exit"], step["preserved"]) for step in case["actions"]]
        reasons = {0: "", 3: "a different timestamp repair is pending",
                   4: "the original synchronization mapping changed", 5: "the updated mapping identifies a different file"}
        if checked != actions or any(step["exit"] and step["stderr"] != reasons[step["exit"]] for step in case["actions"]):
            raise ValueError(f"Missing native repair action or rejection in {mode}")
        members = {step["intent"] for step in case["actions"]}
        members.update(step["update"] for step in case["actions"] if step["update"] not in (None, "-"))
        if members != set(case["inputs"]):
            raise ValueError(f"Missing repair transaction inputs for {mode}")
        for member, digest in case["inputs"].items():
            if member != digest + ".json" or len(digest) != 64 or any(c not in "0123456789abcdef" for c in digest):
                raise ValueError("Invalid repair input member")
            if digest != sha256(area / member):
                raise ValueError("The repair exchange input differs from the C# payload")
        sql = fixtures / f"{mode}.sql"
        if case["fixtureSha256"] != sha256(sql):
            raise ValueError("Repair fixture SQL differs from the original corpus")
        with closing(sqlite3.connect(":memory:")) as db:
            db.executescript(sql.read_text(encoding="utf-8"))
            baseline = rows(db)
        snapshots = {}
        for role, digest in (("original", "originalSha256"), ("reference", "referenceSha256"),
                             ("returned", "returnedSha256"), ("rust-pending", "rustPendingSha256"),
                             ("shipping-pending", "shippingPendingSha256")):
            path = area / (role + ".db")
            if case[digest] != sha256(path):
                raise ValueError(f"Repair {role} database digest differs in {mode}")
            snapshots[role] = closed_rows(path)
        if snapshots["original"] != baseline or snapshots["returned"] != snapshots["reference"]:
            raise ValueError("The original fixture or final Rust/C# repair rows differ")
        final = snapshots["returned"]
        if any(baseline[name] != final[name] for name in ("owned_albums", "sync_account_status")):
            raise ValueError("Repair exchange changed album ownership or an account clock")
        [pending] = baseline["sync_timestamp_repairs"]
        [control] = final["sync_timestamp_repairs"]
        expected = json.loads((fixtures / f"{mode}.expected.json").read_bytes())
        if queued:
            check_worker_generations(area, expected, actions, result["workerReceipts"][mode])
        expected_repair = json.loads(pending[4])
        expected_control = {**expected_repair, "OriginalEntry": {
            **expected_repair["OriginalEntry"], "AccountScope": expected["OtherAccount"]}}
        if control[1:4] != (expected["OtherAccount"], *pending[2:4]) or json.loads(control[4]) != expected_control:
            raise ValueError("Repair exchange changed the other account's control journal")
        for role in ("rust-pending", "shipping-pending"):
            stage = snapshots[role]
            if any(stage[table] != baseline[table] for table in TABLES[:-1]):
                raise ValueError(f"Collateral changes in {role}")
            journals = stage["sync_timestamp_repairs"]
            [target_journal] = [row for row in journals if row[1:4] == pending[1:4]]
            if json.loads(target_journal[4]) != expected_repair:
                raise ValueError(f"Incorrect stored repair fields in {role}")
            remaining = [row for row in journals if row != target_journal]
            if remaining != ([control] if role == "shipping-pending" else []):
                raise ValueError(f"Incorrect unrelated journal rows in {role}")
        entries = baseline["sync_entries"]
        update = json.loads((area / case["actions"][-1]["update"]).read_bytes())["OriginalEntry"]
        target = next(row for row in entries if (row[1], row[3], row[5]) == pending[1:4])
        changed = list(target)
        changed[6], changed[8], changed[9], changed[12] = (
            update["AssetId"], update["FileSize"], update["LastWriteTimeUtc"], update["LastSynchronizedAtUtc"])
        if [tuple(changed) if row == target else row for row in entries] != final["sync_entries"]:
            raise ValueError("Unexpected change to the repair mapping, rowids, tombstones or unaffected rows")
    return result

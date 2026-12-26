"""Observe an acknowledged NTFS save and reopen it on the next boot of the same test guest."""
from contextlib import closing
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import subprocess
import sys
import time
import traceback

if os.name == "nt":
    import _winapi
    import msvcrt

DVD = Path(__file__).resolve().parent
MARK = b"ifw-recovery-profile-v1"
SEQ = "0000000000000192"
TABLES = ("owned_albums", "sync_account_status", "sync_entries", "sync_timestamp_repairs")


def require(ok, name):
    if not ok:
        raise ValueError(name)


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def handle_id(handle):
    info = ctypes.WinDLL("kernel32", use_last_error=True).GetFileInformationByHandleEx
    info.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    info.restype = wintypes.BOOL
    buf = ctypes.create_string_buffer(24)
    if not info(handle, 18, buf, len(buf)):
        raise ctypes.WinError(ctypes.get_last_error())
    return (buf.raw[:8][::-1] + buf.raw[8:][::-1]).hex()


def identity(path):
    require(not path.lstat().st_file_attributes & 0x400, "Unexpected reparse point")
    handle = _winapi.CreateFile(str(path), 0x80, 7, 0, 3, 0x02200000, 0)
    try:
        return handle_id(handle)
    finally:
        _winapi.CloseHandle(handle)


def shared_reader(path):
    handle = _winapi.CreateFile(str(path), 0x80000000, 7, 0, 3, 0x00200000, 0)
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except OSError:
        _winapi.CloseHandle(handle)
        raise
    return os.fdopen(fd, "rb")


def seed_file(donor, destination):
    with donor.open("rb") as source, destination.open("xb") as out:
        shutil.copyfileobj(source, out)
        out.flush()
        os.fsync(out.fileno())


def checked_yaml(path, expected, expected_id):
    with shared_reader(path) as file:
        info = os.fstat(file.fileno())
        actual_id = handle_id(msvcrt.get_osfhandle(file.fileno()))
        require(stat.S_ISREG(info.st_mode) and not (info.st_file_attributes & 0x400)
                and info.st_nlink == 1 and actual_id == expected_id, "Wrong NTFS file for " + path.name)
        actual = file.read(len(expected) + 1)
        require(info.st_size == len(expected) and actual == expected, "Wrong bytes for " + path.name)
        return [actual_id, info.st_nlink, len(actual), hashlib.sha256(actual).hexdigest()]


def observed_yamls(profile, record, original, approved):
    require(len(record) == 372 and record[-48:-24] != record[-24:], "Invalid recorded YAML identities")
    return {
        "rollback": checked_yaml(profile / ("ifw-apply-" + SEQ + ".rollback.yaml"), original, record[-48:-24].hex()),
        "active": checked_yaml(profile / "config.yaml", approved, record[-24:].hex()),
    }


def logical(db):
    require(db.execute("pragma integrity_check").fetchall() == [("ok",)], "SQLite integrity")
    schema = db.execute("select type,name,tbl_name,sql from sqlite_schema order by type,name").fetchall()
    require(tuple(item[1] for item in schema if item[0] == "table") == TABLES, "SQLite tables")
    rows = {name: db.execute(f"select rowid,* from {name} order by rowid").fetchall() for name in TABLES}
    contents = [db.execute("pragma user_version").fetchone()[0], schema, rows]
    return hashlib.sha256(json.dumps(contents, separators=(",", ":"), sort_keys=True).encode()).hexdigest()


def disk_state(path):
    with closing(sqlite3.connect(path.as_uri() + "?immutable=1", uri=True)) as conn:
        return logical(conn)


def generation_bytes(directory):
    return {name: sha(directory / name) for name in ("config.yaml", "snapshot.db", "recovery.manifest")}


def live_family(database):
    values = {}
    for suffix in ("", "-wal", "-shm", "-journal"):
        p = Path(str(database) + suffix)
        if p.exists():
            values[suffix] = [identity(p), p.stat().st_size, sha(p)]
    return values


def inventory(area, cfg, case):
    p, b = area / "profile", area / "backups"
    prefix = "ifw-apply-" + SEQ
    record = b / (prefix + ".manifest")
    paths = [p, b, p / "writer.lock", p / "sync-state.db", b / ("ifw-settings-" + SEQ) / "proposed.yaml",
             p / (prefix + ".receipt"), p / (prefix + ".rollback.yaml"), p / "config.yaml"]
    ids = [identity(path) for path in paths]
    require(len(set(ids)) == 8, "Duplicate recorded NTFS identity")
    receipt, old, active = paths[-3:]
    archive = p / (prefix + ".applied")
    require(identity(archive) == ids[5] and archive.stat().st_nlink == receipt.stat().st_nlink == 2,
            "Archived receipt does not share the live identity")
    require(old.stat().st_nlink == active.stat().st_nlink == 1 and sha(old) == cfg["original"]
            and sha(active) == case["approved"] == sha(paths[4]), "Wrong surviving YAML")
    for entry in ("settings-transactions", prefix + ".candidate.yaml", prefix + ".withdrawn"):
        require(not os.path.lexists(p / entry), "Unexpected transaction name " + entry)
    captured = {}
    for sequence in (2, 402):
        g = b / f"ifw-backup-{sequence:016x}"
        require(sorted(x.name for x in g.iterdir()) == ["config.yaml", "recovery.manifest", "snapshot.db"], "Incomplete backup")
        raw = b"IFWREC01" + sequence.to_bytes(8, "big") + bytes.fromhex(case["profileId"]) + bytes((1, 7, 0, 0))
        for name in ("config.yaml", "snapshot.db"):
            f = g / name
            raw += f.stat().st_size.to_bytes(8, "big") + bytes.fromhex(sha(f))
        require((g / "recovery.manifest").read_bytes() == raw and sha(g / "config.yaml") == cfg["original"], "Backup manifest")
        captured[str(sequence)] = {"manifest": raw.hex(), "logical": disk_state(g / "snapshot.db")}
    expected = (b"IFWAPW01" + bytes.fromhex(captured["402"]["manifest"])
                + active.stat().st_size.to_bytes(8, "big") + bytes.fromhex(case["approved"] + "".join(ids)))
    require(len(expected) == 372 and all(f.read_bytes() == expected for f in (record, archive, receipt)), "Receipt readback")
    return {"ids": ids, "receipt": expected.hex(), "backups": captured}


def surviving_names(area):
    p, b = area / "profile", area / "backups"
    rows = {}
    paths = [p / "config.yaml", p / "sync-state.db", p / "writer.lock", p / "settings-transactions",
             b / ("ifw-apply-" + SEQ + ".manifest"), b / ("ifw-settings-" + SEQ) / "proposed.yaml"]
    paths += [p / ("ifw-apply-" + SEQ + "." + suffix)
              for suffix in ("rollback.yaml", "candidate.yaml", "receipt", "applied", "withdrawn")]
    for directory in (b / f"ifw-backup-{i:016x}" for i in (2, 402)):
        paths.extend(directory / f for f in ("config.yaml", "snapshot.db", "recovery.manifest"))
    for path in paths:
        key = path.relative_to(area).as_posix()
        if not os.path.lexists(path):
            rows[key] = None
            continue
        require(path.is_file() and not path.lstat().st_file_attributes & 0x400, "Unexpected fixture object")
        rows[key] = [identity(path), path.stat().st_nlink, path.stat().st_size, sha(path)]
    return {"files": rows, "databaseFamily": live_family(p / "sync-state.db")}


def invoke(command, allowed=None):
    p = subprocess.run([str(x) for x in command], capture_output=True, timeout=90)
    if allowed:
        require(p.returncode == 1 and not p.stdout and allowed.encode() in p.stderr, (p.returncode, p.stderr))
        return p.stderr.decode().strip()
    require(p.returncode == 0, (p.returncode, p.stderr))
    return json.loads(p.stdout)


def emit(event, **data):
    print(json.dumps({"event": event, **data}, ensure_ascii=True, separators=(",", ":")), flush=True)


def compiler_identity(dvd, cfg):
    """Keep local compiler evidence distinct from the original hosted MSVC controls."""
    manifest = dvd / "storage-build.json"
    if "compilerTarget" not in cfg:
        require("actions" in cfg and "run" in cfg and "compilerManifest" not in cfg and not manifest.exists(),
                "Missing or mixed compiler identity")
        return {}
    raw = manifest.read_bytes()
    build = json.loads(raw)
    require("actions" not in cfg and "run" not in cfg
            and cfg["compilerManifest"] == hashlib.sha256(raw).hexdigest()
            and cfg["compilerTarget"] == build["target"] == "x86_64-pc-windows-gnullvm"
            and build["format"] == "ifw-publication-gnullvm-v1" and build["revision"] == cfg["revision"]
            and build["gnullvm"]["host"] == "x86_64-unknown-linux-gnu"
            and all(build["files"][name] == cfg["programs"][name]
                    for name in ("storage_startup.exe", "initialize_profile.exe")), "Wrong LLVM publication pair")
    return {key: cfg[key] for key in ("compilerTarget", "compilerManifest", "buildArchive")}


def main():
    journal, stage = sys.argv[1:]
    require(journal in ("delete", "wal") and stage in ("publish", "recover"), "Unknown guest stage")
    cfg = json.loads((DVD / "contract.json").read_bytes())
    case = cfg["cases"][journal]
    root = Path(cfg["root"])
    require(os.environ["COMPUTERNAME"].lower() == "ifw-qa25" and os.environ["USERNAME"].lower() == "ifw-test"
            and not ctypes.windll.shell32.IsUserAnAdmin(), "Dedicated standard account required")
    require(root.parent.parent == Path(os.environ["USERPROFILE"]) and root.name == "s", "Unexpected synthetic checkout")
    os.chdir(root)
    app, checker = DVD / "storage_startup.exe", DVD / "initialize_profile.exe"
    dll = DVD / "oracle/StorageReadback.dll"
    dotnet = root.parent / "dotnet/dotnet.exe"
    require(all(sha(f) == cfg["programs"][f.name] for f in (app, checker, dll, dotnet)), "Compiler/runtime identity")
    csharp = [dotnet, "exec", "--fx-version", "10.0.12", "--roll-forward", "Disable", dll]
    area = root / "artifacts/rust/workers/product-startup" / journal / "publication"
    p, b = area / "profile", area / "backups"
    active, db = p / "config.yaml", p / "sync-state.db"
    original = (DVD / "original.yaml").read_bytes()
    approved = (DVD / (journal + "-approved.yaml")).read_bytes()
    require(len(original) == cfg["originalBytes"] and hashlib.sha256(original).hexdigest() == cfg["original"]
            and len(approved) == case["approvedBytes"] and hashlib.sha256(approved).hexdigest() == case["approved"],
            "Unexpected independently measured YAML on the DVD")
    emit("boot", trial=cfg["trial"], mode=journal, phase=stage, boot=os.environ["IFW_BOOT"], programs=cfg["programs"],
         **compiler_identity(DVD, cfg))
    if stage == "publish":
        area.mkdir(parents=True, exist_ok=False)
        for path in (p, b, p / "Média", p / "second"):
            path.mkdir()
        for path in (area, p):
            (path / "qa.marker").write_bytes(MARK)
        seed_file(DVD / "original.yaml", active)
        seed_file(DVD / (journal + ".db"), db)
        require(sha(db) == case["donor"] and sha(active) == cfg["original"], "Known SQLite and YAML donors")
        with shared_reader(active) as old, closing(sqlite3.connect(db)) as conn:
            require(conn.execute("pragma journal_mode=" + journal).fetchone() == (journal,), "Journal selection")
            if journal == "wal":
                conn.execute("pragma wal_autocheckpoint=0")
                conn.execute("pragma wal_checkpoint(truncate)")
            baseline = sha(db)
            old_id = handle_id(msvcrt.get_osfhandle(old.fileno()))
            require(conn.execute("update sync_entries set file_size=8742 where relative_path='download.bin'").rowcount == 1, "Expected one edit")
            conn.commit()
            wal = Path(str(db) + "-wal")
            require(logical(conn) == case["logical"], "Original committed rows")
            if journal == "wal":
                require(sha(db) == baseline and wal.stat().st_size > 32, "Edit must be committed to WAL alone")
            emit("baseline", oldId=old_id, logical=logical(conn), mainBefore=baseline, mainAfter=sha(db),
                 walBytes=wal.stat().st_size if journal == "wal" else None)
            result = invoke([app, "--publish-settings", area, journal, 2, case["profileId"], cfg["original"], cfg["account"]])
            ack_ns = time.monotonic_ns()
            copies = {str(seq): generation_bytes(b / f"ifw-backup-{seq:016x}") for seq in (2, 402)}
            require(set(result) == {"sequence", "original", "published", "snapshot"} and result["sequence"] == 402
                    and bytes(result["original"]).hex() == cfg["original"] and bytes(result["published"]).hex() == case["approved"]
                    and bytes(result["snapshot"]).hex() == copies["402"]["snapshot.db"], "Application acknowledgment")
            receipt = (b / ("ifw-apply-" + SEQ + ".manifest")).read_bytes()
            require(len(receipt) == 372 and receipt[-48:-24].hex() == old_id and
                    hashlib.sha256(receipt[8:140]).hexdigest() == copies["402"]["recovery.manifest"], "Acknowledged receipt")
            require(old.read(len(original) + 1) == original, "The original held reader changed")
            yamls = observed_yamls(p, receipt, original, approved)
            emit("ack", trial=cfg["trial"], result=result, oldId=old_id, generations=copies, yamls=yamls,
                 receipt=receipt.hex(), sampleNs=time.monotonic_ns()-ack_ns)
            while True:
                time.sleep(60)
    else:
        survivors = surviving_names(area)
        emit("survivors", trial=cfg["trial"], observations=survivors)
        before = inventory(area, cfg, case)
        yamls = observed_yamls(p, bytes.fromhex(before["receipt"]), original, approved)
        family = live_family(db)
        refused = invoke([app, "--resume-publish", area, 402, case["profileId"], "00"*32], "ConfigApprovalMismatch")
        require(before == inventory(area, cfg, case) and live_family(db) == family, "Stale approval changed saved files")
        result = invoke([app, "--resume-publish", area, 402, case["profileId"], case["approved"]])
        editor = invoke([app, "--reopen-published", area, case["approved"]])
        require(editor == {"sha256": case["approved"], "accountMatched": True}, "Fresh Rust editor")
        for seq in (2, 402):
            observed = invoke([checker, "--verify-set", area, seq, case["profileId"]])
            require(bytes(observed["profileId"]).hex() == case["profileId"] and observed["sequence"] == seq
                    and bytes(observed["configSha256"]).hex() == cfg["original"]
                    and bytes(observed["dbSha256"]).hex() == sha(b / f"ifw-backup-{seq:016x}/snapshot.db")
                    and before["backups"][str(seq)]["logical"] == case["logical"], "Fresh backup verification")
        with closing(sqlite3.connect(db)) as conn:
            require(conn.execute("pragma journal_mode").fetchone() == (journal,) and logical(conn) == case["logical"], "Rows after reboot")
        active_read = invoke([*csharp, "--read-config-paths", p])
        restored = area / "shipping-copy"
        restored.mkdir()
        (restored / "qa.marker").write_bytes(MARK)
        rollback = b / ("ifw-backup-" + SEQ)
        shutil.copyfile(rollback / "snapshot.db", restored / "sync-state.db")
        shutil.copyfile(rollback / "config.yaml", restored / "config.yaml")
        old_read = invoke([*csharp, "--read-recovery-profile", restored, "insensitive"])
        require(active_read == case["shippingActive"] and old_read == {**case["shippingRollback"], "bytes": 8742}
                and disk_state(restored / "sync-state.db") == case["logical"], "Shipping readers disagree")
        require(before == inventory(area, cfg, case), "Confirmation changed the recorded files")
        copies = {str(seq): generation_bytes(b / f"ifw-backup-{seq:016x}") for seq in (2, 402)}
        emit("recovered", trial=cfg["trial"], inventory=before, generations=copies, yamls=yamls, confirmed=result, editor=editor, wrong=refused,
             activeRead=active_read, rollbackRead=old_read, familyOnRefusal=family)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        emit("error", detail=traceback.format_exc())
        raise

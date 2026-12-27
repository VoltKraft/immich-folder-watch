"""Compare the application storage startup with the shipping worker's ordered storage calls."""
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import stat
import subprocess

from evidence import sha256, write_json
from product_initialization import ROOT, RUNTIME_VERSION, comparable, standalone, state
from product_recovery import command, inspect_generation, marked, tree


EXPIRY = "2024-02-29T03:06:05.1234567+00:00"
NEXT = "2024-02-29T03:06:05.1234568+00:00"
COMPLETED = "2029-01-02T03:04:05.9999999+00:00"
COMPLETED_TICKS = 639_976_142_459_999_999


def seed(path, sql, other, sensitive):
    with closing(sqlite3.connect(path)) as db:
        db.executescript(sql)
        columns = [column[1] for column in db.execute("PRAGMA table_info(sync_entries)")]
        donor, = db.execute("SELECT * FROM sync_entries WHERE relative_path='removed.jpg' AND status=1")
        for display, expiry in (("removed-before.jpg", "2024-02-29T03:06:05.1234566+00:00"), ("removed-next.jpg", NEXT)):
            row = dict(zip(columns, donor, strict=True), account_scope=other, relative_path=display,
                       relative_path_key=display if sensitive else display.upper(), tombstone_expires_at_utc=expiry)
            db.execute("INSERT INTO sync_entries VALUES (" + ",".join("?" for _ in columns) + ")", tuple(row.values()))
        db.execute("PRAGMA user_version=0")
        db.commit()


def expected_after(before, account, cutoff, phase, sensitive):
    _, catalog, tables = before
    entries = [r for r in tables["sync_entries"] if r[11] != 1 or r[13] > cutoff]
    albums = [r for r in tables["owned_albums"] if r[1] != account]
    if phase == 1:
        configured_key, = (r[3] for r in entries if r[1] == account and r[4] == "scoped-read.jpg")
        next_id = max(row[0] for row in albums) + 1
        albums.append((next_id, account, configured_key, "ſ:moved" if sensitive else "S:MOVED", "Album-A"))
    history = [(r[0], r[1], COMPLETED) if phase == 1 and r[1] == account else r for r in tables["sync_account_status"]]
    return 1, catalog, {**tables, "sync_entries": entries, "owned_albums": albums, "sync_account_status": history}


def set_size(db, size):
    updated = db.execute("UPDATE sync_entries SET file_size=? WHERE relative_path='download.bin'", (size,))
    if updated.rowcount != 1:
        raise ValueError("Expected the synthetic synchronized row")
    db.commit()


def reserved_inputs(area):
    members = {}
    for root in (area / "profile", area / "backups"):
        for item in (root, *root.rglob("*")):
            metadata = item.lstat()
            row = {"mode": metadata.st_mode, "device": metadata.st_dev, "id": metadata.st_ino,
                   "links": metadata.st_nlink, "mtimeNs": metadata.st_mtime_ns}
            if stat.S_ISREG(metadata.st_mode):
                row.update(bytes=metadata.st_size, sha256=sha256(item))
            elif not stat.S_ISDIR(metadata.st_mode):
                raise ValueError("Unexpected entry in the private startup fixture")
            members[item.relative_to(area).as_posix()] = row
    return members


def check_reserved_start(app, area, journal, phase, external_id, approved, account, env):
    marker = area / "profile/settings-transactions"
    marker.mkdir(mode=0o700)
    (marker / "fixture-data").write_bytes(b"reserved before startup")
    before = reserved_inputs(area)
    if (before["profile/config.yaml"]["links"] != 1 or before["profile/config.yaml"]["sha256"] != approved
            or ("profile/writer.lock" in before) != (phase == 2)):
        raise ValueError("Expected the approved single-link YAML and the original writer-lock state")
    if journal == "wal" and not {"profile/sync-state.db-wal", "profile/sync-state.db-shm"} <= before.keys():
        raise ValueError("Expected a real WAL and shared index during the reserved start")
    result_file = area / f"pending-start-{phase}.json"
    args = [area, journal, str(phase), external_id, approved, account]
    result = command([app, "--reserved-start", *args], env, result_file)
    after = reserved_inputs(area)
    refusal = {"refused": "settings-transaction-reservation-present", "historyCallbacks": 0,
               "clearCallbacks": 0, "clockCallbacks": 0}
    if result != refusal or after != before:
        raise ValueError("The reserved start reached the worker or changed the profile or its backups")
    inventory = area / f"pending-inputs-{phase}.json"
    write_json(inventory, {"before": before, "after": after})
    marker.rename(area / f"reserved-before-start-{phase}")

    before = reserved_inputs(area)
    callback_file = area / f"reserved-clear-{phase}.json"
    result = command([app, "--reserve-at-clear", *args], env, callback_file)
    after = reserved_inputs(area)
    reservation = "profile/settings-transactions"
    lock = "profile/writer.lock"
    if (result != {**refusal, "historyCallbacks": 1, "clearCallbacks": 1}
            or set(after) != set(before) | {reservation, reservation + "/fixture-data", lock}
            or after[lock]["bytes"] != 0 or after[lock]["links"] != 1
            or (marker / "fixture-data").read_bytes() != b"reserved at status clear"
            or any(after[key] != row for key, row in before.items() if key != "profile")):
        raise ValueError("The reservation created by the clear callback did not stop SQLite startup")
    # This directory acquired the callback's child and, on the first start, the writer lock.
    if any(after["profile"][key] != before["profile"][key] for key in ("device", "id", "mode")):
        raise ValueError("The callback's selected profile directory changed identity")
    callback_inventory = area / f"reserved-clear-inputs-{phase}.json"
    write_json(callback_inventory, {"before": before, "after": after})
    marker.rename(area / f"reserved-at-clear-{phase}")
    return {"result": sha256(result_file), "inventory": sha256(inventory),
            "clearResult": sha256(callback_file), "clearInventory": sha256(callback_inventory)}


def stage_file_id(path):
    with path.open("rb") as file:
        return held_file_id(file)


def held_file_id(file):
    if os.name != "nt":
        meta = os.fstat(file.fileno())
        return (os.major(meta.st_dev) << 32) | os.minor(meta.st_dev), meta.st_ino
    # The NTFS fixture's full volume serial and 128-bit file ID are available by handle.
    import ctypes
    from ctypes import wintypes
    import msvcrt
    get_info = ctypes.WinDLL("kernel32", use_last_error=True).GetFileInformationByHandleEx
    get_info.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    get_info.restype = wintypes.BOOL
    data = ctypes.create_string_buffer(24)
    if not get_info(msvcrt.get_osfhandle(file.fileno()), 18, data, len(data)):
        raise ctypes.WinError(ctypes.get_last_error())
    return int.from_bytes(data.raw[:8], "little"), int.from_bytes(data.raw[8:], "little")


def check_stage_live_files(area, phase):
    before = (area / f"stage-live-before-{phase}.bin").read_bytes()
    if before != (area / f"stage-live-after-{phase}.bin").read_bytes():
        raise ValueError("The live YAML, SQLite database, or sidecars changed during staging")
    members = {}
    offset = 0
    for name in ("config.yaml", "sync-state.db", "sync-state.db-wal", "sync-state.db-shm", "sync-state.db-journal"):
        if offset + 8 > len(before):
            raise ValueError("Missing live-file length")
        size = int.from_bytes(before[offset:offset + 8], "big")
        offset += 8
        members[name] = None
        if size != 2**64 - 1:
            data = before[offset:offset + size]
            if len(data) != size:
                raise ValueError("Truncated live-file observation")
            members[name] = {"bytes": size, "sha256": hashlib.sha256(data).hexdigest()}
            offset += size
    if (offset != len(before) or members["config.yaml"]["sha256"] != sha256(area / "profile/config.yaml")
            or not members["sync-state.db"] or members["sync-state.db-journal"] is not None):
        raise ValueError("Unexpected live-file inventory at the private stage")
    for name in ("sync-state.db-wal", "sync-state.db-shm"):
        if (members[name] is not None) != (area.name == "wal"):
            raise ValueError("The original live SQLite journal family is missing")
    return {"sha256": hashlib.sha256(before).hexdigest(), "files": members}


def check_settings_stage(app, area, phase, external_id, post, env, csharp, identity):
    sequence = phase + 100
    stage = area / "backups" / f"ifw-settings-{sequence:016x}"
    candidate, witness, manifest = (stage / name for name in ("proposed.yaml", "proposed.witness", "settings.manifest"))
    if set(stage.iterdir()) != {candidate, witness, manifest}:
        raise ValueError("The private settings stage has an unexpected inventory")
    owner = area / f"stage-check-{phase}"
    owner.mkdir(mode=0o700)
    result = {}

    def verify(label, approval, expected):
        observed_file = owner / (label + ".json")
        before = reserved_inputs(area)
        observed = command([app, "--verify-stage", area, str(sequence), approval], env, observed_file)
        if (observed != expected or before != reserved_inputs(area)
                or (area / "profile/settings-transactions").exists()):
            raise ValueError(f"Unexpected settings stage readback or profile mutation during {label}")
        result[label] = {"receipt": sha256(observed_file),
                         "members": {p.name: before[p.relative_to(area).as_posix()] for p in (candidate, witness, manifest)}}

    checked = (area / f"checked-{phase}.yaml").read_bytes()
    digest = hashlib.sha256(checked).digest()
    meta = candidate.stat()
    if (not candidate.samefile(witness) or meta.st_nlink != 2 or manifest.stat().st_nlink != 1
            or candidate.read_bytes() != checked or witness.read_bytes() != checked
            or checked == (area / "profile/config.yaml").read_bytes()
            or b"https://edited.example.invalid/api" not in checked or b"synthetic-edited-key" not in checked):
        raise ValueError("The candidate and its two private names differ from the checked editor draft")
    volume, file_id = stage_file_id(candidate)
    original_manifest = (post / "recovery.manifest").read_bytes()
    expected_manifest = (b"IFWSTG01" + original_manifest + len(checked).to_bytes(8, "big")
                         + digest + volume.to_bytes(8, "big") + file_id.to_bytes(16, "big"))
    if len(expected_manifest) != 204 or manifest.read_bytes() != expected_manifest:
        raise ValueError("The settings manifest differs from the sealed generation, draft or filesystem identity")
    positive = {"sequence": sequence, "profileId": list(bytes.fromhex(external_id)),
                "original": list(bytes.fromhex(sha256(post / "config.yaml"))),
                "snapshot": list(bytes.fromhex(sha256(post / "snapshot.db"))),
                "bytes": len(checked), "sha256": list(digest)}
    verify("restart", external_id, positive)
    shipping = marked(owner / "shipping")
    shutil.copyfile(candidate, shipping / "config.yaml")
    report = command([*csharp, "--read-prepared-config", shipping], env, shipping / "read.json")
    if report != {**identity, "sha256": digest.hex(), "editingAttempts": 5, "runtimeAttempts": 5}:
        raise ValueError("The shipping reader could not reopen the checked stage bytes")
    wrong_id = bytes([bytes.fromhex(external_id)[0] ^ 1]) + bytes.fromhex(external_id)[1:]
    verify("other-profile", wrong_id.hex(), {"refused": "wrong-generation"})

    extra = owner / "extra-link"
    os.link(witness, extra)
    if candidate.stat().st_nlink != 3:
        raise ValueError("Expected one additional link to the original settings candidate")
    verify("third-link", external_id, {"refused": "invalid-file"})
    extra.unlink()

    # Keep the owner-created replacements after the read-only calls. Reinstall the original two
    # names before restarting normal storage so it sees the very first durable generation.
    for member in (candidate, witness):
        old = owner / ("original-" + member.name)
        member.rename(old)
        member.write_bytes(checked)
        if member.samefile(old) or member.stat().st_nlink != 1:
            raise ValueError("The single-name substitution did not create a foreign object")
        verify("foreign-" + member.name, external_id, {"refused": "invalid-file"})
        member.rename(owner / ("foreign-" + member.name))
        old.rename(member)

    old_candidate, old_witness = owner / "original-candidate", owner / "original-witness"
    candidate.rename(old_candidate)
    witness.rename(old_witness)
    candidate.write_bytes(checked)
    os.link(candidate, witness)
    if not candidate.samefile(witness) or candidate.samefile(old_candidate) or candidate.stat().st_nlink != 2:
        raise ValueError("The foreign pair did not reproduce the two original names with a different file")
    verify("foreign-pair", external_id, {"refused": "invalid-file"})
    candidate.rename(owner / "foreign-pair.yaml")
    witness.rename(owner / "foreign-pair.witness")
    old_candidate.rename(candidate)
    old_witness.rename(witness)
    verify("restored", external_id, positive)
    return {"manifest": sha256(manifest), "proposed": digest.hex(), "bytes": len(checked),
            "live": check_stage_live_files(area, phase), "volume": volume, "fileId": file_id,
            "observations": result, "shipping": sha256(shipping / "read.json")}


def check_settings_discard(app, area, phase, external_id, env, *, continued=False):
    sequence = phase + (300 if continued else 200)
    label = "continued-discard" if continued else "discard"
    backups = area / "backups"
    stage = backups / f"ifw-settings-{sequence:016x}"
    recovered = backups / f"ifw-backup-{sequence:016x}"
    checked = (area / f"checked-{phase}.yaml").read_bytes()
    manifest = stage / "settings.manifest"
    witness = stage / "proposed.witness"
    volume, file_id = stage_file_id(witness)
    original = (b"IFWSTG01" + (recovered / "recovery.manifest").read_bytes()
                + len(checked).to_bytes(8, "big") + hashlib.sha256(checked).digest()
                + volume.to_bytes(8, "big") + file_id.to_bytes(16, "big"))
    if len(original) != 204 or manifest.read_bytes() != original:
        raise ValueError("Discard trial has an unexpected original receipt")
    before = reserved_inputs(area)
    observations = []
    def observe(operation, expected):
        index = len(observations) + 1
        receipt = area / f"{label}-{phase}-{index}.json"
        if command([app, operation, area, str(sequence), external_id], env, receipt) != {
                "state": expected, "sequence": sequence, "bytes": len(checked)}:
            raise ValueError("The restarted editor observed an unexpected discard state")
        observations.append(sha256(receipt))
    if phase == 2 and not continued:
        observe("--resume-discard", "prepared")
        if witness.read_bytes() != checked or not witness.samefile(stage / "proposed.yaml"):
            raise ValueError("A restart consumed an unconfirmed settings discard")
        observe("--begin-discard", "discarded")
    observe("--resume-discard", "discarded")
    erased = stage / "discarding.yaml"
    if (set(stage.iterdir()) != {manifest, erased, witness} or manifest.read_bytes() != original
            or not witness.samefile(erased) or stage_file_id(erased) != (volume, file_id)
            or witness.stat().st_nlink != 2 or witness.read_bytes() or erased.read_bytes()):
        raise ValueError("The discarded settings data or its original identity changed unexpectedly")
    after = reserved_inputs(area)
    stage_name = stage.relative_to(area).as_posix()
    prefix = stage_name + "/"
    if ({k: v for k, v in before.items() if k != stage_name and not k.startswith(prefix)}
            != {k: v for k, v in after.items() if k != stage_name and not k.startswith(prefix)}):
        raise ValueError("Discard affected the live profile or a separate recovery generation")
    inventory = area / f"{label}-inputs-{phase}.json"
    write_json(inventory, {"beforeRestart": before, "afterRestart": after,
                           "terminal": {p.name: {"id": list(stage_file_id(p)), "links": p.stat().st_nlink,
                                                  "bytes": p.stat().st_size} for p in (erased, witness)}})
    return {"manifest": sha256(manifest), "originalSha256": hashlib.sha256(checked).hexdigest(),
            "volume": volume, "fileId": file_id, "restarts": observations, "recovery": tree(recovered),
            "inventories": sha256(inventory)}


def check_windows_original(parent, journal, source_snapshot, raw, account, app, verifier, csharp, identity, env):
    area = marked(parent / "original-reservation")
    profile = marked(area / "profile")
    backups = area / "backups"
    backups.mkdir(mode=0o700)
    for name in ("Média", "second"):
        (profile / name).mkdir(mode=0o700)
    config = profile / "config.yaml"
    config.write_bytes(raw)
    source = profile / "sync-state.db"
    shutil.copyfile(standalone(source_snapshot), source)
    original_id = stage_file_id(config)
    if config.stat().st_nlink != 1:
        raise ValueError("The copied NTFS configuration must start with one name")
    external_id = hashlib.sha256(f"synthetic-original-reservation/{journal}".encode()).hexdigest()
    approved = hashlib.sha256(raw).hexdigest()
    seq = 402
    guard = profile / "settings-transactions"
    live_receipt = profile / f"ifw-original-{seq:016x}.receipt"
    rollback = profile / "ifw-rollback.yaml"
    manifest = backups / f"ifw-original-{seq:016x}.manifest"
    stage = backups / f"ifw-settings-{seq:016x}"
    generation = backups / f"ifw-backup-{seq:016x}"
    snapshot = generation / "snapshot.db"
    checkpoint = area / "control.db"
    startup = [area, journal, "2", external_id, approved, account]
    with closing(sqlite3.connect(source)) as keeper:
        if keeper.execute(f"PRAGMA journal_mode={journal}").fetchone() != (journal,):
            raise ValueError("Unexpected journal for the NTFS reservation")
        if journal == "wal":
            keeper.execute("PRAGMA wal_autocheckpoint=0")
            keeper.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        main_digest = sha256(source)
        set_size(keeper, 742)
        if journal == "wal" and (sha256(source) != main_digest or Path(str(source) + "-wal").stat().st_size <= 32):
            raise ValueError("The NTFS reservation control did not commit its marker in the WAL")
        with closing(sqlite3.connect(checkpoint)) as target:
            keeper.backup(target)
        baseline = state(checkpoint)
        reserved = command([app, "--reserve-original", *startup], env, area / "reserve.json")
        checked = (area / "checked.yaml").read_bytes()
        proposed = hashlib.sha256(checked).hexdigest()
        rollback_id = stage_file_id(rollback)
        guard_id = stage_file_id(guard)
        receipt_id = stage_file_id(live_receipt)
        backup_receipt_id = stage_file_id(manifest)
        candidate = stage / "proposed.yaml"
        candidate_id = stage_file_id(candidate)
        if (reserved["sequence"] != seq or bytes(reserved["proposed"]).hex() != proposed or not reserved["pid"]
                or proposed == approved or candidate.read_bytes() != checked
                or b"https://edited.example.invalid/api" not in checked or b"synthetic-edited-key" not in checked
                or not candidate.samefile(stage / "proposed.witness") or candidate.stat().st_nlink != 2
                or rollback_id != original_id or stage_file_id(config) != original_id or rollback.read_bytes() != raw
                or config.stat().st_nlink != 2 or rollback.stat().st_nlink != 2
                or guard_id != receipt_id or guard.stat().st_nlink != 2 or live_receipt.stat().st_nlink != 2
                or len({original_id, candidate_id, guard_id, backup_receipt_id}) != 4
                or manifest.stat().st_nlink != 1 or not manifest.stat().st_size or guard.read_bytes() != manifest.read_bytes()):
            raise ValueError("The NTFS configuration, rollback name, or transaction guard has a different identity")
        receipt = {"backup": snapshot.relative_to(area), "version": 1, "accounts": True, "albums": True, "repairs": True}
        inspect_generation(area, seq, external_id, verifier, env, receipt, baseline, raw)
        before = reserved_inputs(area)
        operations = [area, str(seq), external_id]
        wrong = command([app, "--withdraw-original", *operations, approved], env, area / "wrong-approval.json")
        blocked = command([app, "--reserved-start", *startup], env, area / "reserved-start.json")
        inspected = command([app, "--inspect-original", *operations, proposed], env, area / "inspect.json")
        if (wrong != {"refused": "config-approval-mismatch"}
                or blocked != {"refused": "settings-transaction-reservation-present", "historyCallbacks": 0,
                               "clearCallbacks": 0, "clockCallbacks": 0} or before != reserved_inputs(area)):
            raise ValueError("A fresh process changed the reserved profile or accepted an unapproved operation")
        withdrawn = command([app, "--withdraw-original", *operations, proposed], env, area / "withdraw.json")
        final_id = stage_file_id(config)
        after = reserved_inputs(area)
        removed = {"profile/settings-transactions", "profile/ifw-rollback.yaml"}
        if (final_id != original_id or config.stat().st_nlink != 1 or config.read_bytes() != raw
                or stage_file_id(live_receipt) != receipt_id or live_receipt.stat().st_nlink != 1
                or live_receipt.read_bytes() != manifest.read_bytes() or set(after) != set(before) - removed
                or any(after[key] != row for key, row in before.items()
                       if key not in removed | {"profile", "profile/config.yaml", "profile/" + live_receipt.name})):
            raise ValueError("Withdrawal changed an unrelated member or left a transaction name in the profile")
        confirmed = command([app, "--withdraw-original", *operations, proposed], env, area / "confirm.json")
        expected = {"sequence": seq, "profileId": list(bytes.fromhex(external_id)),
                    "original": list(bytes.fromhex(approved)), "snapshot": list(bytes.fromhex(sha256(snapshot)))}
        if (any(result["pid"] <= 0 or any(result[k] != v for k, v in expected.items())
                for result in (inspected, withdrawn, confirmed)) or after != reserved_inputs(area)):
            raise ValueError("The fresh NTFS recovery process reported a different generation or changed the profile")
        write_json(area / "file-inventories.json", {"reserved": before, "withdrawn": after})
    if state(source) != baseline:
        raise ValueError("The live NTFS SQLite rows or schema changed during reservation and withdrawal")
    for name, db, yaml in (("active", source, config), ("sealed", snapshot, generation / "config.yaml")):
        copy = marked(area / f"shipping-{name}")
        shutil.copyfile(standalone(db), copy / "sync-state.db")
        shutil.copyfile(yaml, copy / "config.yaml")
        shipping = command([*csharp, "--read-recovery-profile", copy, "insensitive"], env, area / f"{name}.json")
        if (shipping != {**identity, "bytes": 742, "history": COMPLETED, "language": "DE", "sources": 2, "entries": 2}
                or state(copy / "sync-state.db") != baseline):
            raise ValueError(f"The shipping store read different {name} configuration or rows after withdrawal")
    return {"sequence": seq, "profileId": external_id, "oldSha256": approved, "proposedSha256": proposed,
            "originalFileId": original_id, "rollbackFileId": rollback_id, "withdrawnFileId": final_id,
            "guardFileId": guard_id, "profileReceiptFileId": receipt_id, "backupReceiptFileId": backup_receipt_id,
            "proposedFileId": candidate_id, "manifest": sha256(manifest), "generation": tree(generation),
            "rows": {name: len(rows) for name, rows in baseline[2].items()},
            "receipts": {name: sha256(area / f"{name}.json") for name in
                         ("reserve", "inspect", "wrong-approval", "reserved-start", "withdraw", "confirm",
                          "file-inventories", "active", "sealed")}}


def open_publication_control(path):
    if os.name != "nt":
        return path.open("rb")
    import _winapi
    import msvcrt
    # The observer follows the original object through replacement. Python's
    # ordinary CRT reader on Windows would deny delete sharing on config.yaml.
    handle = _winapi.CreateFile(str(path), 0x80000000, 7, 0, 3, 0, 0)
    try:
        fd = msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
    except OSError:
        _winapi.CloseHandle(handle)
        raise
    return os.fdopen(fd, "rb")


def check_interrupted_windows_publication(parent, journal, source_snapshot, raw, account, app, env):
    area = marked(parent / "interrupted-publication")
    profile = marked(area / "profile")
    (area / "backups").mkdir()
    for name in ("Média", "second"):
        (profile / name).mkdir()
    active = profile / "config.yaml"
    active.write_bytes(raw)
    database = profile / "sync-state.db"
    shutil.copyfile(standalone(source_snapshot), database)
    seq = 402
    prefix = f"ifw-apply-{seq:016x}"
    rollback, candidate = (profile / (prefix + tail) for tail in (".rollback.yaml", ".candidate.yaml"))
    guard = profile / "settings-transactions"
    archive = profile / (prefix + ".applied")
    receipt = profile / (prefix + ".receipt")
    external_id = hashlib.sha256(f"synthetic-interrupted-publish/{journal}".encode()).hexdigest()
    startup = [area, journal, "2", external_id, sha256(active), account]
    resume = [app, "--resume-publish", area, str(seq), external_id]
    old_id = stage_file_id(active)

    def refused(args, name, reason):
        result = subprocess.run(args, cwd=ROOT, env=env, capture_output=True, timeout=120)
        (area / (name + ".log")).write_bytes(result.stderr)
        if result.returncode != 1 or result.stdout or reason not in result.stderr:
            raise ValueError(f"Unexpected outcome of {name}: exit {result.returncode}")

    with closing(sqlite3.connect(database)) as keeper:
        if keeper.execute(f"PRAGMA journal_mode={journal}").fetchone() != (journal,):
            raise ValueError("Unexpected journal for the interrupted NTFS save")
        if journal == "wal":
            keeper.execute("PRAGMA wal_autocheckpoint=0")
            keeper.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        main_digest = sha256(database)
        set_size(keeper, 747)
        if journal == "wal" and (sha256(database) != main_digest or Path(str(database) + "-wal").stat().st_size <= 32):
            raise ValueError("Expected the interrupted-save marker in the committed WAL")
        # The CRT reader denies delete sharing on this specific name. The product
        # must leave its complete intent for a fresh process after the rename fails.
        with active.open("rb") as reader:
            refused([app, "--publish-settings", *startup], "active-held", b"PublicationUncertain")
            checked = (area / "checked.yaml").read_bytes()
            approved = hashlib.sha256(checked).hexdigest()
            new_id = stage_file_id(candidate)
            if (checked == raw or stage_file_id(active) != old_id or stage_file_id(rollback) != old_id
                    or reader.read() != raw or candidate.read_bytes() != checked or new_id == old_id
                    or active.stat().st_nlink != 2 or not receipt.samefile(guard) or archive.exists()):
                raise ValueError("Refused native replacement changed the original or lost its recovery intent")
        if stage_file_id(active) != old_id:
            raise ValueError("Closing the denying reader changed the live file")
        with guard.open("rb") as owner:
            record = owner.read()
            # Permit real replacement but deny retirement of its guard. The next
            # process must see the new active file and leave it in place.
            refused([*resume, approved], "guard-held", b"PublicationUncertain")
            if (stage_file_id(active) != new_id or active.read_bytes() != checked or candidate.exists()
                    or stage_file_id(rollback) != old_id or rollback.read_bytes() != raw
                    or rollback.stat().st_nlink != 1 or active.stat().st_nlink != 1
                    or not receipt.samefile(guard) or sha256(receipt) != hashlib.sha256(record).hexdigest()):
                raise ValueError("The lost guard acknowledgement did not preserve the replaced configuration")
            blocked = command([app, "--reserved-start", *startup], env, area / "reserved-start.json")
            if (blocked["refused"] != "settings-transaction-reservation-present"
                    or any(blocked[key] for key in ("historyCallbacks", "clearCallbacks", "clockCallbacks"))):
                raise ValueError("Ordinary startup admitted the pending replacement")
        before = reserved_inputs(area)
        refused([*resume, hashlib.sha256(raw).hexdigest()], "wrong-approval", b"ConfigApprovalMismatch")
        if before != reserved_inputs(area):
            raise ValueError("A stale approval changed a pending replacement")
        confirmed = command([*resume, approved], env, area / "resumed.json")
        repeated = command([*resume, approved], env, area / "repeated.json")
        snapshot = area / f"backups/ifw-backup-{seq:016x}/snapshot.db"
        control = area / "live-control.db"
        with closing(sqlite3.connect(control)) as target:
            keeper.backup(target)
        if (confirmed != repeated or confirmed["sequence"] != seq
                or bytes(confirmed["published"]).hex() != approved or bytes(confirmed["original"]).hex() != sha256(rollback)
                or bytes(confirmed["snapshot"]).hex() != sha256(snapshot) or state(snapshot) != state(control)
                or guard.exists() or not receipt.samefile(archive) or receipt.read_bytes() != record
                or stage_file_id(active) != new_id or stage_file_id(rollback) != old_id):
            raise ValueError("Fresh recovery did not confirm both identities, the sealed database and the active YAML")
    return {"sequence": seq, "originalId": old_id, "candidateId": new_id, "approved": approved,
            "receipt": sha256(receipt), "rollback": sha256(rollback), "snapshot": sha256(snapshot),
            "errors": {name: sha256(area / (name + ".log")) for name in ("active-held", "guard-held", "wrong-approval")}}


def check_publication(parent, journal, source_snapshot, raw, account, app, verifier, csharp, identity, env):
    # Give this exchange its own mutable profile. The preceding stages, discards
    # and continued sessions retain their original config and sealed generations.
    area = marked(parent / "publication")
    profile = marked(area / "profile")
    backups = area / "backups"
    backups.mkdir(mode=0o700)
    for name in ("Média", "second"):
        (profile / name).mkdir(mode=0o700)
    config = profile / "config.yaml"
    config.write_bytes(raw)
    source = profile / "sync-state.db"
    shutil.copyfile(standalone(source_snapshot), source)
    profile_id = hashlib.sha256(f"synthetic-publication/{journal}".encode()).hexdigest()
    seq = 402
    size = 742
    edited_account = hashlib.sha256(b"https://edited.example.invalid/api\nsynthetic-edited-key").hexdigest()
    baseline = area / "checkpoint-control.db"
    with open_publication_control(config) as original, closing(sqlite3.connect(source)) as keeper:
        original_id = held_file_id(original)
        if original_id != stage_file_id(config):
            raise ValueError("The control did not open the active configuration")
        if keeper.execute(f"PRAGMA journal_mode={journal}").fetchone() != (journal,):
            raise ValueError("Unexpected journal for the publication trial")
        if journal == "wal":
            keeper.execute("PRAGMA wal_autocheckpoint=0")
            keeper.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        main_digest = sha256(source)
        keeper.execute("INSERT INTO sync_account_status(account_scope,last_successful_sync_utc) VALUES (?,?)",
                       (edited_account, "2029-01-02T03:04:06.0000000+00:00"))
        set_size(keeper, size)
        if journal == "wal" and (sha256(source) != main_digest or Path(str(source) + "-wal").stat().st_size <= 32):
            raise ValueError("The publication control did not place its committed row in the WAL")
        with closing(sqlite3.connect(baseline)) as target:
            keeper.backup(target)
        approved = hashlib.sha256(raw).hexdigest()
        applied = command([app, "--publish-and-restart", area, journal, "2", profile_id, approved, account],
                          env, area / "applied.json")
        retained = (profile / f"ifw-apply-{seq:016x}.rollback.yaml" if os.name == "nt"
                    else profile / f"ifw-applied-{seq:016x}" / "exchange.yaml")
        if (held_file_id(original) != stage_file_id(retained) or original.read() != raw
                or retained.read_bytes() != raw or original_id == stage_file_id(config)
                or config.stat().st_nlink != 1 or retained.stat().st_nlink != 1):
            raise ValueError("Publication lost the original held file or did not exchange the active entry")
    checked = (area / "checked.yaml").read_bytes()
    published = sha256(config)
    before = area / "before-publication"
    snapshot = backups / f"ifw-backup-{seq:016x}" / "snapshot.db"
    if (config.read_bytes() != checked or checked == raw or applied["sequence"] != seq
            or bytes(applied["original"]).hex() != approved or bytes(applied["published"]).hex() != published
            or bytes(applied["snapshot"]).hex() != sha256(snapshot)
            or (profile / "settings-transactions").exists() or (profile / f"ifw-preparing-{seq:016x}").exists()):
        raise ValueError("Published YAML, approved bytes and completed receipt do not agree")
    state_before = state(baseline)
    version, _, tables = state_before
    receipt = {"backup": snapshot.relative_to(area), "version": version, "accounts": True, "albums": True, "repairs": True}
    generation = inspect_generation(area, seq, profile_id, verifier, env, receipt, state_before, raw)
    if tree(before) != tree(generation) or state(source) != state_before:
        raise ValueError("Publication changed the sealed rollback files or the live SQL state")
    restart = json.loads((area / "restart.json").read_bytes())
    restarted_seq = seq + 100
    restart_snapshot = f"backups/ifw-backup-{restarted_seq:016x}/snapshot.db"
    if restart != {"sequence": restarted_seq, "history": [None, COMPLETED_TICKS + 1], "clockCalls": 1,
                   "competingWriterBusy": True, "oldQueueClosed": True, "oldAlbumRefused": True}:
        raise ValueError("The new worker did not restore the new account under the original writer lease")
    restarted = inspect_generation(area, restarted_seq, profile_id, verifier, env,
                                   {**receipt, "backup": restart_snapshot}, state_before, checked)

    contenders = {}
    for phase in ("acquired", "drained", "published", "restarting"):
        observation = json.loads((area / f"contender-{phase}.json").read_bytes())
        if (set(observation) != {"pid", "outcome"} or type(observation["pid"]) is not int
                or observation["pid"] <= 0 or observation["outcome"] != "writer-busy"):
            raise ValueError(f"Missing competing process at {phase} of the writer handover")
        contenders[phase] = observation["pid"]
    confirmed = command([app, "--resume-publish", area, str(seq), profile_id, published], env, area / "confirmed.json")
    if (confirmed != applied or not retained.is_file() or stage_file_id(retained) != original_id
            or retained.read_bytes() != raw or retained.stat().st_nlink != 1):
        raise ValueError("Fresh recovery did not confirm the same save and surviving rollback file")
    reopened = command([app, "--reopen-published", area, published], env, area / "rust-editor.json")
    if reopened != {"sha256": published, "accountMatched": True}:
        raise ValueError("The fresh Rust editor did not load the published account")
    control = marked(area / "expected-editor")
    (control / "config.yaml").write_bytes(checked)
    expected = command([*csharp, "--read-config-paths", control], env, area / "shipping-expected.json")
    observed = command([*csharp, "--read-config-paths", profile], env, area / "shipping-active.json")
    if (observed != expected or any(observed[k] != v for k, v in identity.items())
            or observed["sha256"] != published or observed["editingModel"] != observed["normalizedModel"]):
        raise ValueError("The shipping editor or runtime loader read a different published configuration")
    rollback = marked(area / "shipping-rollback")
    shutil.copyfile(snapshot, rollback / "sync-state.db")
    shutil.copyfile(generation / "config.yaml", rollback / "config.yaml")
    case_mode = "insensitive" if os.name == "nt" else "sensitive"
    shipping = command([*csharp, "--read-recovery-profile", rollback, case_mode], env, area / "shipping-rollback.json")
    if (any(shipping[k] != v for k, v in identity.items()) or shipping["bytes"] != size or shipping["history"] != COMPLETED
            or shipping["language"] != "DE" or shipping["sources"] != 2 or shipping["entries"] != 2
            or state(rollback / "sync-state.db") != state_before
            or tree(before) != tree(generation) or sha256(config) != published or sha256(retained) != approved):
        raise ValueError("The shipping readers or rollback records differ from the pre-publication state")
    return {"sequence": seq, "profileId": profile_id, "oldFileId": original_id, "activeFileId": stage_file_id(config),
            "oldSha256": approved, "publishedSha256": published, "generation": tree(generation),
            "rows": {name: len(rows) for name, rows in tables.items()},
            "restart": restart, "competingProcesses": contenders, "startupGeneration": tree(restarted),
            "rustEditor": sha256(area / "rust-editor.json"), "shippingActive": sha256(area / "shipping-active.json"),
            "shippingRollback": sha256(area / "shipping-rollback.json")}


def run(output, app, verifier, assembly, dotnet, env, os_name, arch):
    output = output.resolve()
    if not output.is_relative_to((ROOT / "artifacts/rust").resolve()):
        raise ValueError("Expected a new private startup fixture below artifacts/rust")
    output.mkdir(mode=0o700)
    retained = output / "programs"
    retained.mkdir(mode=0o700)
    core = assembly.with_name("ImmichFolderWatch.Core.dll")
    programs = {}
    for file in (app, verifier, assembly, core):
        shutil.copyfile(file, retained / file.name)
        programs[file.name] = sha256(file)
        if sha256(retained / file.name) != programs[file.name]:
            raise ValueError("Retained startup program differs from the compiler output")
    identity = dict(os=os_name, arch=arch, runtime=RUNTIME_VERSION, assembly=sha256(assembly), core=sha256(core))
    csharp = [dotnet, "exec", "--fx-version", RUNTIME_VERSION, "--roll-forward", "Disable", assembly]
    mode = "insensitive" if os_name == "windows" else "sensitive"
    fixtures = ROOT / "rust/tests/fixtures/legacy" / os_name
    fixture = json.loads((fixtures / f"sqlite/{mode}.expected.json").read_bytes())
    sql = (fixtures / f"sqlite/{mode}.sql").read_text(encoding="utf-8")
    raw = (fixtures / "config/legacy.input.yaml").read_bytes()
    account, other = fixture["Account"], fixture["OtherAccount"]
    cases = {}
    for journal in ("delete", "wal"):
        area = marked(output / journal)
        profile = area / "profile"
        profile.mkdir(mode=0o700)
        (area / "backups").mkdir(mode=0o700)
        for name in ("Média", "second"):
            (profile / name).mkdir(mode=0o700)
        config = profile / "config.yaml"
        config.write_bytes(raw)
        source = profile / "sync-state.db"
        reference = area / "reference.db"
        seed(source, sql, other, mode == "sensitive")
        if command([*csharp, "--product-startup", area, "1", "seed-source"], env, area / "seed-source.json") != {"inserted": 2}:
            raise ValueError("Expected two scoped mappings for the configuration's first source")
        shutil.copyfile(standalone(source), reference)
        external_id = hashlib.sha256(f"synthetic-startup/{os_name}/{journal}".encode()).hexdigest()
        approved = command([*csharp, "--check-migration-config", area, "profile/config.yaml"], env, area / "approval.json")
        if approved != {**identity, "sha256": sha256(config), "valid": True, "category": "valid"}:
            raise ValueError("The shipping validator did not approve the exact source YAML")
        generations, reservation_checks, stages, discards, continuations = {}, {}, {}, {}, {}
        for phase, cutoff in ((1, EXPIRY), (2, NEXT)):
            before = area / f"before-{phase}.db"
            size = 500 + phase
            with closing(sqlite3.connect(reference)) as control:
                set_size(control, size)
            with closing(sqlite3.connect(source)) as keeper:
                if keeper.execute(f"PRAGMA journal_mode={journal}").fetchone() != (journal,):
                    raise ValueError("Unexpected source journal")
                if journal == "wal":
                    keeper.execute("PRAGMA wal_autocheckpoint=0")
                    keeper.execute("PRAGMA wal_checkpoint(TRUNCATE)")
                main_digest = sha256(source)
                set_size(keeper, size)
                with closing(sqlite3.connect(before)) as dest:
                    keeper.backup(dest)
                baseline = state(before)
                if comparable(baseline) != comparable(state(reference)):
                    raise ValueError("Shipping and Rust inputs differ before startup")
                if journal == "wal":
                    wal = Path(str(source) + "-wal")
                    if sha256(source) != main_digest or wal.stat().st_size <= 32:
                        raise ValueError("The startup marker was not committed exclusively in the original WAL")
                    for suffix in ("", "-wal"):
                        shutil.copyfile(str(source) + suffix, area / f"before-{phase}.raw{suffix}")
                reservation_checks[str(phase)] = check_reserved_start(
                    app, area, journal, phase, external_id, approved["sha256"], account, env)
                started = command([app, area, journal, str(phase), external_id, approved["sha256"], account],
                                  env, area / f"start-{phase}.json")
            generation = inspect_generation(area, phase, external_id, verifier, env, started, baseline, raw)
            expected = expected_after(baseline, account, cutoff, phase, mode == "sensitive")
            after_seq = phase + 100
            post = inspect_generation(area, after_seq, external_id, verifier, env,
                                      {**started, "backup": started["postBackup"], "version": 1}, expected, raw)
            continued_seq = phase + 300
            if started["continuedAfterDiscard"] != continued_seq:
                raise ValueError("The storage session did not continue after its own discard")
            continued_snapshot = f"backups/ifw-backup-{continued_seq:016x}/snapshot.db"
            inspect_generation(area, continued_seq, external_id, verifier, env,
                               {**started, "backup": continued_snapshot, "version": 1}, expected, raw)
            continuations[str(phase)] = check_settings_discard(app, area, phase, external_id, env, continued=True)
            stages[str(phase)] = check_settings_stage(app, area, phase, external_id, post, env, csharp, identity)
            discards[str(phase)] = check_settings_discard(app, area, phase, external_id, env)
            copy = area / f"readback-{phase}.db"
            shutil.copyfile(standalone(post / "snapshot.db"), copy)
            if state(copy) != expected:
                raise ValueError("Unexpected shipping layout, ROWID or table contents after application startup")
            observations = {}
            for operation in ("reference", "read"):
                observations[operation] = command([*csharp, "--product-startup", area, str(phase), operation],
                                                  env, area / f"{operation}-{phase}.json")
            ref, observed = observations["reference"], observations["read"]
            restored = 638_447_834_451_234_567 if phase == 1 else COMPLETED_TICKS
            expired = 2 if phase == 1 else 1
            shipping_fields = {**identity, "account": account, "restored": restored, "expired": expired,
                               "activeClock": COMPLETED_TICKS, "otherClock": 638_447_798_451_234_567,
                               "activeAlbum": None, "otherAlbum": "album-other",
                               "configuredAlbum": "Album-A" if phase == 1 else None, "configuredSourceRead": True}
            if any(ref[k] != v for k, v in shipping_fields.items()) or observed != {**ref, "restored": None, "expired": None}:
                raise ValueError("The shipping store reopened different clocks, ownership or mappings")
            remaining = {"other-account.jpg", "removed-next.jpg"} if phase == 1 else {"other-account.jpg"}
            if {entry["RelativePath"] for entry in observed["otherEntries"]} != remaining:
                raise ValueError("The future tombstone was not retained through its own expiry")
            startup_fields = {"history": [None, ref["restored"]], "expired": ref["expired"], "revoked": 1,
                              "configuredAlbumPresent": ref["configuredAlbum"] is not None,
                              "failedWrites": int(phase == 2), "stopped": True, "clockAfterRestore": True,
                              "contendedAtClock": True, "competingProcess": True, "drainedWriterBusy": True,
                              "pendingBackupRefused": True, "foreignEditorRefused": True, "configuredSourceRead": ref["configuredSourceRead"]}
            if any(started[k] != v for k, v in startup_fields.items()):
                raise ValueError("The application startup and shipping worker sequence disagree")
            reserved = area / f"reserved-after-drain-{phase}"
            if set(p.name for p in reserved.iterdir()) != {"fixture-data"} or (reserved / "fixture-data").read_bytes() != b"reserved after drain":
                raise ValueError("The refused backup changed the fixture owner's reservation")
            if any(comparable(state(file)) != comparable(expected) for file in (source, copy, reference)):
                raise ValueError("A reopened mapping, journal, account history or album differs from shipping")
            names = {p.name for p in (area / "backups").iterdir()}
            expected_names = {f"ifw-backup-{s:016x}" for p in range(1, phase + 1) for s in (p, p + 100, p + 200, p + 300)}
            expected_names.update(f"ifw-settings-{p + offset:016x}" for p in range(1, phase + 1)
                                  for offset in (100, 200, 300))
            if names != expected_names:
                raise ValueError("Unexpected backup generation after a competing application start")
            if (profile / "writer.lock").read_bytes() != b"" or config.read_bytes() != raw:
                raise ValueError("Unexpected persistent writer lock or changed approved YAML")
            generations[str(phase)] = {"files": tree(generation), "postActivity": tree(post), "start": sha256(area / f"start-{phase}.json"),
                                       "reference": sha256(area / f"reference-{phase}.json"),
                                       "readback": sha256(area / f"read-{phase}.json"), "database": sha256(copy)}
        for phase, evidence in generations.items():
            if tree(area / "backups" / f"ifw-backup-{int(phase):016x}") != evidence["files"]:
                raise ValueError("Restart changed an original pre-start generation")
            if tree(area / "backups" / f"ifw-backup-{int(phase) + 100:016x}") != evidence["postActivity"]:
                raise ValueError("Restart changed an original post-activity generation")
        cases[journal] = {"profileId": external_id, "configSha256": approved["sha256"],
                          "generations": generations, "reservationChecks": reservation_checks, "settingsStages": stages,
                          "settingsDiscards": discards, "continuedAfterDiscard": continuations}
        cases[journal]["publication"] = check_publication(
            area, journal, post / "snapshot.db", raw, account, app, verifier, csharp, identity, env)
        if os_name == "windows":
            cases[journal]["interruptedPublication"] = check_interrupted_windows_publication(
                area, journal, post / "snapshot.db", raw, account, app, env)
            cases[journal]["originalReservation"] = check_windows_original(
                area, journal, post / "snapshot.db", raw, account, app, verifier, csharp, identity, env)
    if any(sha256(file) != programs[file.name] for file in (app, verifier, assembly, core)):
        raise ValueError("A native program changed during the startup exchange")
    report = {**identity, "programs": programs, "cases": cases}
    write_json(output / "result.json", report)
    return {"programs": programs, "profiles": len(cases), "starts": 4, "receipt": sha256(output / "result.json")}

"""Compare the application storage startup with the shipping worker's ordered storage calls."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import shutil
import sqlite3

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
        generations = {}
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
                started = command([app, area, journal, str(phase), external_id, approved["sha256"], account],
                                  env, area / f"start-{phase}.json")
            generation = inspect_generation(area, phase, external_id, verifier, env, started, baseline, raw)
            expected = expected_after(baseline, account, cutoff, phase, mode == "sensitive")
            after_seq = phase + 100
            post = inspect_generation(area, after_seq, external_id, verifier, env,
                                      {**started, "backup": started["postBackup"], "version": 1}, expected, raw)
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
                              "contendedAtClock": True, "competingProcess": True, "drainedWriterBusy": True, "foreignEditorRefused": True, "configuredSourceRead": ref["configuredSourceRead"]}
            if any(started[k] != v for k, v in startup_fields.items()):
                raise ValueError("The application startup and shipping worker sequence disagree")
            if any(comparable(state(file)) != comparable(expected) for file in (source, copy, reference)):
                raise ValueError("A reopened mapping, journal, account history or album differs from shipping")
            names = {p.name for p in (area / "backups").iterdir()}
            if names != {f"ifw-backup-{s:016x}" for p in range(1, phase + 1) for s in (p, p + 100)}:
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
        cases[journal] = {"profileId": external_id, "configSha256": approved["sha256"], "generations": generations}
    if any(sha256(file) != programs[file.name] for file in (app, verifier, assembly, core)):
        raise ValueError("A native program changed during the startup exchange")
    report = {**identity, "programs": programs, "cases": cases}
    write_json(output / "result.json", report)
    return {"programs": programs, "profiles": len(cases), "starts": 4, "receipt": sha256(output / "result.json")}

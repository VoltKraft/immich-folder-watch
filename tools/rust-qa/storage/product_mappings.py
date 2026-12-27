"""Exchange ordinary mapped writes with the shipping store on closed synthetic v1 profiles."""
from contextlib import closing
from datetime import datetime, timezone
import json
import os
import shutil
import sqlite3
import subprocess

from evidence import sha256, write_json
from product_initialization import ROOT, RUNTIME_VERSION, standalone, state
from product_recovery import command


MARKER = b"ifw-mapping-operations-v1"


def requests(fixture, mode):
    original, = [e for e in fixture["Entries"] if e["AssetId"] == "asset-upload"]
    # Both spellings must resolve to the existing display source. The relative slash is native on Linux.
    display = original["SourcePath"]
    change = dict(original, SourcePath=display + "/Child/../", RelativePath=original["RelativePath"].replace("\\", "/"),
                  AssetId=None, AlbumName="", FileSize=2**63 - 1, Direction=1, Status=1,
                  LastWriteTimeUtc="2032-02-29T02:15:00.1234567+02:00",
                  LastSynchronizedAtUtc="2032-02-29T03:15:00.0000001+02:00",
                  TombstoneExpiresAtUtc="2032-03-01T04:15:00.9999999+02:00")
    fresh = dict(change, RelativePath="Folder/New.jpg", AssetId="shared-asset", AlbumName="旅行",
                 FileSize=9_007_199_254_740_993, Direction=0, Status=0, TombstoneExpiresAtUtc=None)
    sibling = dict(fresh, RelativePath="Folder/Other.jpg", FileSize=17)
    account = dict(fresh, AccountScope=fixture["OtherAccount"], FileSize=83)
    restored = dict(change, FileSize=0, Direction=0, Status=0, TombstoneExpiresAtUtc=None, AssetId="", AlbumName=" ")
    updated = dict(fresh, RelativePath="folder/NEW.jpg" if mode == "insensitive" else fresh["RelativePath"],
                   Direction=1, FileSize=42, AssetId=None, AlbumName="")
    return {"first": [change, fresh, sibling, account], "second": [restored, updated]}


def utc(value):
    if value is None:
        return None
    instant = datetime.fromisoformat(value).astimezone(timezone.utc)
    return instant.strftime("%Y-%m-%dT%H:%M:%S.") + value.split(".")[1][:7] + "+00:00"


def expected_state(previous, entries, fixture, mode):
    version, catalog, tables = previous
    rows = {(r[1], r[3], r[5]): r for r in tables["sync_entries"]}
    target, = [r for r in rows.values() if r[1] == fixture["Account"] and
               r[4] == fixture["Repairs"][0]["OriginalEntry"]["RelativePath"]]
    for e in entries:
        relative = e["RelativePath"].replace("/", os.sep)
        if relative == target[4]:
            rel_key = target[5]
        else:
            if not relative.isascii():
                raise ValueError("Unexpected new path in the ASCII key control")
            rel_key = relative.upper() if mode == "insensitive" else relative
        key = e["AccountScope"], target[3], rel_key
        rowid = rows[key][0] if key in rows else max(r[0] for r in rows.values()) + 1
        rows[key] = (rowid, e["AccountScope"], fixture["Source"], target[3], relative, rel_key,
                     e["AssetId"], e["AlbumName"], e["FileSize"], utc(e["LastWriteTimeUtc"]), e["Direction"],
                     e["Status"], utc(e["LastSynchronizedAtUtc"]), utc(e["TombstoneExpiresAtUtc"]))
    return version, catalog, {**tables, "sync_entries": sorted(rows.values())}


def delete_exchange(profile, fixture, mode, first_writer, writer, oracle, identity, env):
    area = profile / "deletions"
    area.mkdir(mode=0o700)
    seed = area / "seed.db"
    shutil.copyfile(standalone(profile / "second.db"), seed)
    version, catalog, original = state(seed)
    account = fixture["Account"]
    repaired = fixture["Repairs"][0]["OriginalEntry"]["RelativePath"]
    active, = [r for r in original["sync_entries"] if r[1] == account and r[4] == repaired]
    tombstone, = [r for r in original["sync_entries"] if r[1] == account and r[11] == 1]
    if active[11] != 0 or not any(j[1:4] == (account, active[3], active[5]) for j in original["sync_timestamp_repairs"]):
        raise ValueError("Expected an active mapping with its pending timestamp repair")

    # Keep the exact file name in a second source and in the signed fixture's second account.
    sibling = fixture["Source"] + "-Sibling"
    suffix = "-SIBLING" if mode == "insensitive" else "-Sibling"
    controls = []
    for row in (active, tombstone):
        controls.append((-(2 * row[0]), fixture["OtherAccount"], *row[2:]))
        controls.append((-(2 * row[0] + 1), account, sibling, row[3] + suffix, *row[4:]))
    with closing(sqlite3.connect(seed)) as db:
        db.executemany("INSERT INTO sync_entries(rowid,account_scope,source_path,source_key,relative_path,"
                       "relative_path_key,asset_id,album_name,file_size,last_write_time_utc,direction,status,"
                       "last_synchronized_at_utc,tombstone_expires_at_utc) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)", controls)
        db.commit()
    expected = {**original, "sync_entries": sorted(original["sync_entries"] + controls)}
    if state(seed) != (version, catalog, expected):
        raise ValueError("Incorrect source or account control before deletion")
    previous = seed
    previous_hash = sha256(seed)
    result = {"seed": previous_hash, "steps": []}
    other_writer = "csharp" if first_writer == "rust" else "rust"
    for name, row, engine, removed in (("remove-active", active, first_writer, True),
            ("repeat-active", active, other_writer, False), ("remove-tombstone", tombstone, other_writer, True),
            ("repeat-tombstone", tombstone, first_writer, False)):
        step = area / name
        step.mkdir(mode=0o700)
        database = step / "state.db"
        shutil.copyfile(standalone(previous), database)
        if sha256(database) != previous_hash:
            raise ValueError("Deletion did not start on the previous closed generation")
        (step / "qa.marker").write_bytes(MARKER)
        write_json(step / "delete.json", dict(AccountScope=row[1], SourcePath=row[2], RelativePath=row[4],
                                              ExpectedRemoved=removed))
        shipping = [*oracle, step, mode, "delete"]
        if engine == "rust":
            receipt = command([writer, step, mode, "delete"], env, step / "write.json")
            wanted = {"removed": removed, "failedWrites": 0}
        else:
            receipt = command([*shipping, "write"], env, step / "write.json")
            wanted = {**identity, "operation": "write", "absent": True, "removed": removed}
        if receipt != wanted:
            raise ValueError("Unexpected committed mapping deletion receipt")
        if removed:
            expected["sync_entries"].remove(row)
        if state(database) != (version, catalog, expected):
            raise ValueError("The mapping deletion changed unexpected rows or schema")
        readback = command([*shipping, "read"], env, step / "reopen.json")
        if (readback != {**identity, "operation": "read", "absent": True, "removed": None}
                or state(database) != (version, catalog, expected) or sha256(previous) != previous_hash):
            raise ValueError("The shipping reopen or original generation differs")
        previous, previous_hash = database, sha256(database)
        result["steps"].append(dict(name=name, writer=engine, removed=removed, database=previous_hash,
                                    rowid=row[0], remaining=len(expected["sync_entries"])))
    return result


def run(output, writer, assembly, dotnet, env, os_name, arch):
    output = output.resolve()
    if not output.is_relative_to(ROOT / "artifacts/rust"):
        raise ValueError("Expected a private mapping trial under repository artifacts/rust")
    output.mkdir(mode=0o700)
    programs = output / "programs"
    programs.mkdir()
    core = assembly.with_name("ImmichFolderWatch.Core.dll")
    for file in (writer, assembly, core):
        shutil.copyfile(file, programs / file.name)
        if sha256(programs / file.name) != sha256(file):
            raise ValueError("Mapping fixture executable copy differs")
    binaries = {name: sha256(file) for name, file in (("writer", writer), ("assembly", assembly), ("core", core))}
    oracle = [dotnet, "exec", "--fx-version", RUNTIME_VERSION, "--roll-forward", "Disable", assembly, "--product-mappings"]
    result = {"os": os_name, "arch": arch, **binaries, "runtime": RUNTIME_VERSION, "modes": {}}
    identity = {"os": os_name, "arch": arch, "runtime": RUNTIME_VERSION, "assembly": binaries["assembly"], "core": binaries["core"]}
    result["deletions"] = {}
    for mode in ("sensitive", "insensitive"):
        directory = output / mode
        directory.mkdir()
        fixtures = ROOT / "rust/tests/fixtures/legacy" / os_name / "sqlite"
        fixture = json.loads((fixtures / (mode + ".expected.json")).read_bytes())
        if fixture["PathsCaseSensitive"] != (mode == "sensitive"):
            raise ValueError("Unexpected shipping mapping comparison mode")
        plans = requests(fixture, mode)
        donor = directory / "original.db"
        with closing(sqlite3.connect(donor)) as db:
            db.executescript((fixtures / (mode + ".sql")).read_text(encoding="utf-8"))
        baseline = state(donor)
        before = sha256(donor)
        for first_writer in ("rust", "csharp"):
            profile = directory / (first_writer + "-first")
            profile.mkdir(mode=0o700)
            database = profile / "state.db"
            shutil.copyfile(donor, database)
            (profile / "qa.marker").write_bytes(MARKER)
            expected = baseline
            events = []
            for phase, ops in plans.items():
                write_json(profile / (phase + ".json"), ops)
                expected = expected_state(expected, ops, fixture, mode)
                engine = first_writer if phase == "first" else {"rust": "csharp", "csharp": "rust"}[first_writer]
                csharp = [*oracle, profile, mode, phase]
                for name, args in [(engine + "-write", [writer, profile, mode, phase] if engine == "rust" else [*csharp, "write"]),
                                   ("csharp-reopen", [*csharp, "read"])]:
                    with (profile / f"{phase}-{name}.json").open("xb") as log:
                        subprocess.run(args, cwd=ROOT, env=env, check=True, timeout=120, stdout=log)
                    record = json.loads((profile / f"{phase}-{name}.json").read_bytes())
                    if name.startswith("csharp"):
                        if ([record[k] for k in ("os", "arch", "runtime", "assembly", "core")] !=
                                [os_name, arch, RUNTIME_VERSION, binaries["assembly"], binaries["core"]] or
                                record["operation"] != ("read" if name == "csharp-reopen" else "write") or len(record["seen"]) != len(ops)):
                            raise ValueError("Unexpected shipping mapping reader or incomplete readback")
                    elif record != {"writes": len(ops), "failedWrites": 0}:
                        raise ValueError("Rust did not commit every accepted mapping write")
                    if state(database) != expected:
                        raise ValueError(f"Unexpected mapping columns, physical row identity or collateral change in {profile.name}/{phase}-{name}")
                    events.append(f"{phase}-{name}")
                copy = profile / (phase + ".db")
                shutil.copyfile(standalone(database), copy)
                if state(copy) != expected:
                    raise ValueError("The closed mapped database could not be reopened")
            result["modes"].setdefault(mode, {})[profile.name] = {
                "events": events, "donor": before, "first": sha256(profile / "first.db"),
                "second": sha256(profile / "second.db"), "finalEntryRows": len(expected[2]["sync_entries"])}
            result["deletions"].setdefault(mode, {})[profile.name] = delete_exchange(
                profile, fixture, mode, first_writer, writer, oracle, identity, env)
        if sha256(donor) != before:
            raise ValueError("The original synthetic mapping fixture changed")
    write_json(output / "result.json", result)
    return result

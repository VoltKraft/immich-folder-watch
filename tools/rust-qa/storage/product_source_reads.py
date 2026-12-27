"""Compare bounded product mapping reads with native shipping store calls on marked profiles."""
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import sqlite3

from evidence import sha256, write_json
from product_initialization import ROOT, RUNTIME_VERSION, state
from product_journal_reads import cases as journal_cases
from product_recovery import command


MARKER = b"ifw-source-reads-v1"
FIELDS = ("AccountScope", "SourcePath", "RelativePath", "AssetId", "AlbumName", "FileSize",
          "LastWriteTimeUtc", "Direction", "Status", "LastSynchronizedAtUtc", "TombstoneExpiresAtUtc")
STAMP = "2024-02-29T03:04:05.1234567+00:00"
SYNC = "2024-03-01T05:06:07.2345678+00:00"
ENCODINGS = {"UTF-8": "utf-8", "UTF-16le": "utf-16-le", "UTF-16be": "utf-16-be"}


def marked(area):
    area.mkdir(mode=0o700)
    (area / "qa.marker").write_bytes(MARKER)
    return area


def cases(donor, sql, encoding, sensitive, uppercase):
    # The source is a database label only. Both native processes resolve its ordinary relative spelling from ROOT.
    source = str(ROOT / "ifw-synthetic" / "Média")
    other, broken, disputed = (str(ROOT / "ifw-synthetic" / tail) for tail in ("Other", "Broken", "Historical"))
    paired = str(ROOT / "ifw-synthetic" / "ƛ-pair")
    active, foreign, spaced = "Read-A", "read-a", " Read-A "
    def key(text):
        return text if sensitive else text.translate(uppercase)
    def path(text):
        return text.replace("/", os.sep)
    rows = {}
    physical_keys = {}
    with closing(sqlite3.connect(donor)) as db:
        db.execute(f'PRAGMA encoding="{encoding}"')
        db.executescript(sql)
        if db.execute("PRAGMA encoding").fetchone()[0].casefold() != encoding.casefold():
            raise ValueError("Unexpected fixture database encoding")
        def add(account, origin, rel, *, asset=None, expiry=None, last=SYNC, stored_key=None):
            number = len(rows) + 1
            rel = path(rel)
            data = [account, origin, rel, asset, "" if number % 2 else "旅行", 2**53 + number, STAMP,
                    number % 2, int(expiry is not None), last, expiry]
            physical = [-number, account, origin, key(origin), rel, key(rel) if stored_key is None else stored_key, *data[3:]]
            db.execute("INSERT INTO sync_entries(rowid,account_scope,source_path,source_key,relative_path,relative_path_key,"
                       "asset_id,album_name,file_size,last_write_time_utc,direction,status,last_synchronized_at_utc,"
                       "tombstone_expires_at_utc) VALUES(" + ",".join("?" for _ in physical) + ")", physical)
            rows[account, origin, rel] = dict(zip(FIELDS, data, strict=True))
            physical_keys[account, origin, rel] = dict(RowId=physical[0], SourceKey=physical[3], RelativePathKey=physical[5])
        for rel in ("order-😀", "order-Ā", "order-𐐨", "order-\ue000", "order-A", "order-ß", "order-σ",
                    "Straße/σς-𐐨.jpg", "parts/../exact.jpg", "./prefix.jpg", "double//slash.jpg", "back\\slash.jpg"):
            add(active, source, rel, asset="synthetic-" + str(len(rows)))
        add(active, source, "null.jpg")
        add(active, source, "empty.jpg", asset="")
        add(active, source, "future.jpg", expiry="2090-01-02T03:04:05.1234567+00:00")
        add(active, source, "past.jpg", expiry="2002-01-02T03:04:05.1234567+00:00")
        add(foreign, source, "order-A", asset="foreign")
        add(spaced, source, "order-A", asset="spaced")
        add(active, other, "order-A", asset="elsewhere")
        add(active, broken, "a-good", asset="good")
        add(active, broken, "z-bad", last="2024-02-29T99:04:05.1234567+00:00")
        add(foreign, broken, "z-bad", asset="valid-other-account")
        # Older ICU stores U+019B unchanged. U+A7DC is its newer uppercase mapping.
        if not sensitive:
            add(active, disputed, "ƛ", asset="old-casing", stored_key="ƛ")
            add(active, paired, "Ƛ", asset="writer-profile")
        add("unknown-origin", source, "known")
        db.execute("UPDATE sync_entries SET source_key='unexplained' WHERE account_scope='unknown-origin'")
        add("unknown-file", source, "name", stored_key="unexplained")
        repairs = journal_cases(db, ROOT, ENCODINGS[encoding], key)
        db.commit()
    def listing(account, origin):
        selected = [(key(rel), row) for (a, s, rel), row in rows.items() if (a, s) == (account, origin)]
        return [row for _, row in sorted(selected, key=lambda item: item[0].encode(ENCODINGS[encoding]))]
    def physical_row(row):
        return {**row, **physical_keys[row["AccountScope"], row["SourcePath"], row["RelativePath"]]}
    plan = []
    def request(name, account, origin, outcome, value=None, relative=None, rust_error=None, **limits):
        query = dict(name=name, account=account, source=origin, shipping=dict(outcome=outcome, value=value), **limits)
        if relative is not None:
            query["relative"] = relative
        if rust_error is not None:
            query["rust"] = dict(outcome=rust_error, value=None)
        elif outcome in ("list", "point"):
            result = [physical_row(row) for row in value] if outcome == "list" else physical_row(value)
            query["rust"] = dict(outcome=outcome, value=result)
        plan.append(query)
    main = listing(active, source)
    request("list-source", active, source, "list", main)
    request("list-relative-source", active, "ifw-synthetic/temp/../Média/", "list", main)
    request("list-source-case", active, key(source).lower(), "list", [] if sensitive else main)
    for name, scope, origin in (("other-account", foreign, source), ("spaced-account", spaced, source), ("other-source", active, other)):
        request("list-" + name, scope, origin, "list", listing(scope, origin))
        request("point-" + name, scope, origin, "point", rows[scope, origin, "order-A"], "order-A")
    request("account-case-miss", "READ-A", source, "list", [])
    request("empty-source-zero-budget", active, source + "-absent", "list", [], maxRows=0, maxBytes=0)
    for row in main:
        rel = row["RelativePath"]
        request("point-" + rel, active, source, "point", row, rel)
    folded = rows[active, source, path("Straße/σς-𐐨.jpg")]
    request("simple-uppercase", active, source, "missing" if sensitive else "point",
            None if sensitive else folded, "STRAßE/ΣΣ-𐐀.JPG")
    for name in ("STRASSE/ΣΣ-𐐀.JPG", "exact.jpg", "prefix.jpg", "double/slash.jpg"):
        request("literal-miss-" + name, active, source, "missing", relative=name)
    slash = rows[active, source, "back\\slash.jpg"]
    request("native-separators", active, source, "point" if os.name == "nt" else "missing",
            slash if os.name == "nt" else None, "back/slash.jpg")
    request("selected-malformed-list", active, broken, "format")
    request("selected-malformed-point", active, broken, "format", relative="z-bad")
    request("valid-neighbor", active, broken, "point", rows[active, broken, "a-good"], "a-good")
    request("malformed-other-account", foreign, broken, "list", listing(foreign, broken))
    request("unknown-in-malformed-source", active, broken, "missing", relative="not-there")
    request("unexplained-source-in-account", "unknown-origin", other, "list", [], rust_error="origin")
    request("unexplained-file-in-source", "unknown-file", source, "missing", relative="third", rust_error="origin")
    if not sensitive:
        if key("ƛ") == "Ƛ":
            request("paired-source-writer", active, paired, "point", rows[active, paired, "Ƛ"], relative="ƛ")
        else:
            request("possible-pair-alias", active, paired, "missing", relative="ƛ", rust_error="origin")
    request("invalid-account", "  ", source, "argument")
    request("invalid-source", active, "  ", "argument")
    request("invalid-file", active, source, "argument", relative="")
    request("rooted-file", active, source, "argument", relative=path("/rooted"))
    request("row-limit", active, source, "list", main, rust_error="limit", maxRows=len(main)-1)
    request("byte-limit", active, source, "point", folded, folded["RelativePath"], rust_error="limit", maxBytes=1)
    if not sensitive:
        # Shipping queries the physical key. The Rust operation also needs a proven original identity.
        request("ambiguous-upper-point", active, disputed, "missing", relative="Ƛ", rust_error="origin")
        if key("ƛ") != "ƛ":
            request("ambiguous-list", active, disputed, "list", listing(active, disputed), rust_error="origin")
    request("healthy-after-rejections", active, source, "list", main)
    return plan + repairs


def run(output, reader, assembly, dotnet, env, os_name, arch):
    output = output.resolve()
    if not output.is_relative_to((ROOT / "artifacts/rust").resolve()):
        raise ValueError("Expected a private source read trial below artifacts/rust")
    marked(output)
    identity = dict(os=os_name, arch=arch, runtime=RUNTIME_VERSION, assembly=sha256(assembly),
                    core=sha256(assembly.with_name("ImmichFolderWatch.Core.dll")))
    csharp = [dotnet, "exec", "--fx-version", RUNTIME_VERSION, "--roll-forward", "Disable", assembly, "--product-source-reads"]
    probe = command([*csharp, output, "profile"], env, output / "casing.json")
    tables = ROOT / "rust/crates/ifw-persistence/src/mapping"
    table, = [p for p in tables.glob("*.tsv") if sha256(p) == probe["table"]]
    if probe["identity"] != identity:
        raise ValueError("Unexpected shipping source read runtime")
    mapping = dict(tuple(int(v, 16) for v in line.split()) for line in table.read_text().splitlines()[1:])
    programs = output / "programs"
    programs.mkdir()
    for file in (reader, assembly, assembly.with_name("ImmichFolderWatch.Core.dll")):
        shutil.copyfile(file, programs / file.name)
        if sha256(programs / file.name) != sha256(file):
            raise ValueError("Retained source read program differs from compiler output")
    results = {}
    for mode in ("native", "sensitive", "insensitive"):
        sensitive = (os_name != "windows") if mode == "native" else mode == "sensitive"
        sql_file = ROOT / "rust/tests/fixtures/legacy" / os_name / "sqlite" / ("sensitive.sql" if sensitive else "insensitive.sql")
        for encoding in ENCODINGS:
            area = marked(output / (mode + "-" + encoding.lower()))
            donor = area / "donor.db"
            plan = cases(donor, sql_file.read_text(encoding="utf-8"), encoding, sensitive, mapping)
            write_json(area / "cases.json", plan)
            original = sha256(donor)
            baseline = state(donor)
            for name in ("csharp", "rust"):
                shutil.copyfile(donor, area / (name + ".db"))
            reference = command([*csharp, area, mode], env, area / "shipping.json")
            native = command([reader, area, mode, table.stem], env, area / "rust.json")
            if (reference != dict(identity=identity, outcomes=[q["shipping"]["outcome"] for q in plan]) or
                    native != dict(writes=0, outcomes=[q.get("rust", q["shipping"])["outcome"] for q in plan])):
                raise ValueError("Incomplete source read comparison")
            if sha256(donor) != original or sha256(area / "rust.db") != original or state(area / "csharp.db") != baseline:
                raise ValueError("Source read changed the synthetic donor, Rust database or shipping catalog and rows")
            results[area.name] = dict(encoding=encoding, mode=mode, sensitive=sensitive, queries=len(plan),
                                      repairQueries=sum(q.get("operation") == "repairs" for q in plan),
                                      files={name: sha256(area / name) for name in
                                             ("cases.json", "donor.db", "rust.db", "csharp.db", "shipping.json", "rust.json")})
    write_json(output / "result.json", dict(identity=identity, reader=sha256(reader), table=probe["table"], profiles=results))
    return dict(profiles=len(results), queries=sum(r["queries"] for r in results.values()),
                repairQueries=sum(r["repairQueries"] for r in results.values()), receipt=sha256(output / "result.json"))

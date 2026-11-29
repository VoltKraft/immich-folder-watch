"""Initialize identical legacy profiles with Rust and the shipping C# store on one native host."""
from contextlib import closing
import json
from pathlib import Path
import shutil
import sqlite3
import subprocess

from evidence import sha256, write_json

ROOT = Path(__file__).resolve().parents[3]
TABLES = ("sync_entries", "sync_account_status", "owned_albums", "sync_timestamp_repairs")
MARKER = b"ifw-initialize-existing-v1"
RUNTIME_VERSION = "10.0.12"


def standalone(path):
    if not path.is_file() or any(Path(str(path) + s).exists() for s in ("-wal", "-shm", "-journal")):
        raise ValueError(f"Expected a closed standalone fixture: {path}")
    return path


def state(path):
    with closing(sqlite3.connect(standalone(path).as_uri() + "?mode=ro&immutable=1", uri=True)) as db:
        if db.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
            raise ValueError(f"SQLite integrity check failed: {path}")
        catalog = db.execute("SELECT type, name, tbl_name, sql FROM sqlite_schema ORDER BY name").fetchall()
        names = {name for kind, name, _, _ in catalog if kind == "table"}
        if not names <= set(TABLES):
            raise ValueError("Unexpected table in synthetic database")
        rows = {t: db.execute(f"SELECT rowid,* FROM {t} ORDER BY rowid").fetchall() for t in TABLES if t in names}
        return db.execute("PRAGMA user_version").fetchone()[0], catalog, rows


def comparable(raw):
    version, catalog, rows = raw
    return version, [(kind, name, table, sql.replace("\r\n", "\n") if sql else sql)
                     for kind, name, table, sql in catalog], rows


def make_cases(output, fixtures):
    cases = {}
    for mode in ("sensitive", "insensitive"):
        sql = (fixtures / (mode + ".sql")).read_text(encoding="utf-8")
        layouts = json.loads((fixtures / (mode + ".legacy-schema-cases.json")).read_bytes())
        if len(layouts) != 16:
            raise ValueError("Missing shipping layout variants")
        for spec in layouts:
            name = mode + "-" + spec["Name"]
            area = output / name
            area.mkdir(mode=0o700)
            (area / "qa.marker").write_bytes(MARKER)
            version, removed = spec["UserVersion"], set(spec["RemovedTables"])
            if version not in (0, 1) or not removed <= set(TABLES[1:]):
                raise ValueError("Unrecognized version or optional table")
            with closing(sqlite3.connect(area / "initial.db")) as db:
                db.executescript(sql)
                for table in removed:
                    db.execute(f"DROP TABLE {table}")
                db.execute(f"PRAGMA user_version={version}")
                db.commit()
            for target in ("state.db", "reference.db"):
                shutil.copyfile(standalone(area / "initial.db"), area / target)
            # Exercise both journal modes for each combination of optional tables.
            journal = "wal" if version == (int(spec["Name"].split("-")[-1]) % 2) else "delete"
            cases[name] = {"journal": journal, "expectedHistory": spec["ExpectedLastSuccessfulSyncUtc"],
                           "initialSha256": sha256(area / "initial.db"), "generations": []}
    return cases


def init_product(area, writer, env, case, phase):
    source = area / "state.db"
    before = state(source)
    with closing(sqlite3.connect(source)) as keeper:
        journal = case["journal"]
        if keeper.execute(f"PRAGMA journal_mode={journal}").fetchone() != (journal,):
            raise ValueError("Could not establish the selected journal mode")
        if journal == "wal":
            keeper.execute("SELECT count(*) FROM sync_entries").fetchone()
        proc = subprocess.run([writer, area, journal, str(phase)], cwd=ROOT, env=env, capture_output=True, timeout=60)
        (area / f"rust-{phase}.log").write_bytes(proc.stderr)
        (area / f"rust-{phase}.json").write_bytes(proc.stdout)
        proc.check_returncode()
    receipt = json.loads(proc.stdout)
    backup = Path(f"ifw-backup-{phase:016x}") / "snapshot.db"
    if (Path(receipt["backup"]) != backup or receipt["version"] != before[0] or
            (receipt["accounts"], receipt["albums"], receipt["repairs"]) !=
            tuple(t in before[2] for t in TABLES[1:])):
        raise ValueError("Product receipt does not describe the original layout")
    if state(area / backup) != before:
        raise ValueError("Backup does not contain the exact pre-initialization catalog and rows")
    shutil.copyfile(standalone(source), area / f"readback-{phase}.db")
    case["generations"].append({"backup": backup.as_posix(), "backupSha256": sha256(area / backup),
                                "writerReceiptSha256": sha256(area / f"rust-{phase}.json")})


def change_mapping(path):
    with closing(sqlite3.connect(path)) as db:
        changed = db.execute("UPDATE sync_entries SET last_synchronized_at_utc=? WHERE relative_path=? AND status=0",
                             ("2042-01-01T00:00:00.0000000+00:00", "download.bin"))
        if changed.rowcount != 1:
            raise ValueError("Expected one synthetic downloaded mapping")
        db.commit()


def run(output, writer, assembly, dotnet, env, os_name, arch):
    output = output.resolve()
    if not output.is_relative_to((ROOT / "artifacts/rust").resolve()):
        raise ValueError("Use an isolated initialization directory below repository artifacts/rust")
    output.mkdir(mode=0o700)
    (output / "qa.marker").write_bytes(MARKER)
    fixtures = ROOT / "rust/tests/fixtures/legacy" / os_name / "sqlite"
    cases = make_cases(output, fixtures)
    binaries = {"writer": sha256(writer), "assembly": sha256(assembly),
                "core": sha256(assembly.with_name("ImmichFolderWatch.Core.dll"))}
    retained = output / "programs"
    retained.mkdir(mode=0o700)
    for binary, expected in ((writer, binaries["writer"]), (assembly, binaries["assembly"]),
                             (assembly.with_name("ImmichFolderWatch.Core.dll"), binaries["core"])):
        shutil.copyfile(binary, retained / binary.name)
        if sha256(retained / binary.name) != expected:
            raise ValueError("Retained compiler output differs from the native program")
    for phase in (1, 2):
        for name, case in cases.items():
            init_product(output / name, writer, env, case, phase)
        with (output / f"shipping-{phase}.log").open("xb") as log:
            command = [dotnet, "exec", "--fx-version", RUNTIME_VERSION, "--roll-forward", "Disable",
                       assembly, "--product-initialization", output, str(phase)]
            subprocess.run(command, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT,
                           timeout=180, check=True)
        receipt = json.loads((output / f"shipping-{phase}.json").read_bytes())
        if ([receipt[k] for k in ("os", "arch", "phase", "runtime", "assembly", "core")] !=
                [os_name, arch, str(phase), RUNTIME_VERSION, binaries["assembly"], binaries["core"]] or
                len(receipt["cases"]) != len(cases) * 2):
            raise ValueError("Unexpected shipping initializer identity or case count")
        for name, case in cases.items():
            area = output / name
            product, reference = area / "state.db", area / "reference.db"
            version, catalog, rows = comparable(state(product))
            for file in (reference, area / f"readback-{phase}.db"):
                if (comparable(state(file)) != (version, catalog, rows) or version != 1 or set(rows) != set(TABLES)
                        or receipt["cases"][f"{name}/{file.name}"] != {"history": case["expectedHistory"], "entries": 3}):
                    raise ValueError(f"Shipping and product initialization diverged in {name} phase {phase}")
            if sha256(area / "initial.db") != case["initialSha256"]:
                raise ValueError("Original input changed")
            if phase == 1:
                shutil.copyfile(standalone(product), area / "product-1.db")
                shutil.copyfile(standalone(reference), area / "reference-1.db")
                for path in (product, reference):
                    change_mapping(path)
            for generation in case["generations"]:
                if sha256(standalone(area / generation["backup"])) != generation["backupSha256"]:
                    raise ValueError("A previous Rust generation changed")
    if binaries != {"writer": sha256(writer), "assembly": sha256(assembly),
                    "core": sha256(assembly.with_name("ImmichFolderWatch.Core.dll"))}:
        raise ValueError("A native binary changed during initialization")
    write_json(output / "result.json", {"os": os_name, "arch": arch, **binaries, "cases": cases})
    return {"cases": len(cases), "generations": sum(len(c["generations"]) for c in cases.values()),
            **binaries, "receipt": sha256(output / "result.json")}

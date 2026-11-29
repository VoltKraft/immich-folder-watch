"""Compare the product transfer clock with shipping C# in both directions on one native host."""
from contextlib import ExitStack, closing
from datetime import date, datetime, timedelta
import json
import shutil
import sqlite3
import subprocess
import time

from clock_wal import finish_race
from evidence import sha256, write_json
from product_initialization import ROOT, RUNTIME_VERSION, standalone, state

MARKER = b"ifw-account-clock-v1"
BASE = (date(2032, 2, 29).toordinal() - 1) * 864_000_000_000 + 1_234_567
MAX_TICKS = 3_155_378_975_999_999_999


def sql_time(ticks):
    point = datetime(1, 1, 1) + timedelta(microseconds=ticks // 10)
    return f"{point.date().isoformat()}T{point:%H:%M:%S}.{ticks % 10_000_000:07d}+00:00"


def ticks_from_sql(value):
    point = datetime.fromisoformat(value[:19])
    return ((point.toordinal() - 1) * 86400 + point.hour * 3600 + point.minute * 60 +
            point.second) * 10_000_000 + int(value[20:27])


def operations(account):
    first = [{"scope": account}, {"scope": account, "ticks": BASE, "offset": 720},
             {"scope": account, "ticks": BASE - 1, "offset": -600},
             {"scope": account, "ticks": BASE}, {"scope": "qa-missing"}]
    for i, scope in enumerate(("qa-A", "qa-a", " qa ", "qa", "qa\0X", "qa\0Y", "\ufeff", "qa-race")):
        first.extend([{"scope": scope}, {"scope": scope, "ticks": BASE + i}])
    first += [{"scope": "qa-min", "ticks": 0}, {"scope": "qa-max", "ticks": MAX_TICKS}]
    second = [{"scope": op["scope"]} for op in first if "ticks" in op]
    second += [{"scope": "qa-A", "ticks": BASE + 1}, {"scope": "qa-a", "ticks": BASE},
               {"scope": account, "ticks": BASE + 2, "offset": -300},
               {"scope": "qa-min", "ticks": 1}, {"scope": "qa-max", "ticks": MAX_TICKS - 1}]
    return {"first": first, "second": second,
            "read": [{"scope": scope} for scope in sorted({op["scope"] for op in first + second})]}


def expected_values(ops, accounts):
    values = []
    for op in ops:
        scope = op["scope"]
        if "ticks" in op:
            if scope not in accounts:
                next_row = max((row[0] for row in accounts.values()), default=0) + 1
                accounts[scope] = (next_row, op["ticks"])
            rowid, previous = accounts[scope]
            accounts[scope] = (rowid, max(previous, op["ticks"]))
        values.append(accounts[scope][1] if scope in accounts else None)
    return values


def verify_file(path, initial, accounts):
    version, catalog, rows = state(path)
    if (version, catalog) != initial[:2]:
        raise ValueError("Account history changed the schema")
    table = "sync_account_status"
    expected = {**initial[2], table: sorted((rowid, scope, sql_time(ticks))
                                             for scope, (rowid, ticks) in accounts.items())}
    if rows != expected:
        raise ValueError("Stored row IDs, account timestamps or an unrelated table changed")


def wait_for(area, suffix, children):
    deadline = time.monotonic() + 100
    while not all((area / f"race-{engine}.{suffix}").is_file() for engine in children):
        if any(child.poll() is not None for child in children.values()) or time.monotonic() >= deadline:
            raise RuntimeError(f"Native clock writers failed to reach {suffix}")
        time.sleep(0.01)


def contend(area, commands, env, inputs):
    children = {}
    with ExitStack() as logs:
        try:
            for engine in commands:
                phase = f"race-{engine}"
                write_json(area / (phase + ".json"), [inputs[engine]])
                stdout = logs.enter_context((area / (phase + ".out.json")).open("xb"))
                stderr = logs.enter_context((area / (phase + ".log")).open("xb"))
                children[engine] = subprocess.Popen([*commands[engine], area, phase], cwd=ROOT, env=env,
                                                     stdout=stdout, stderr=stderr)
            wait_for(area, "ready", children)
            with closing(sqlite3.connect(area / "state.db")) as barrier:
                barrier.execute("BEGIN IMMEDIATE")
                (area / "start").touch(exist_ok=False)
                wait_for(area, "busy", children)
                if ((area / "race-rust.busy").read_bytes() != b"Busy" or
                        (area / "race-csharp.busy").read_bytes() not in (b"5", b"6")):
                    raise ValueError("The native operations did not report SQLite contention")
                stored = barrier.execute("SELECT last_successful_sync_utc FROM sync_account_status "
                                         "WHERE account_scope='qa-race'").fetchone()
                if stored != (sql_time(BASE + 7),):
                    raise ValueError("The excluded writer changed its account")
                if any(child.poll() is not None for child in children.values()):
                    raise ValueError("A clock writer exited while its write was excluded")
                barrier.rollback()
            (area / "retry").touch(exist_ok=False)
            for child in children.values():
                if child.wait(timeout=60) != 0:
                    raise ValueError("Competing native clock writer failed")
        finally:
            for child in children.values():
                if child.poll() is None:
                    child.kill()
                child.wait(timeout=10)


def run(output, writer, assembly, dotnet, env, os_name, arch):
    output = output.resolve()
    if not output.is_relative_to((ROOT / "artifacts/rust").resolve()):
        raise ValueError("Expected an isolated clock trial below repository artifacts/rust")
    output.mkdir(mode=0o700)
    fixtures = ROOT / "rust/tests/fixtures/legacy" / os_name / "sqlite"
    commands = {"rust": [writer], "csharp": [dotnet, "exec", "--fx-version", RUNTIME_VERSION,
                                              "--roll-forward", "Disable", assembly, "--product-clock"]}
    core = assembly.with_name("ImmichFolderWatch.Core.dll")
    archives = output / "programs"
    archives.mkdir()
    binaries = {}
    for label, path in (("writer", writer), ("assembly", assembly), ("core", core)):
        binaries[label] = sha256(path)
        shutil.copyfile(path, archives / path.name)
        if sha256(archives / path.name) != binaries[label]:
            raise ValueError("Clock trial executable copy differs")
    identity = {"os": os_name, "arch": arch, "runtime": RUNTIME_VERSION,
                "assembly": binaries["assembly"], "core": binaries["core"]}

    def read_result(path, engine):
        report = json.loads(path.read_bytes())
        if engine == "csharp" and any(report.get(k) != v for k, v in identity.items()):
            raise ValueError("Clock oracle executable, runtime or architecture differs")
        if engine == "rust" and report.get("failedWrites") != int(path.name == "race-rust.out.json"):
            raise ValueError("Storage worker shutdown count differs from the observed write failures")
        return report["values"]

    trials = {}
    for mode in ("sensitive", "insensitive"):
        prefix = output / mode
        prefix.mkdir()
        seed = prefix / "initial.db"
        account = json.loads((fixtures / f"{mode}.expected.json").read_bytes())["Account"]
        with closing(sqlite3.connect(seed)) as db:
            db.executescript((fixtures / f"{mode}.sql").read_text(encoding="utf-8"))
            if db.execute("UPDATE sync_account_status SET rowid=-17 WHERE account_scope=?", (account,)).rowcount != 1:
                raise ValueError("Missing original account")
            db.commit()
        original = state(seed)
        plan = operations(account)
        for first, second in (("rust", "csharp"), ("csharp", "rust")):
            area = prefix / (first + "-first")
            area.mkdir(mode=0o700)
            (area / "qa.marker").write_bytes(MARKER)
            db = area / "state.db"
            shutil.copyfile(standalone(seed), db)
            history = {scope: (rowid, ticks_from_sql(stamp)) for rowid, scope, stamp in original[2]["sync_account_status"]}
            receipts = {}
            for phase, engines in (("first", [first]), ("second", [second]), ("read", [first, second])):
                write_json(area / (phase + ".json"), plan[phase])
                expected = expected_values(plan[phase], history)
                for engine in engines:
                    out = area / f"{phase}-{engine}.out.json"
                    with out.open("xb") as stdout, (area / f"{phase}-{engine}.log").open("xb") as stderr:
                        subprocess.run([*commands[engine], area, phase], cwd=ROOT, env=env, stdout=stdout,
                                       stderr=stderr, check=True, timeout=60)
                    if read_result(out, engine) != expected:
                        raise ValueError(f"{engine} account readback differs in {mode}/{first}-first/{phase}")
                    receipts[out.name] = sha256(out)
                verify_file(db, original, history)
                shutil.copyfile(standalone(db), area / (phase + ".db"))
            if first == "rust":
                later = "rust" if mode == "sensitive" else "csharp"
                race = {engine: {"scope": "qa-race", "ticks": BASE + (21 if engine == later else 20)}
                        for engine in commands}
                # Give the contenders their own original file family. The legacy
                # state.db path receives the verified final standalone copy.
                writers = area / "race-original"
                writers.mkdir(mode=0o700)
                shutil.copyfile(area / "qa.marker", writers / "qa.marker")
                shutil.copyfile(standalone(db), writers / "state.db")
                contend(writers, commands, env, race)
                for path in writers.iterdir():
                    if path.name.startswith("race-") or path.name in {"start", "retry"}:
                        shutil.copyfile(path, area / path.name)
                for engine, op in race.items():
                    out = area / f"race-{engine}.out.json"
                    values = read_result(out, engine)
                    if values not in ([op["ticks"]], [BASE + 21]):
                        raise ValueError("Competing writer observed a regressed completion")
                    receipts[out.name] = sha256(out)
                expected_values(list(race.values()), history)
                closed, recovery = finish_race(writers, area, commands, env,
                                              lambda p: verify_file(p, original, history), read_result,
                                              history["qa-race"][1])
                shutil.copyfile(closed, db)
                verify_file(db, original, history)
            trials[f"{mode}/{first}-first"] = {"receipts": receipts, "database": sha256(db)}
            if first == "rust" and recovery is not None:
                trials[f"{mode}/{first}-first"]["raceRecovery"] = recovery
    result = {**binaries, "os": os_name, "arch": arch, "trials": trials}
    write_json(output / "result.json", result)
    return {**binaries, "profiles": len(trials), "contention": 2, "receipt": sha256(output / "result.json")}

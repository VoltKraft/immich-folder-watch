"""Check the shipping GetTimestampRepairsAsync reader against detached synthetic Linux journals."""

import argparse
from contextlib import closing
from dataclasses import dataclass, replace
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import subprocess
import sys
import tempfile

from cases import TIMES, cases, edited

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(HERE.parent))
from evidence import sha256, verify_fixture, write_json


@dataclass
class Template:
    path: Path
    scope: str
    source_key: str
    raw: str
    reference: dict


def prepare_templates(corpus, directory):
    templates = {}
    for mode in ("sensitive", "insensitive"):
        target = directory / (mode + ".db")
        with closing(sqlite3.connect(target)) as db:
            db.executescript((corpus / f"sqlite/{mode}.sql").read_text(encoding="utf-8"))
            [(scope, source, raw)] = db.execute(
                "SELECT account_scope, source_key, repair_json FROM sync_timestamp_repairs").fetchall()
        [reference] = json.loads((corpus / f"sqlite/{mode}.expected.json").read_bytes())["Repairs"]
        templates[mode] = Template(target, scope, source, raw, reference)
    return templates


def compact(result, reference, cwd):
    if "error" in result or not result["rows"]:
        return result
    [row] = result["rows"]
    fields = {}
    for key, val in row.items():
        if key == "OriginalEntry":
            for name, item in val.items():
                if item != reference[key][name]:
                    if name == "SourcePath" and item.startswith(str(cwd) + "/"):
                        item = "$PRIVATE_CWD" + item[len(str(cwd)):]
                    fields[f"OriginalEntry.{name}"] = item
        elif val != reference[key]:
            fields[key] = val
    return {"rows": 1, "changes": fields}


def observe(dotnet, assembly, trials, templates, cwd, zone):
    requests = cwd / "inputs"
    requests.mkdir()
    selectors = []
    for i, case in enumerate(trials):
        template = templates[case.mode]
        target = requests / f"{i}.db"
        shutil.copyfile(template.path, target)
        with closing(sqlite3.connect(target)) as db:
            if db.execute("UPDATE sync_timestamp_repairs SET repair_json = ?", (case.raw,)).rowcount != 1:
                raise ValueError("Expected a single stored repair")
            db.commit()
        selectors.append({"Scope": template.scope if case.query_scope is None else case.query_scope,
                          "Source": template.reference["OriginalEntry"]["SourcePath"] if case.query_source is None else case.query_source,
                          "Sensitive": case.case_sensitive})
    write_json(requests / "trials.json", selectors)
    env = dict(os.environ, TZ=zone, DOTNET_ROLL_FORWARD="Disable", DOTNET_CLI_TELEMETRY_OPTOUT="1")
    command = [dotnet, "exec", "--fx-version", "10.0.12", str(assembly), "--product-repair-codec", str(requests)]
    completed = subprocess.run(command, cwd=cwd, env=env, stdout=subprocess.PIPE, check=True, timeout=120)
    report = json.loads(completed.stdout)
    observed = report.pop("results")
    if report["runtime"] != ".NET 10.0.12" or report["jsonVersion"] != "11.0.0.0":
        raise ValueError(f"Unexpected reference runtime or JSON assembly: {report}")
    results = {}
    for case, got in zip(trials, observed, strict=True):
        if json.dumps(got, sort_keys=True) != json.dumps(case.expected, sort_keys=True):
            raise ValueError(f"{zone}/{case.name}: expected {case.expected}, observed {got}")
        if case.name in results:
            raise ValueError(f"Duplicate trial name: {case.name}")
        results[case.name] = {
            "payloadSha256": hashlib.sha256(case.raw.encode("utf-8")).hexdigest(),
            **compact(got, templates[case.mode].reference, cwd),
        }
    return report, results


def timezone_controls(trials):
    # February 29, 2024 is UTC-05:00 in America/New_York. Zoned tokens are controls.
    conversions = {
        "time-date-only": "2024-02-29T05:00:00+00:00",
        "time-hours-minutes": "2024-03-01T04:04:00+00:00",
        "time-no-zone": "2024-03-01T04:04:05+00:00",
    }
    selected = []
    for case in trials:
        if case.name in conversions:
            [row] = case.expected["rows"]
            row = edited(row, "CreationTimeUtc", conversions[case.name])
            selected.append(replace(case, expected={"rows": [row]}))
        elif case.name in ("time-negative-offset", "time-z"):
            selected.append(case)
    return selected


def timestamp_cases(utc, new_york, baseline):
    results = []
    for label, token, _ in TIMES:
        name = "time-" + label
        sample = {"name": name, "input": token}
        for zone, observations in [("utc", utc), ("newYork", new_york)]:
            if name in observations:
                row = observations[name]
                sample[zone] = None if "error" in row else row["changes"].get("CreationTimeUtc", baseline)
        results.append(sample)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dotnet", default="dotnet")
    parser.add_argument("--readback", type=Path, required=True, help="locally built StorageReadback.dll")
    parser.add_argument("--output", type=Path, required=True, help="new directory for the JSON receipt")
    args = parser.parse_args()
    if sys.platform != "linux":
        parser.error("This fixture uses Linux path normalization and TZ process settings.")
    dotnet = str(Path(args.dotnet).resolve()) if Path(args.dotnet).is_file() else args.dotnet
    assembly = args.readback.resolve(strict=True)
    sdk = subprocess.check_output([dotnet, "--version"], cwd=ROOT, text=True).strip()
    if sdk != json.loads((ROOT / "global.json").read_bytes())["sdk"]["version"]:
        raise ValueError(f"Unexpected .NET SDK {sdk}")
    corpus = ROOT / "rust/tests/fixtures/legacy/linux"
    manifest = verify_fixture(corpus, "linux")
    args.output.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(dir=args.output.resolve()) as temp:
        work = Path(temp)
        utc, new_york = work / "utc", work / "new-york"
        utc.mkdir()
        new_york.mkdir()
        templates = prepare_templates(corpus, work)
        ordinary = templates["sensitive"]
        folded = templates["insensitive"]
        all_trials = list(cases(ordinary.raw, ordinary.reference, folded.raw, folded.reference, folded.source_key, utc))
        runtime, original = observe(dotnet, assembly, all_trials, templates, utc, "UTC")
        second_runtime, alternate = observe(dotnet, assembly, timezone_controls(all_trials),
                                            templates, new_york, "America/New_York")
        if runtime != second_runtime:
            raise ValueError("Timezone controls ran under a different runtime")
    verify_fixture(corpus, "linux")
    binaries = [assembly, assembly.with_name("ImmichFolderWatch.Core.dll"), assembly.with_name("System.Text.Json.dll")]
    receipt = {
        "format": "ifw-shipping-repair-codec-v1", "sdk": sdk, "runtime": runtime,
        "binarySha256": {p.name: sha256(p) for p in binaries},
        "corpusManifestSha256": sha256(corpus / "manifest.json"), "shippingReference": manifest["BehavioralBaseline"],
        "sourceSha256": {p.name: sha256(p) for p in [Path(__file__), HERE / "cases.py",
                                                      HERE.parent / "dotnet/ProductRepairCodec.cs"]},
        "reference": {mode: t.reference for mode, t in templates.items()},
        "utcCount": len(original), "newYorkCount": len(alternate),
        "timestampCases": timestamp_cases(original, alternate, ordinary.reference["CreationTimeUtc"]),
        "UTC": original, "America/New_York": alternate,
    }
    write_json(args.output / "result.json", receipt)
    print(f"Passed {len(original)} shipping repair reads in UTC and {len(alternate)} in America/New_York.")


if __name__ == "__main__":
    main()

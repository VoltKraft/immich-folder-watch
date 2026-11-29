"""Compare cancellation, saving and restart on the released Linux 3.0.4 application service."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tools/RustCompatibilityOracle/installed"))
import signed_linux
from signed_linux import extract, observer_command, require, sha

ASSEMBLIES = ("ImmichFolderWatch.App.Shared.dll", "ImmichFolderWatch.Immich.dll", "ImmichFolderWatch.Core.dll")
ORIGINAL = b"\xef\xbb\xbfwatch: {}\n"
CHECK = ("check", "report")
SAVING = (*CHECK, "saving")
RESTART = (*SAVING, "restart")
# Each row specifies the expected result, propagated exception and original callback order.
CASES = {
    "allowed": (True, None, RESTART),
    "optional-denied": (True, None, RESTART),
    "required-warning": (True, None, RESTART),
    "required-denied": (False, None, CHECK),
    "bad-url": (False, None, CHECK),
    "bad-key": (False, None, CHECK),
    "invalid-local": (False, None, ()),
    "cancel-before": (None, "OperationCanceledException", ()),
    "cancel-in-check": (None, "OperationCanceledException", CHECK),
    "cancel-in-notification": (None, "OperationCanceledException", CHECK),
    "cancel-in-saving": (None, "TaskCanceledException", SAVING),
    "cancel-in-restart": (None, "OperationCanceledException", RESTART),
    "throw-in-check": (None, "IOException", CHECK),
    "throw-in-notification": (None, "IOException", CHECK),
    "throw-in-saving": (None, "IOException", SAVING),
    "throw-in-restart": (None, "IOException", RESTART),
    "existing-directory": (None, "IOException", SAVING),
}


def verify(profiles, transcript):
    rows = [json.loads(line) for line in transcript.read_bytes().splitlines()]
    require(len(rows) == len(CASES) and {row["policy"] for row in rows} == CASES.keys(),
            "Incomplete signed apply observations")
    for row in rows:
        case = row["policy"]
        success, exception, order = CASES[case]
        target = profiles / case / "config.yaml"
        saved = "restart" in order
        if case == "existing-directory":
            require(target.is_dir() and not any(target.iterdir()), "Changed the directory control")
            before = after = "directory"
        else:
            before = hashlib.sha256(ORIGINAL).hexdigest().upper()
            after = sha(target).upper()
        actual_entries = sorted(p.name for p in target.parent.iterdir())
        require(row["success"] is success and row["exception"] == exception and
                row["directory"] == actual_entries == ["config.yaml", "media"] and
                row["sameReference"] is saved and row["saved"] is saved and (before != after) == saved and
                row["before"] == before and row["after"] == after, "Unexpected file or result for " + case)
        events = row["events"]
        require(tuple(event["stage"] for event in events) == order, "Unexpected callback order for " + case)
        for event in events:
            expected = after if event["stage"] == "restart" else before
            require(event["digest"] == expected, "Unexpected file at callback for " + case)
    return {row["policy"]: {"success": row["success"], "exception": row["exception"], "saved": row["saved"],
                            "stages": [event["stage"] for event in row["events"]]} for row in rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inputs", type=Path, default=ROOT / "artifacts/rust")
    parser.add_argument("--sdk", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    out = args.output.resolve()
    out.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="ifw-signed-apply-") as directory:
        work = Path(directory)
        env = dict(PATH="/usr/bin:/bin", HOME=str(work), XDG_CONFIG_HOME=str(work / "config"),
                   XDG_RUNTIME_DIR=str(work), LANG="C.UTF-8", DOTNET_EnableDiagnostics="0",
                   DOTNET_MULTILEVEL_LOOKUP="0", DOTNET_CLI_TELEMETRY_OPTOUT="1")
        package, release = extract(args.inputs.resolve(), work, out, env, ASSEMBLIES)
        subject = HERE / "Sequence.cs"
        command = observer_command(args.sdk.resolve(), package, out, env, subject, ASSEMBLIES)
        profiles = out / "profiles"
        profiles.mkdir(mode=0o700)
        (profiles / "qa.marker").write_text("private-signed-apply")
        transcript = out / "observations.jsonl"
        trace = out / "host.trace"
        with transcript.open("xb") as stdout:
            subprocess.run([*command, profiles], check=True, timeout=90, stdout=stdout, cwd=work,
                           env={**env, "DOTNET_HOST_TRACE": "1", "DOTNET_HOST_TRACEFILE": str(trace)})
        host = trace.read_text()
        require(f"CoreCLR path = '{package / 'libcoreclr.so'}'" in host and
                all(f"Adding tpa entry: {package / name}, " in host for name in ASSEMBLIES),
                "The observer must run on the signed release runtime and assemblies")
        observed = verify(profiles, transcript)
    files = (subject, Path(__file__), Path(signed_linux.__file__), out / "Sequence.dll", transcript, trace)
    report = dict(release=release, files={path.name: sha(path) for path in files}, observations=observed)
    (out / "result.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()

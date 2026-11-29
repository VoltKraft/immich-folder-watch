"""Build and test the Rust workspace and its feasibility probes on the native host."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

from legacy.oracle_runtime import RUNTIME_VERSION
from workspace_sources import yaml_hashes


ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / "tools/rust-qa"
WORKSPACE = ROOT / "rust"


def main():
    inputs = json.loads((WORKSPACE / "toolchain-inputs.json").read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=sorted(inputs["targets"]))
    parser.add_argument("--output", type=Path, help="Fresh receipt directory below artifacts/rust/feasibility")
    parser.add_argument("--fetch-sources", action="store_true", help="Fetch missing reviewed workspace dependencies")
    args = parser.parse_args()
    area = ROOT / "artifacts/rust/feasibility"
    evidence = args.output.resolve() if args.output else area / args.target
    if evidence == area or not evidence.is_relative_to(area):
        parser.error(f"Use a receipt directory below {area}")
    evidence.mkdir(parents=True, exist_ok=args.output is None)
    suffix = ".exe" if os.name == "nt" else ""
    cargo_target = ROOT / "artifacts/rust/build" / args.target
    scalar_project = str(QA / "legacy/LegacyScalarOracle.csproj")
    empty_feed = ROOT / "artifacts/rust/empty-nuget-feed"
    empty_feed.mkdir(exist_ok=True)
    env = {**os.environ, "CARGO_TARGET_DIR": str(cargo_target),
           "IFW_ORACLE_EXPECT_ARCH": "arm64" if args.target.startswith("aarch64-") else "x64",
           "DOTNET_CLI_HOME": str(ROOT / "artifacts/rust/dotnet-cli"),
           "DOTNET_CLI_TELEMETRY_OPTOUT": "1", "DOTNET_GENERATE_ASPNET_CERTIFICATE": "false",
           "DOTNET_SKIP_FIRST_TIME_EXPERIENCE": "1", "DOTNET_NOLOGO": "1"}
    env.setdefault("CARGO_HOME", str(ROOT / "artifacts/rust/cargo-home"))
    result = {
        "source": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "modifiedSources": subprocess.check_output(
            ["git", "status", "--porcelain", "--", "rust", "tools/rust-qa", ".github/workflows/rust-feasibility.yaml"],
            cwd=ROOT, text=True,
        ).splitlines(),
        "workflowRun": os.getenv("GITHUB_RUN_ID"),
        "target": args.target,
        "operatingSystem": platform.platform(),
        "lockSha256": hashlib.sha256((WORKSPACE / "Cargo.lock").read_bytes()).hexdigest(),
        "yamlInputs": yaml_hashes(),
        "steps": {},
    }
    oracle_dll = cargo_target / "scalar-oracle/LegacyScalarOracle.dll"
    oracle = ["dotnet", "exec", "--fx-version", RUNTIME_VERSION, "--roll-forward", "Disable", str(oracle_dll), "export"]
    ordinary = evidence / "scalar-reference"
    managed = evidence / "managed-scalar-reference"
    compare = [sys.executable, str(QA / "legacy/verify.py"), "--probe",
               str(cargo_target / "release" / ("legacy-probe" + suffix)), "--fixtures", str(WORKSPACE / "tests/fixtures/legacy")]
    commands = {
        "compiler": [sys.executable, str(QA / "check-toolchain.py"), args.target],
        "workspace-sources": [sys.executable, "-B", str(QA / "workspace_sources.py"), args.target,
                              *(["--fetch"] if args.fetch_sources else [])],
        "workspace-boundaries": [
            sys.executable, "-B", str(QA / "workspace-boundaries/check.py"), args.target,
            "--output", str(evidence / "workspace-boundaries.json"),
        ],
        "format": ["cargo", "fmt", "--all", "--check"],
        "clippy": ["cargo", "clippy", "--frozen", "--workspace", "--all-targets", "--", "-D", "warnings"],
        "tests": ["cargo", "test", "--frozen", "--workspace", "--", "--show-output"],
        "release-probes": ["cargo", "build", "--frozen", "--workspace", "--release", "--examples", "--bins"],
        "product-snapshot": [
            sys.executable, "-B", str(QA / "storage/product_snapshot.py"),
            "--reader", str(cargo_target / "release/examples" / ("snapshot_rows" + suffix)),
            "--output", str(evidence / "product-snapshot.json"),
        ],
        "window-reference": [
            sys.executable, str(QA / "replay-window.py"),
            str(cargo_target / "release/examples" / ("window_trace" + suffix)),
        ],
        # This BCL-only console program needs no WPF targeting pack or NuGet
        # sources, even though the shipping solution enables Windows targeting.
        "legacy-restore": ["dotnet", "restore", scalar_project, "--source", str(empty_feed),
                           "-p:EnableWindowsTargeting=false"],
        "legacy-build": ["dotnet", "build", scalar_project, "--no-restore", "--configuration", "Release",
                         "--output", str(oracle_dll.parent), "-p:EnableWindowsTargeting=false"],
        "legacy-oracle": [*oracle, str(ordinary)],
        "legacy-reference": [*compare, "--scalar-reference", str(ordinary),
                             "--require-known-casing", "--output", str(evidence / "legacy.json")],
        "legacy-managed-oracle": [*oracle, str(managed)],
        "legacy-runtime": [sys.executable, "-B", str(QA / "legacy/oracle_runtime.py"), args.target, str(oracle_dll),
                           str(ordinary), str(managed), str(evidence / "legacy-runtime.json")],
        "legacy-managed-reference": [*compare, "--scalar-reference", str(managed),
                                     "--managed-invariant", "--paired-default", str(ordinary),
                                     "--output", str(evidence / "managed-legacy.json")],
    }
    for name, command in commands.items():
        log = evidence / f"{name}.log"
        print(f"Running {name}", flush=True)
        directory = WORKSPACE if command[0] == "cargo" else ROOT
        with log.open("wb") as stream:
            try:
                command_env = env
                if name in {"legacy-oracle", "legacy-managed-oracle"}:
                    mode = "1" if name == "legacy-managed-oracle" else "0"
                    command_env = {**env, "DOTNET_SYSTEM_GLOBALIZATION_INVARIANT": mode}
                status = subprocess.run(command, cwd=directory, env=command_env, stdout=stream,
                                        stderr=subprocess.STDOUT, timeout=900).returncode
            except subprocess.TimeoutExpired:
                status = 124
                stream.write(b"Timed out after 900 seconds.\n")
        if name == "release-probes" and result["yamlInputs"] != yaml_hashes():
            with log.open("ab") as stream:
                stream.write(b"The YAML reader inputs changed during the native builds.\n")
            status = 1
        result["steps"][name] = {"exitCode": status, "log": log.name}
        if name == "tests" and os.name == "nt":
            lines = log.read_text(encoding="utf-8", errors="replace").splitlines()
            observations = {marker: [line.removeprefix(marker + "=") for line in lines if line.startswith(marker + "=")]
                            for marker in ("distinct_short_name", "short_name_denial_verified")}
            verified = all(values == ["true"] for values in observations.values())
            result["windowsDistinctShortName"] = {**observations, "verified": verified}
            if not status and env.get("IFW_RUST_REQUIRE_WINDOWS_SHORT_NAME") == "1" and not verified:
                status = 1
                result["steps"][name]["exitCode"] = status
                print("Required Windows short-name observation is missing.")
        (evidence / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(log.read_text(encoding="utf-8", errors="replace"), end="", flush=True)
        if status:
            raise SystemExit(status)


if __name__ == "__main__":
    main()

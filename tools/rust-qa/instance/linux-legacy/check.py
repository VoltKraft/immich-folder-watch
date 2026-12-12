"""Compare a native Rust product endpoint with the original signed Linux 3.0.4 coordinator.

Provide the frozen Cargo example executable and its compiler stream, the release bundle
and Pages commit metadata in the existing artifacts/rust layout, and a native .NET SDK.
The private profile and extracted OSTree repository are disposable.
"""
import argparse
from contextlib import ExitStack
import json
import os
from pathlib import Path
import sys
import select
import stat
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tools/RustCompatibilityOracle/installed"))
import signed_linux
from signed_linux import LAUNCH, PINS, extract, observer_command, require, sha

APP_ASSEMBLIES = ("immich-folder-watch.dll", "ImmichFolderWatch.Core.dll")
ASSEMBLIES = (*APP_ASSEMBLIES, "Microsoft.Extensions.Logging.Abstractions.dll")
ENDPOINT = "immich-folder-watch.sock"


def cargo_subject(compiler, arch):
    rows = [json.loads(line) for line in compiler.read_text().splitlines()]
    require(rows[-1] == {"reason": "build-finished", "success": True}, "Cargo build was incomplete")
    target = ROOT / "rust/apps/immich-folder-watch"
    lib, = [r for r in rows if r.get("target", {}).get("name") == "immich_folder_watch"
            and r["target"]["src_path"] == str(target / "src/lib.rs")]
    example, = [r for r in rows if r.get("target", {}).get("name") == "linux_legacy_endpoint"
                and r["target"]["src_path"] == str(target / "examples/linux_legacy_endpoint.rs")]
    require(example["package_id"] == lib["package_id"], "Unexpected product crate")
    binary = Path(example["executable"])
    PINS["native_elf_machine"](binary, arch)
    return binary


def node(path):
    info = path.lstat()
    require(stat.S_ISSOCK(info.st_mode), "Expected a Unix socket")
    return [info.st_dev, info.st_ino]


def line(proc):
    require(select.select([proc.stdout], [], [], 10)[0], "Timed out waiting for the coordinator")
    result = proc.stdout.readline().rstrip("\n")
    require(result, "Coordinator exited before reporting its role")
    return result


def finish(proc, command=None):
    out, err = proc.communicate(input=command, timeout=10)
    require(proc.returncode == 0, f"Observer exit {proc.returncode}: {err}")
    return out.splitlines()


def terminate(proc):
    if proc.poll() is None:
        proc.kill()
        proc.communicate(timeout=5)


def compare(work, output, base_env, signed, candidate, package):
    config = work / "config"
    profile = config / "immich-folder-watch"
    fallback = profile / "runtime"
    first, other = work / "first", work / "other"
    for directory in (config, profile, fallback, first, other):
        directory.mkdir(mode=0o700)
    yaml = profile / "config.yaml"
    original = b"# synthetic coordinator comparison\n"
    yaml.write_bytes(original)
    traces = []
    results = {}
    with ExitStack() as stack:
        def start(shipping, runtime):
            env = dict(base_env, XDG_CONFIG_HOME=str(config))
            if runtime is not None:
                env["XDG_RUNTIME_DIR"] = str(runtime)
            if shipping:
                trace = output / f"signed-host-{len(traces)}.trace"
                traces.append(trace)
                env.update(DOTNET_HOST_TRACE="1", DOTNET_HOST_TRACEFILE=str(trace))
            proc = subprocess.Popen(signed if shipping else [candidate, "observe"], env=env, text=True,
                                    stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            stack.callback(terminate, proc)
            return proc

        for mode, runtime in (("explicit", first), ("configFallback", None)):
            endpoint = (runtime or fallback) / ENDPOINT
            owner = start(True, runtime)
            require(line(owner) == f"primary {yaml}", "Shipping coordinator did not acquire the original path")
            held = node(endpoint)
            require(finish(start(False, runtime)) == ["occupied"] and node(endpoint) == held
                    and owner.poll() is None, "Rust changed the existing signed endpoint")
            require(finish(owner, "quit\n") == [] and not endpoint.exists(), "Signed release failed")

            rust = start(False, runtime)
            require(line(rust) == "claimed", "Rust could not acquire the released path")
            current = node(endpoint)
            secondary = finish(start(True, runtime))
            require(secondary == [f"secondary {yaml}", "signalled=False"] and node(endpoint) == current,
                    f"Unexpected original secondary result: {secondary}")
            alternate = start(True, other)
            require(line(alternate) == f"primary {yaml}", "Expected a separate primary for this alternate runtime")
            alternate_id = node(other / ENDPOINT)
            require(alternate_id != current and node(endpoint) == current and rust.poll() is None,
                    "Expected two independent current socket identities")
            require(finish(alternate, "quit\n") == [] and not (other / ENDPOINT).exists(), "Alternate release failed")
            require(finish(rust, "quit\n") == ["released 2"] and not endpoint.exists(), "Rust release failed")
            next_owner = start(True, runtime)
            require(line(next_owner) == f"primary {yaml}" and finish(next_owner, "quit\n") == []
                    and not endpoint.exists(), "Released entry could not be reclaimed by shipping")
            results[mode] = dict(original=held, rust=current, alternate=alternate_id, rustRefused=True,
                                 signedSecondary=secondary[1], rejectedConnections=2, signedReacquired=True)

    require(yaml.read_bytes() == original and set(profile.rglob("*")) == {yaml, fallback},
            "Synthetic profile content changed during the launch comparison")
    for file in traces:
        stream = file.read_text()
        require(f"CoreCLR path = '{package / 'libcoreclr.so'}'" in stream and
                all(f"Adding tpa entry: {package / name}, " in stream for name in APP_ASSEMBLIES),
                "Signed coordinator process did not load the original runtime and assemblies")
    return dict(cases=results, hostTraces={p.name: sha(p) for p in traces}, profileSha256=sha(yaml))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compiler", type=Path, required=True, help="original Cargo JSON stream for the example")
    parser.add_argument("--sdk", type=Path, required=True, help="native .NET SDK 10.0.401 root")
    parser.add_argument("--inputs", type=Path, default=ROOT / "artifacts/rust")
    parser.add_argument("--output", type=Path, required=True, help="new evidence directory")
    args = parser.parse_args()
    output = args.output.resolve()
    output.mkdir(mode=0o700, parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory(prefix="ifw-lease-") as directory:
        work = Path(directory)
        home = work / "home"
        home.mkdir(mode=0o700)
        (home / "synthetic-only").write_text("private test\n")
        env = dict(PATH="/usr/bin", HOME=str(home), LANG="C.UTF-8", DOTNET_EnableDiagnostics="0",
                   DOTNET_MULTILEVEL_LOOKUP="0", XDG_DATA_HOME=str(home / "data"))
        package, receipt = extract(args.inputs.resolve(), work, output, env, ASSEMBLIES)
        probe = cargo_subject(args.compiler, receipt["arch"])
        signed = observer_command(args.sdk.resolve(), package, output, env, HERE / "Coordinator.cs", ASSEMBLIES) + ["observe"]
        observed = compare(work, output, env, signed, probe, package)
        sources = [Path(__file__).resolve(), HERE / "Coordinator.cs", Path(signed_linux.__file__), LAUNCH, LAUNCH.parent.parent / "release.json",
                   ROOT / "rust/apps/immich-folder-watch/examples/linux_legacy_endpoint.rs",
                   *(ROOT / "rust/apps/immich-folder-watch/src" / name
                     for name in ("lib.rs", "linux_legacy.rs", "linux_launch_path.rs"))]
        result = dict(signed=receipt, comparison=observed, rustExample=sha(probe),
                      cargoCompiler=sha(args.compiler), managedObserver=sha(output / "Coordinator.dll"),
                      sources={str(p.relative_to(ROOT)): sha(p) for p in sources})
        (output / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()

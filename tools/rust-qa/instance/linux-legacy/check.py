"""Compare a native Rust product endpoint with the original signed Linux 3.0.4 coordinator.

Provide the frozen Cargo example executable and its compiler stream, the release bundle
and Pages commit metadata in the existing artifacts/rust layout, and a native .NET SDK.
The private profile and extracted OSTree repository are disposable.
"""
import argparse
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import select
import stat
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
LAUNCH = ROOT / "tools/RustCompatibilityOracle/installed/launch/run.py"
PINS = runpy.run_path(str(LAUNCH))
APP_ASSEMBLIES = ("immich-folder-watch.dll", "ImmichFolderWatch.Core.dll")
APP_FILES = (*APP_ASSEMBLIES, "libcoreclr.so", "immich-folder-watch.runtimeconfig.json",
             "immich-folder-watch.deps.json", "Microsoft.Extensions.Logging.Abstractions.dll")
ENDPOINT = "immich-folder-watch.sock"


def require(ok, why):
    if not ok:
        raise RuntimeError(why)


def sha(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def run(args, env, timeout=90):
    return subprocess.run(args, check=True, env=env, capture_output=True, text=True,
                          timeout=timeout).stdout.strip()


def extract(originals, work, output, env):
    from gi.repository import GLib
    arch = platform.machine()
    require(arch in PINS["COMMITS"], "A native x64 or ARM64 Linux host is required")
    commit = PINS["COMMITS"][arch]
    release = json.loads((LAUNCH.parent.parent / "release.json").read_bytes())
    asset = release["assets"]["linux-x64" if arch == "x86_64" else "linux-arm64"]
    bundle = originals / "legacy-installer-inputs/v3.0.4" / asset["name"]
    meta = originals / "shipping-flatpak-launch/signature" / (
        "3.0.4.commitmeta" if arch == "x86_64" else "3.0.4-arm64.commitmeta")
    key = ROOT / "packaging/flatpak/repository-signing-key.asc"
    require(bundle.stat().st_size == asset["bytes"] and sha(bundle) == asset["sha256"]
            and sha(meta) == PINS["SIGNATURES"][arch], "Unexpected release bundle or Pages signature")

    repo = work / "repo"
    ostree = ["ostree", "--repo=" + str(repo)]
    run([*ostree, "init", "--mode=archive"], env)
    run(["flatpak", "build-import-bundle", "--no-update-summary", repo, bundle], env)
    ref = f'app/{PINS["APP"]}/{arch}/master'
    obj = repo / "objects" / commit[:2] / (commit[2:] + ".commit")
    require(run([*ostree, "rev-parse", ref], env) == commit and sha(obj) == commit,
            "Imported OSTree object differs from the pinned release")
    metadata = GLib.Variant.new_from_bytes(GLib.VariantType.new("a{sv}"),
                                           GLib.Bytes.new(meta.read_bytes()), False)
    signature, = metadata.unpack()["ostree.gpgsigs"]
    sig = output / "commit.sig"
    sig.write_bytes(bytes(signature))
    keyring = work / "keyring.gpg"
    run(["gpg", "--batch", "--dearmor", "--output", keyring, key], env)
    status = run(["gpgv", "--status-fd=1", "--keyring", keyring, sig, obj], env)
    (output / "signature.log").write_text(status + "\n")
    valid = [line.split() for line in status.splitlines() if line.startswith("[GNUPG:] VALIDSIG ")]
    require(len(valid) == 1 and len(valid[0]) == 12 and valid[0][2] == valid[0][-1] == PINS["KEY"],
            "Unexpected signing key")
    run([*ostree, "fsck"], env)
    package = work / "package"
    run([*ostree, "checkout", "--user-mode", "--force-copy", "--subpath=/files/lib/immich-folder-watch",
         commit, package], env)
    PINS["native_elf_machine"](package / "libcoreclr.so", arch)
    return package, dict(release=release["tag"], arch=arch, asset=asset, commit=commit,
                         signature=sha(meta), signingKey=PINS["KEY"],
                         files={name: sha(package / name) for name in APP_FILES})


def compile_coordinator(sdk, package, output, env):
    csc = sdk / "sdk/10.0.401/Roslyn/bincore/csc.dll"
    refs = sorted((sdk / "packs/Microsoft.NETCore.App.Ref/10.0.12/ref/net10.0").glob("*.dll"))
    require(refs, "The original .NET 10 reference pack is required")
    managed = output / "Coordinator.dll"
    run([sdk / "dotnet", csc, "-nologo", "-nullable:enable", "-deterministic", "-target:exe",
         "-out:" + str(managed), *["-r:" + str(path) for path in refs],
         *["-r:" + str(package / name) for name in (*APP_ASSEMBLIES, "Microsoft.Extensions.Logging.Abstractions.dll")],
         HERE / "Coordinator.cs"], env)
    return [sdk / "dotnet", "exec", "--runtimeconfig", package / "immich-folder-watch.runtimeconfig.json",
            "--depsfile", package / "immich-folder-watch.deps.json", managed, "observe"]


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
        package, receipt = extract(args.inputs.resolve(), work, output, env)
        probe = cargo_subject(args.compiler, receipt["arch"])
        signed = compile_coordinator(args.sdk.resolve(), package, output, env)
        observed = compare(work, output, env, signed, probe, package)
        sources = [Path(__file__).resolve(), HERE / "Coordinator.cs", LAUNCH, LAUNCH.parent.parent / "release.json",
                   ROOT / "rust/apps/immich-folder-watch/examples/linux_legacy_endpoint.rs",
                   *(ROOT / "rust/apps/immich-folder-watch/src" / name
                     for name in ("lib.rs", "linux_legacy.rs", "linux_launch_path.rs"))]
        result = dict(signed=receipt, comparison=observed, rustExample=sha(probe),
                      cargoCompiler=sha(args.compiler), managedObserver=sha(output / "Coordinator.dll"),
                      sources={str(p.relative_to(ROOT)): sha(p) for p in sources})
        (output / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()

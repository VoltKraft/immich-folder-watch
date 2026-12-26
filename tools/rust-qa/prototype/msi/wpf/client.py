"""Cross-build the unsealed Windows upgrade client. Relink only trusted local captures."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
WINDOWS = HERE.parents[1] / "offline/windows"
DRIVER = WINDOWS / "gnullvm_build.sh"
PRODUCT = runpy.run_path(str(WINDOWS / "notebook_build.py"))
compiler = PRODUCT["gnullvm"]
probe = compiler.probe
check = probe.require
sha = probe.sha
HOST = "x86_64-unknown-linux-gnu"
TARGET = "x86_64-pc-windows-gnullvm"
CLIENT = "immich-folder-watch-upgrade.exe"
WORKER = compiler.BINARY["worker"]
APP = "rust/apps/immich-folder-watch"


def git(project, *args):
    return subprocess.check_output(["git", "--no-optional-locks", "--no-replace-objects", *args], cwd=project,
                                   env=dict(os.environ, GIT_ALLOW_PROTOCOL="", GIT_NO_LAZY_FETCH="1"))


def source_hashes(project, revision):
    check(re.fullmatch("[a-f0-9]{40}", revision)
          and git(project, "rev-parse", "HEAD").decode().strip() == revision
          and not git(project, "status", "--porcelain"), "Use a clean checkout of the selected product")
    paths = ["rust/Cargo.toml", "rust/Cargo.lock", "rust/toolchain-inputs.json", APP + "/Cargo.toml",
             APP + "/src/windows_inventory.rs"]
    paths += git(project, "ls-tree", "-r", "--name-only", revision, "--", APP + "/src/upgrade").decode().splitlines()
    check(APP + "/src/upgrade/main.rs" in paths, "Missing upgrade client")
    result = {}
    for name in paths:
        path = project / name
        original = git(project, "cat-file", "blob", revision + ":" + name)
        check(path.resolve() == path and path.read_bytes() == original, "Unexpected source " + name)
        result[name] = hashlib.sha256(original).hexdigest()
    return result


def selection(args):
    check(re.fullmatch("[a-f0-9]{64}", args.package_sha256) and sha(args.package) == args.package_sha256,
          "Different portable ZIP")
    records, _ = PRODUCT["product"](args.package, args.revision)
    check(sha(args.package) == args.package_sha256, "Portable ZIP changed")
    return records["worker"]


def toolchains(project, inputs):
    spec = json.loads((project / "rust/toolchain-inputs.json").read_bytes())
    original = spec["targets"][HOST]["rust"]
    directory = project / "artifacts/rust"
    archive = directory / "toolchain-inputs" / original["url"].rsplit("/", 1)[1]
    check(sha(archive) == original["sha256"] and sha(inputs / "llvm.tar.xz") == compiler.PINS["llvm"]
          and sha(inputs / "x86_64.tar.xz") == compiler.PINS["std"]["x86_64"], "Unexpected toolchain archive")
    host = directory / "toolchain/bin"
    unpacked = archive.parent / "unpacked" / archive.name.removesuffix(".tar.xz")
    for tool in ("rustc", "cargo"):
        check(sha(host / tool) == sha(unpacked / tool / "bin" / tool), "Different installed " + tool)
    subprocess.run([sys.executable, "-IB", project / "tools/rust-qa/check-toolchain.py", HOST,
                    "--rustc", host / "rustc"], cwd=project, check=True, stdout=subprocess.DEVNULL)
    return dict(toolchainSha256=compiler.PINS["llvm"], stdSha256=compiler.PINS["std"]["x86_64"],
                hostArchiveSha256=original["sha256"], rustcSha256=sha(host / "rustc"), cargoSha256=sha(host / "cargo"))


def check_units(units, worker):
    """The selected client is a different bin in the same application package."""
    original = worker["compilerUnits"]
    check(units["binary"] == CLIENT and original["binary"] == WORKER
          and units["target"] == original["target"] == TARGET, "Different Windows application target")
    name = CLIENT.removesuffix(".exe")
    rows = [u for u in units["units"] if u["targetName"] == name]
    check(len(rows) == 1 and rows[0]["package"] == original["rootPackage"] and rows[0]["kinds"] == ["bin"]
          and rows[0]["compiledFor"] == [TARGET], "Expected the upgrade client bin")
    normalized = [dict(u, targetName=WORKER.removesuffix(".exe")) if u["targetName"] == name else u
                  for u in units["units"]]
    normalized.sort(key=lambda u: (u["package"], u["targetName"], u["kinds"], u["features"], u["compiledFor"]))
    check(dict(units, binary=WORKER, units=normalized) == original, "Different Cargo dependencies or native directives")


def arguments(lines, files):
    """Keep the original worker response allowlist and substitute only the output filename."""
    out = "-out:immich_folder_watch_upgrade.exe"
    worker = "-out:immich_folder_watch_worker.exe"
    check(lines.count(out) == 1 and worker not in lines, "Expected exactly one upgrade output")
    args, _ = probe.response_args([worker if arg == out else arg for arg in lines], files, "x86_64", "worker")
    return [out if arg == worker else arg for arg in args], out[5:]


def replay(build, folder, info, worker):
    linker = build / "llvm/bin/lld"
    check(sha(linker) == probe.LLD, "Different linker")
    reviewed = worker["gnullvm"]["inputs"]
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        files = set(probe.unpack(folder / "link.tar", root))
        args, binary = arguments((root / "response.txt").read_text().splitlines(), files)
        inputs = {}
        checked = 0
        for path in sorted(files):
            name = Path(path).name
            check(name not in inputs, "Duplicate input name " + name)
            digest = sha(root / path)
            original = Path("/") / path
            if name.endswith(".a") or name in ("crt2.o", "crtbegin.o", "crtend.o"):
                check(reviewed.get(name) == digest, "Different original Windows import or CRT archive " + name)
                if name != "libwindows.0.52.0.a":
                    check(original.is_relative_to(build / "llvm") and sha(original) == digest, "Different LLVM library")
            if original.is_relative_to(build / "sysroot"):
                check(sha(original) == digest == reviewed.get(name), "Different Rust target library " + name)
            checked += probe.check_members(root / path, digest, compiler.PINS["excludedX64Objects"])
            inputs[name] = digest
        check(inputs["libmsvcrt.a"] == probe.UCRT["x86_64"] == sha(build / "llvm/x86_64-w64-mingw32/lib/libucrt.a")
              and "libmsi.a" in inputs and checked > 0, "Missing Windows Installer or UCRT inputs")
        with (root / "verbose.log").open("xb") as log:
            subprocess.run([linker, "-flavor", "link", *args], cwd=root, env={"LC_ALL": "C"},
                           stdout=log, stderr=subprocess.STDOUT, check=True)
        replay_sha = sha(root / binary)
        check(replay_sha == info["sha256"], "Different client after independent link replay")
        reads = probe.check_reads(root / "verbose.log", root, files)
        with (root / "replay.map").open() as stream:
            sizes = probe.mapped_objects(stream)
        with (folder / "link.map").open() as stream:
            expected = {key.lstrip("/"): size for key, size in probe.mapped_objects(stream).items()}
        check(sizes == expected, "Different mapped native contributions")
        objects = probe.native(root, files, reads, sizes)
        return replay_sha, dict(inputs=inputs, objects=objects, archiveEntriesChecked=checked,
                                captureSha256=sha(folder / "link.tar"), mapSha256=sha(folder / "link.map"),
                                replayMapSha256=sha(root / "replay.map"))


def examine(args, worker, tools, sources):
    build = args.work / "cross"
    folder = build / "x86_64-upgrade"
    binary = build / "target" / TARGET / "release" / CLIENT
    runpy.run_path(str(HERE.parent / "seal_client.py"))["require_unsigned_x64"](binary)
    info = probe.inspect_image(binary, 0x8664, "worker")
    imports = {key.lower(): symbols for key, symbols in info["imports"].items()}
    check({"MsiInstallProductW", "MsiSetInternalUI"} <= set(imports.get("msi.dll", []))
          and any(name.startswith("api-ms-win-crt-") for name in imports), "Expected Windows Installer and UCRT")
    stream = (folder / "cargo.jsonl").read_bytes()
    units = compiler.portable_units.from_messages(stream, TARGET, CLIENT)
    check_units(units, worker)
    program, = [r for line in stream.splitlines() if (r := json.loads(line)).get("executable")]
    check(program["executable"] == str(binary)
          and program["target"]["src_path"] == str(args.project / APP / "src/upgrade/main.rs"),
          "Unexpected upgrade client input or output")
    replay_sha, link = replay(build, folder, info, worker)
    llvm = build / "llvm/bin"
    record = dict(format="ifw-upgrade-gnullvm-v1", name=CLIENT, target=TARGET, revision=args.revision, sha256=info["sha256"],
                  replaySha256=replay_sha, packageSha256=args.package_sha256, workerSha256=worker["sha256"],
                  sourceSha256=sources, compilerUnits=units, compilerSha256=sha(folder / "cargo.jsonl"),
                  workspaceSourcesSha256=sha(args.work / "sources.json"), imports=info["imports"], link=link,
                  linkerSha256=sha(llvm / "lld"), clangSha256=sha(llvm / "x86_64-w64-mingw32-clang"),
                  arSha256=sha(llvm / "x86_64-w64-mingw32-ar"), driverSha256=sha(DRIVER), **tools)
    data = (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()
    for path in (args.work, args.project, Path.home()):
        if path != Path("/"):
            check(os.fsencode(path) not in data, "Local path in the client receipt")
    return binary, data


def run(args):
    sources = source_hashes(args.project, args.revision)
    worker = selection(args)
    tools = toolchains(args.project, args.inputs)
    build = args.action == "build"
    check(args.work.resolve() == args.work and not re.search(r"[\s,]", str(args.work) + str(args.project)),
          "Use private, space-free absolute work and project paths")
    if build:
        check(not args.output.exists() and not args.output.is_symlink(), "Use a new private destination")
        args.work.mkdir(mode=0o700, exist_ok=False)
    cross = args.work / "cross"
    with tempfile.TemporaryDirectory() as tmp:
        home = Path(tmp)
        env = dict(PATH=f"{args.project}/artifacts/rust/toolchain/bin:/usr/bin:/bin", LC_ALL="C.UTF-8",
                   HOME=tmp, CARGO_HOME=str(home / "cargo"), CARGO_NET_OFFLINE="true",
                   CARGO_TARGET_DIR=str(home / "target"), IFW_BUILD_REVISION=args.revision)
        subprocess.run([sys.executable, "-B", args.project / "tools/rust-qa/workspace_sources.py", HOST,
                        "--output", home / "sources.json"], cwd=args.project, env=env, check=True, stdout=subprocess.DEVNULL)
        if build:
            shutil.copyfile(home / "sources.json", args.work / "sources.json")
            cross.mkdir()
            subprocess.run(["bash", DRIVER, args.inputs, cross, "x64", args.project, "upgrade"],
                           cwd=args.project, env=env, check=True)
        check(sha(home / "sources.json") == sha(args.work / "sources.json"), "Different workspace sources")
    binary, data = examine(args, worker, tools, sources)
    check(source_hashes(args.project, args.revision) == sources and sha(args.package) == args.package_sha256,
          "The product changed during the client check")
    if build:
        args.output.mkdir(mode=0o700, exist_ok=False)
        shutil.copyfile(binary, args.output / CLIENT)
        (args.output / "build.json").write_bytes(data)
    check(sorted(p.name for p in args.output.iterdir()) == sorted([CLIENT, "build.json"])
          and sha(args.output / CLIENT) == sha(binary) and (args.output / "build.json").read_bytes() == data,
          "Different staged client or compiler receipt")
    print(sha(args.output / CLIENT), CLIENT)
    print(sha(args.output / "build.json"), "build.json")


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("build", "verify"))
    cli.add_argument("revision")
    for key in ("project", "inputs", "package"):
        cli.add_argument(key, type=Path)
    cli.add_argument("package_sha256")
    cli.add_argument("work", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    args.project, args.inputs, args.work = args.project.resolve(), args.inputs.resolve(), args.work.absolute()
    run(args)

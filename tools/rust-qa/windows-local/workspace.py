"""Compile Rust's Windows x64 test harnesses and execute them on the local QA guest."""

import argparse
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import re
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "tools/rust-qa"))
from windows_short_names import observations as short_name_observations
TARGET = "x86_64-pc-windows-msvc"
LLVM_TARGET = "x86_64-pc-windows-gnullvm"
LINUX_HOST = "x86_64-unknown-linux-gnu"
LOCKS = {"workspace": ROOT / "rust/Cargo.lock", "gui": ROOT / "tools/rust-qa/gui/Cargo.lock",
         "yaml": ROOT / "tools/rust-qa/yaml/Cargo.lock"}


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def test_counts(log):
    matches = re.findall(rb"^test result: (?:ok|FAILED)\. (\d+) passed; (\d+) failed; (\d+) ignored; "
                         rb"(\d+) measured; (\d+) filtered out;", log, re.M)
    if len(matches) != 1:
        return None
    return dict(zip(("passed", "failed", "ignored", "measured", "filtered"), map(int, matches[0])))


def harnesses(stream):
    found = {}
    for line in stream.splitlines():
        message = json.loads(line)
        if (message["reason"] == "compiler-artifact" and message["profile"]["test"]
                and message.get("executable")):
            # Compiler paths in the original stream use Windows syntax even during host replay.
            name = PureWindowsPath(message["executable"]).name
            if not re.fullmatch(r"[A-Za-z0-9_-]+\.exe", name) or name in found:
                raise ValueError("Ambiguous Cargo test executable")
            found[name] = {"package": message["package_id"], "target": message["target"]["name"],
                           "kind": message["target"]["kind"], "original": message["executable"]}
    if not found:
        raise ValueError("Cargo produced no workspace test harnesses")
    return found


def snapshot_executable(stream):
    programs = [m for m in map(json.loads, stream.splitlines())
                if m["reason"] == "compiler-artifact" and m.get("executable")]
    if len(programs) != 1:
        raise ValueError("Expected one native snapshot reader from the release build")
    message, = programs
    target = message["target"]
    executable = PureWindowsPath(message["executable"])
    crate = PureWindowsPath(message["manifest_path"]).parent
    if (target["kind"] != ["example"] or target["name"] != "snapshot_rows"
            or message["profile"]["test"] or message["profile"]["opt_level"] != "3"
            or executable.name != "snapshot_rows.exe" or crate.name != "ifw-persistence"
            or PureWindowsPath(target["src_path"]) != crate / "examples/snapshot_rows.rs"):
        raise ValueError("The compiler did not produce the ordinary release snapshot reader")
    return message["executable"]


def apply_program(stream):
    messages = (json.loads(line) for line in stream.splitlines())
    programs = [m for m in messages if m.get("reason") == "compiler-artifact"
                and m.get("executable") and m["target"]["name"] == "native_http"]
    if len(programs) != 1:
        raise ValueError("Expected the ordinary application TLS test executable")
    program, = programs
    package = PureWindowsPath(program["manifest_path"]).parent
    if (package.parts[-3:] != ("rust", "apps", "immich-folder-watch")
            or program["target"]["kind"] != ["test"] or not program["profile"]["test"]
            or PureWindowsPath(program["target"]["src_path"]) != package / "tests/native_http.rs"):
        raise ValueError("The TLS test must come from the application workspace member")
    return PureWindowsPath(program["executable"]).name


def apply_sources():
    peer = ROOT / "tools/rust-qa/config-validation/apply-connection"
    sources = runpy.run_path(str(peer / "build.py"))["checked_sources"]()
    for path in (peer / "build.py", peer / "check.py", peer / "windows-trust.ps1",
                 ROOT / "tools/rust-qa/realtime/verify.py"):
        sources[path.relative_to(ROOT).as_posix()] = digest(path)
    return sources


def check_gui_targets(rows):
    actual = {(row["target"], tuple(row["kind"])) for row in rows.values()}
    expected = {("native_gui_assessment", ("lib",)), ("native-gui-assessment", ("bin",))}
    tests = LOCKS["gui"].parent / "tests"
    expected.update((file.stem, ("test",)) for file in tests.glob("*.rs"))
    if not expected <= actual:
        raise ValueError(f"Missing native GUI test targets: {sorted(expected - actual)}")


def gui_test_sources():
    from gui.compiler_inputs import project_sources
    files = [*project_sources(ROOT, "windows"), *LOCKS["gui"].parent.joinpath("tests").glob("*.rs")]
    return {path.relative_to(ROOT).as_posix(): digest(path) for path in sorted(files) if path != LOCKS["gui"]}


def llvm_inputs():
    compiler = runpy.run_path(str(ROOT / "tools/rust-qa/prototype/gnullvm.py"))
    pins = compiler["PINS"]
    return dict(host=LINUX_HOST, toolchainSha256=pins["llvm"], stdSha256=pins["std"]["x86_64"],
                linkerSha256=compiler["probe"].LLD)


def workspace_target(manifest, rows):
    """An old native receipt and a cross-build have distinct paths, hosts and tool evidence."""
    target = manifest["target"]
    version = manifest.get("rustc", "").splitlines()
    if (target == TARGET and "gnullvm" not in manifest and "host: " + LINUX_HOST not in version
            and all(LLVM_TARGET not in entry["original"] for entry in rows.values())):
        return TARGET
    commit = json.loads((ROOT / "rust/toolchain-inputs.json").read_bytes())["commit"]
    if (target != LLVM_TARGET or manifest.get("suite") != "workspace" or manifest.get("gnullvm") != llvm_inputs()
            or "host: " + LINUX_HOST not in version or "commit-hash: " + commit not in version
            or not rows or any(f"/{target}/debug/" not in entry["original"] for entry in rows.values())
            or not manifest.get("snapshotReader", {}).get("original", "").endswith(
                f"/{target}/release/examples/snapshot_rows.exe")):
        raise ValueError("Unexpected Windows workspace compiler, target or output path")
    return target


def check_llvm_image(path):
    reader = runpy.run_path(str(ROOT / "tools/rust-qa/windows-imports/formats.py"))
    libraries = {dll.lower() for dll in reader["pe_imports"](path, reader["AMD64"])}
    if (not any(name.startswith("api-ms-win-crt-") for name in libraries)
            or any(name.startswith(("vcruntime", "msvcp", "msvcrt")) for name in libraries)):
        raise ValueError("Unexpected Windows workspace runtime imports")


def build_harnesses(output, suite, command, env=None, *, graph=None, directory=None, executable=None,
                    project=ROOT, renderer=None, llvm=False):
    output.mkdir(parents=True, exist_ok=False)
    originals = gui_test_sources() if suite == "gui" else None
    target = LLVM_TARGET if llvm else TARGET
    target_args = ["--target", target] if llvm else []
    if suite == "workspace":
        # The source-tree review is for the compiler host. Cargo's streams identify the cross-target.
        source_args = [LINUX_HOST] if llvm else [TARGET, "--fetch"]
        subprocess.run([sys.executable, "-B", ROOT / "tools/rust-qa/workspace_sources.py", *source_args,
                        "--output", output / "workspace-sources.json"], env=env, check=True, stdout=subprocess.DEVNULL)
    compiler = output / "compiler.jsonl"
    with compiler.open("xb") as log:
        subprocess.run([*command, *target_args, "--no-run", "--message-format=json-render-diagnostics"],
                       cwd=LOCKS[suite].parent, env=env, stdout=log, check=True)
    binaries = harnesses(compiler.read_bytes())
    if suite == "gui":
        check_gui_targets(binaries)
    for name, row in binaries.items():
        source = Path(row["original"])
        shutil.copyfile(source, output / name)
        if llvm:
            check_llvm_image(output / name)
        row["sha256"] = digest(output / name)
    receipt = {"revision": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
               "target": target, "rustc": subprocess.check_output(["rustc", "-vV"], text=True, env=env),
               "suite": suite, "lockSha256": digest(LOCKS[suite]), "compilerSha256": digest(compiler),
               "binaries": binaries}
    if suite == "workspace":
        from workspace_sources import mapping_hashes, yaml_hashes
        import workspace_http
        sources = output / "workspace-sources.json"
        review = json.loads(sources.read_bytes())
        if (review["mappingInputs"] != mapping_hashes() or review["yamlInputs"] != yaml_hashes() or review["httpInputs"] !=
                {p.relative_to(ROOT).as_posix(): digest(p) for p in workspace_http.sources()}):
            raise ValueError("The mapping, YAML or HTTP source inputs changed during compilation")
        receipt["workspaceSourcesSha256"] = digest(sources)
        receipt["applyPeer"] = {"program": apply_program(compiler.read_bytes()), "sources": apply_sources()}
        reader_stream = output / "snapshot-compiler.jsonl"
        with reader_stream.open("xb") as log:
            subprocess.run(["cargo", "build", "--frozen", "--release", *target_args, "-p", "ifw-persistence",
                            "--example", "snapshot_rows", "--message-format=json-render-diagnostics"],
                           cwd=LOCKS[suite].parent, env=env, stdout=log, check=True)
        original = snapshot_executable(reader_stream.read_bytes())
        reader = output / "snapshot_rows.exe"
        shutil.copyfile(original, reader)
        receipt["snapshotReader"] = {"original": original, "sha256": digest(reader),
                                     "compilerSha256": digest(reader_stream)}
        if llvm:
            check_llvm_image(reader)
            receipt["gnullvm"] = llvm_inputs()
            workspace_target(receipt, binaries)
    if suite == "gui":
        from gui import windows_build
        if gui_test_sources() != originals:
            raise ValueError("The GUI test sources changed during compilation")
        shutil.copyfile(graph, output / "graph.json")
        shutil.copyfile(directory.parents[2] / "registry-sources.json", output / "registry-sources.json")
        registry_sha = digest(output / "registry-sources.json")
        if registry_sha != windows_build.vendor.GUI_LOCK_RECEIPTS[receipt["lockSha256"]]:
            raise ValueError("The GUI test registry differs from the reviewed compiler source")
        if renderer:
            receipt.update(renderer)
        if "painter" in receipt:
            for name in ("cpu-graph.json", "cpu-source.zip"):
                shutil.copyfile(graph.parent / name, output / name)
        painter = windows_build.verify_painter_inputs(ROOT, receipt, output,
                                                    comparison=receipt.get("rendererProfile") == "comparison-wgpu")
        units = windows_build.compiler_units(compiler, graph.read_bytes(), project, directory, executable, painter=painter)
        receipt.update(graphSha256=digest(output / "graph.json"), testSources=originals, compilerUnits=units,
                       registryReceiptSha256=registry_sha, compilerProject=str(project),
                       compilerDirectory=str(directory), compilerExecutable=str(executable))
    (output / "build.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


def build(output):
    subprocess.run([sys.executable, ROOT / "tools/rust-qa/check-toolchain.py", TARGET], check=True)
    env = os.environ.copy()
    env.setdefault("CARGO_HOME", str(ROOT / "artifacts/rust/cargo-home"))
    build_harnesses(output, "workspace", ["cargo", "test", "--workspace", "--all-targets", "--frozen"], env)


def build_llvm(inputs, work):
    """Run only from the offline Linux branch of gnullvm_build.sh."""
    pins = llvm_inputs()
    compiler = str(work / "llvm/bin/x86_64-w64-mingw32-clang")
    if (os.environ.get("CARGO_NET_OFFLINE") != "true" or os.environ.get("CARGO_TARGET_DIR") != str(work / "target")
            or os.environ.get("CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_LINKER") != compiler
            or os.environ.get("CC_x86_64_pc_windows_gnullvm") != compiler
            or digest(inputs / "llvm.tar.xz") != pins["toolchainSha256"]
            or digest(inputs / "x86_64.tar.xz") != pins["stdSha256"]
            or digest(work / "llvm/bin/lld") != pins["linkerSha256"]):
        raise ValueError("Expected the pinned GNU LLVM workspace environment")
    subprocess.run([sys.executable, ROOT / "tools/rust-qa/check-toolchain.py", LINUX_HOST], check=True)
    subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "rust", "tools/rust-qa/yaml"], cwd=ROOT, check=True)
    build_harnesses(work / "workspace", "workspace",
                    ["cargo", "test", "--workspace", "--all-targets", "--frozen"], llvm=True)


def require_guest():
    native_architecture = runpy.run_path(str(ROOT / "tools/rust-qa/check-toolchain.py"))["native_architecture"]
    if os.environ.get("GITHUB_ACTIONS") or sys.platform != "win32" or native_architecture() != "x86_64":
        raise ValueError("Run the harnesses on the local Windows x64 VM")


def run(archive, expected, output, suite="workspace", disposable_windows_user=False):
    require_guest()
    expected = expected.removeprefix("sha256:")
    if not re.fullmatch("[0-9a-f]{64}", expected) or digest(archive) != expected:
        raise ValueError("The archive differs from the supplied digest")
    output.mkdir(parents=True, exist_ok=False)
    with TemporaryDirectory(prefix="ifw-workspace-") as tmp, ZipFile(archive) as kit:
        root = Path(tmp)
        manifest = json.loads(kit.read("build.json"))
        stream = kit.read("compiler.jsonl")
        rows = harnesses(stream)
        extra = []
        target = workspace_target(manifest, rows) if suite == "workspace" else TARGET
        if suite == "workspace":
            from workspace_sources import MANIFEST_SHA256, mapping_hashes, yaml_hashes
            import workspace_http
            source_receipt = kit.read("workspace-sources.json")
            review = json.loads(source_receipt)
            if (hashlib.sha256(source_receipt).hexdigest() != manifest["workspaceSourcesSha256"]
                    or review["lockSha256"] != digest(LOCKS[suite])
                    or review["target"] != (LINUX_HOST if target == LLVM_TARGET else TARGET)
                    or review["filteredSourceManifestSha256"] != MANIFEST_SHA256 or review["yamlInputs"] != yaml_hashes()
                    or review["mappingInputs"] != mapping_hashes()
                    or review["httpInputs"] != {p.relative_to(ROOT).as_posix(): digest(p) for p in workspace_http.sources()}):
                raise ValueError("The compiler source receipt differs from this guest checkout")
            extra.extend(["workspace-sources.json", "snapshot-compiler.jsonl", "snapshot_rows.exe"])
            reader_stream = kit.read("snapshot-compiler.jsonl")
            reader = root / "snapshot_rows.exe"
            with kit.open(reader.name) as src, reader.open("xb") as dst:
                shutil.copyfileobj(src, dst)
            if target == LLVM_TARGET:
                check_llvm_image(reader)
            if manifest["snapshotReader"] != {"original": snapshot_executable(reader_stream), "sha256": digest(reader),
                                              "compilerSha256": hashlib.sha256(reader_stream).hexdigest()}:
                raise ValueError("The archived snapshot reader differs from its release compiler receipt")
        if suite == "gui":
            from gui import windows_build
            check_gui_targets(rows)
            extra.extend(["graph.json", "registry-sources.json"])
            graph = kit.read("graph.json")
            (root / "compiler.jsonl").write_bytes(stream)
            if "painter" in manifest:
                extra.extend(["cpu-graph.json", "cpu-source.zip"])
                for name in ("cpu-graph.json", "cpu-source.zip"):
                    (root / name).write_bytes(kit.read(name))
            (root / "graph.json").write_bytes(graph)
            painter = windows_build.verify_painter_inputs(ROOT, manifest, root)
            units = windows_build.compiler_units(root / "compiler.jsonl", graph, PureWindowsPath(manifest["compilerProject"]),
                                                PureWindowsPath(manifest["compilerDirectory"]),
                                                PureWindowsPath(manifest["compilerExecutable"]), painter=painter)
            reviewed = json.loads((ROOT / "rust/audit/gui-profile.json").read_bytes())
            if (hashlib.sha256(graph).hexdigest() != manifest["graphSha256"]
                    or manifest["graphSha256"] != reviewed["targetReportSha256"][TARGET]
                    or units != manifest["compilerUnits"]
                    or hashlib.sha256(kit.read("registry-sources.json")).hexdigest() != manifest["registryReceiptSha256"]
                    or manifest["registryReceiptSha256"] != windows_build.vendor.GUI_LOCK_RECEIPTS[reviewed["lockSha256"]]
                    or manifest["testSources"] != gui_test_sources()):
                raise ValueError("The GUI graph or native test sources differ from the compiler inputs")
        checkout = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        if (manifest["target"] != target or not re.fullmatch("[0-9a-f]{40}", manifest["revision"])
                or manifest["revision"] != checkout
                or hashlib.sha256(stream).hexdigest() != manifest["compilerSha256"]
                or manifest.get("suite", "workspace") != suite or manifest["lockSha256"] != digest(LOCKS[suite])
                or set(rows) != set(manifest["binaries"])
                or sorted(kit.namelist()) != sorted(["build.json", "compiler.jsonl", *extra, *rows])):
            raise ValueError("The archive does not match the original native compiler receipt")
        for name, row in rows.items():
            entry = manifest["binaries"][name]
            if row != {k: v for k, v in entry.items() if k != "sha256"}:
                raise ValueError("The test target differs from Cargo's output")
            with kit.open(name) as src, (root / name).open("xb") as dst:
                shutil.copyfileobj(src, dst)
            if digest(root / name) != entry["sha256"]:
                raise ValueError("The archived test binary does not match its receipt")
            if target == LLVM_TARGET:
                check_llvm_image(root / name)
        peer_program = None
        if suite == "workspace" and ("applyPeer" in manifest or any(row["target"] == "native_http" for row in rows.values())):
            program = apply_program(stream)
            if manifest.get("applyPeer") != {"program": program, "sources": apply_sources()}:
                raise ValueError("Application TLS sources differ from the native compiler checkout")
            peer_program = program, manifest["binaries"][program]["sha256"]
        result = exercise(root, output, rows, suite=suite, revision=manifest["revision"], expected=expected,
                          target=target, project=ROOT, peer_program=peer_program,
                          disposable_windows_user=disposable_windows_user)
        (output / "result.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return 0 if result["passed"] else 1


def exercise(root, output, rows, *, suite, revision, expected, target, project, peer_program,
             disposable_windows_user):
    """Run verified harnesses in the local VM. Each archive format has its own admission checks."""
    require_guest()
    env = dict(os.environ, TEMP=str(root), TMP=str(root))
    if suite == "workspace":
        env["IFW_RUST_REQUIRE_WINDOWS_SHORT_NAME"] = "1"
    results = {}
    short_names = []
    for name in rows:
        log = output / (name + ".log")
        handles = suite == "workspace" and rows[name]["target"] == "handles" and rows[name]["kind"] == ["test"]
        with log.open("xb") as test_log:
            try:
                rc = subprocess.run([root / name, *(["--show-output"] if handles else [])], cwd=root, env=env, stdout=test_log,
                                    stderr=subprocess.STDOUT, timeout=300).returncode
            except subprocess.TimeoutExpired:
                rc = 124
        results[name] = {"exit": rc, "logSha256": digest(log), "counts": test_counts(log.read_bytes())}
        if handles:
            short_names.append(short_name_observations(log.read_text(encoding="utf-8", errors="replace")))
    passed = (all(row["exit"] == 0 and row["counts"] is not None and row["counts"]["failed"] == 0
                  for row in results.values())
              and any(row["counts"]["passed"] for row in results.values()))
    result = {"revision": revision, "archiveSha256": expected, "target": target, "suite": suite,
              "platform": platform.platform(), "host": "local-vm", "passed": passed, "tests": results}
    if suite == "workspace":
        if len(short_names) != 1:
            raise ValueError("Expected one native safe-fs handles test executable")
        result["windowsDistinctShortName"] = short_names[0]
        passed = passed and short_names[0]["verified"]
        report = output / "product-snapshot.json"
        log = output / "product-snapshot.log"
        with log.open("xb") as snapshot_log:
            try:
                rc = subprocess.run([sys.executable, "-B", project / "tools/rust-qa/storage/product_snapshot.py",
                                     "--reader", root / "snapshot_rows.exe", "--output", report], env=env, stdout=snapshot_log,
                                    stderr=subprocess.STDOUT, timeout=300).returncode
            except subprocess.TimeoutExpired:
                rc = 124
        result["productSnapshot"] = {"exit": rc, "logSha256": digest(log)}
        if rc == 0:
            result["productSnapshot"]["reportSha256"] = digest(report)
        passed = passed and rc == 0
        if peer_program:
            program, program_sha256 = peer_program
            trials = [("applyHttpUntrusted", "apply-http-untrusted", "--system-untrusted")]
            if disposable_windows_user:
                trials.append(("applyHttp", "apply-http", "--disposable-windows-user"))
            else:
                result["applyHttp"] = "Deferred until the disposable Windows user can confirm trust."
            peer = project / "tools/rust-qa/config-validation/apply-connection/check.py"
            for key, name, mode in trials:
                report_dir = output / name
                log_path = output / (name + ".log")
                with log_path.open("xb") as log:
                    rc = subprocess.run([sys.executable, "-B", peer, "--binary", root / program,
                                         "--sha256", program_sha256,
                                         "--output", report_dir, mode], env=env, stdout=log,
                                        stderr=subprocess.STDOUT).returncode
                result[key] = {"exit": rc, "logSha256": digest(log_path)}
                if rc == 0:
                    result[key]["reportSha256"] = digest(report_dir / "result.json")
                passed = passed and rc == 0
        result["passed"] = passed
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    modes.add_parser("build").add_argument("output", type=Path)
    cross = modes.add_parser("build-llvm", help="internal mode of gnullvm_build.sh workspace")
    cross.add_argument("inputs", type=Path)
    cross.add_argument("work", type=Path)
    guest = modes.add_parser("run")
    guest.add_argument("archive", type=Path)
    guest.add_argument("sha256")
    guest.add_argument("output", type=Path)
    guest.add_argument("--suite", choices=LOCKS, default="workspace")
    guest.add_argument("--disposable-windows-user", action="store_true",
                       help="Exercise the application TLS peer with temporary trust in this disposable user profile")
    args = parser.parse_args()
    if args.mode == "build":
        build(args.output.resolve())
    elif args.mode == "build-llvm":
        build_llvm(args.inputs.resolve(), args.work.resolve())
    else:
        sys.exit(run(args.archive, args.sha256, args.output.resolve(), args.suite, args.disposable_windows_user))

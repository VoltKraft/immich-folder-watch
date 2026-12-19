"""Compile the two ordinary Windows programs from their selected native Cargo profile."""
import json
import os
from pathlib import Path, PureWindowsPath
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from source_index import ARM64, TARGET, digest, load_index, verify_files
from cargo_witness import verify_programs
from native_linux import archive_project, selection
from sources import QA, ROOT, SCOPE, read, write
from units import compiler_units

TOOLCHAIN = ROOT / "artifacts/rust/toolchain"


def originals(directory, names):
    """Provide the retained-window stager with the same authenticated registry archives."""
    cache = ROOT / "artifacts/rust/assessment-cache/registry/cache"
    approved = selection.locked(selection.HERE)
    for (name, version), sha in approved.items():
        if name not in names:
            continue
        file = f"{name}-{version}.crate"
        found = sorted(cache.glob("*/" + file))
        if found:
            if digest(found[0]) != sha:
                raise ValueError("Unexpected cached original: " + file)
            continue
        original = directory.parents[1] / "cache/reviewed" / file
        if digest(original) != sha:
            raise ValueError("Unexpected registry original: " + file)
        dest = cache / "ordinary-combined" / file
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, dest)


def prepare(work, output, baseline, supplied, fetch, target):
    index = load_index(target)
    selected = output / "selection"
    selected.mkdir()
    env = runpy.run_path(str(selection.HERE / "run.py"))["environment"](work, TOOLCHAIN)
    env["CARGO_BUILD_JOBS"] = "2"
    cargo = subprocess.check_output(["cargo", "-Vv"], env=env, text=True).splitlines()
    if "commit-hash: 3acc79c0c841844675bc53a605922dbfc441e750" not in cargo:
        raise ValueError("Use the selected Cargo compiler")
    selection.source_profile.prepare(fetch=fetch)
    runpy.run_path(str(QA / "verify-gui-inputs.py"))["verify"]()
    if supplied:
        directory = supplied.resolve(strict=True)
    else:
        pool = selection.catalog()
        pool[selection.HYPER_KEY] = selection.hyper_util_source.ARCHIVE_SHA
        directory, _ = selection.prepare_registry(work, [p / "registry" for p in selection.local_caches()],
                                                   fetch, pool, jobs=2)
    review = selection.select_inputs(baseline, directory)
    # The x64 painter reads its reduced egui-wgpu archive directly from the verified registry.
    originals(directory, ("eframe", "winit"))
    if target == TARGET:
        # The x64 CPU renderer has three additional archives outside the baseline registry lock.
        sys.path.insert(0, str(selection.windows_painter.SPIKE))
        import cpu_build
        cpu_build.upstream.prepare(cpu_build.CACHE, fetch=fetch)
    selection.vendor.configure_cargo_home(Path(env["CARGO_HOME"]), directory)
    project = work / "project"
    gui, libraries, records, rights = selection.editor_stage(project, target, directory, env, selected)
    combined = selection.prepare(project, libraries)
    sources = selection.project_hashes(project, gui, combined, "windows")
    write(selected / "project-sources.json", sources)
    lock = selection.save_lock(combined, selected, env)
    selection.verify_lock(combined, gui, libraries)
    selection.verify_paths(combined, gui, libraries, directory, env)
    old = selection.checked_baseline(baseline, review, target, env)
    editor = selection.graph(gui, target, env)
    resolution = selection.graph(combined, target, env)
    changes = selection.compare(old, editor, resolution)
    policy = read(selection.POLICY)["targets"][target]
    if (selection.graphs.fingerprint(resolution) != policy["resolutionSha256"]
            or selection.graphs.fingerprint(editor) != policy["editorResolutionSha256"]):
        raise ValueError("The resolved ordinary Windows profile changed")
    write(selected / (target + ".json"), {"resolution": resolution, "featureChanges": changes})
    selection.notices.write_archive(selected / "additional-notices.zip", rights)
    write(selected / "integrated-sources.json", records)
    verify_files(selected, index, target)
    archive_project(output, project, sources, lock)
    fonts = project / "rust/assets/fonts"
    fonts.mkdir(parents=True)
    for pin in read(ROOT / "rust/audit/gui-inputs.json")["files"]:
        relative = Path(pin["path"])
        if relative.suffix == ".ttf":
            copied = Path(shutil.copyfile(ROOT / "rust" / relative, fonts / relative.name))
            if digest(copied) != pin["sha256"]:
                raise ValueError("Staged font differs from the GUI input review: " + relative.name)
    env.update(IFW_QA_FONT_DIR=str(fonts), IFW_QA_FALLBACK_DIR=str(selection.source_profile.FONTS),
               LIBSQLITE3_FLAGS=read(QA / "storage/inputs.json")["sqlite"]["flags"],
               LIBSQLITE3_SYS_USE_PKG_CONFIG="0")
    write(output / (target + ".json"), {"features": resolution["features"]})
    return combined, env


def verify_unit_sources(stream, packages):
    for line in stream:
        if not line.startswith("{"):
            continue
        row = json.loads(line)
        if row["reason"] != "compiler-artifact":
            continue
        target = row["target"]
        identity = (target["name"], tuple(target["kind"]), PureWindowsPath(target["src_path"]))
        package = packages.get(row["package_id"])
        if package is None or PureWindowsPath(row["manifest_path"]) != package[0] or identity not in package[1]:
            raise ValueError("Cargo compiled a different manifest or crate root: " + target["name"])


def compile_native(combined, env, output, native_target):
    project, gui = combined.parents[2], combined.parent / "gui"
    build = project.parent / "build"
    metadata = json.loads(subprocess.check_output(["cargo", "metadata", "--frozen", "--format-version", "1"],
                                                 cwd=combined, env=env))
    packages = {p["id"]: (PureWindowsPath(p["manifest_path"]),
                          {(t["name"], tuple(t["kind"]), PureWindowsPath(t["src_path"])) for t in p["targets"]})
                for p in metadata["packages"]}
    with (output / "build.log").open("xb") as log:
        subprocess.run(["cargo", "build", "--frozen", "--target", native_target, "--target-dir", str(build),
                        "--release", "--jobs", "2",
                        "--message-format=json-render-diagnostics", "-p", "ifw-combined-assessment",
                        "-p", "native-gui-assessment"], cwd=combined, env=env, stdout=log, stderr=subprocess.STDOUT,
                       check=True)
    selected = output / "selection"
    if native_target == TARGET:
        selection.windows_painter.verify_stage(project, selected / "cpu-source.zip")
    else:
        selection.windows_arm64.verify(ROOT, selected / selection.windows_arm64.ARCHIVE, project=project)
    selection.hyper_util_source.verify(selection.hyper_util_source.ARCHIVE,
                                       project / selection.HYPER_ROOT.relative_to(ROOT))
    if (selection.project_hashes(project, gui, combined, "windows") != read(selected / "project-sources.json")
            or digest(combined / "Cargo.lock") != digest(selected / "Cargo.lock")):
        raise ValueError("The compiled first-party sources or combined lock changed during the build")
    units = compiler_units(output, native_target)
    with (output / "build.log").open(encoding="utf-8", errors="replace") as log:
        verify_unit_sources(log, packages)
        log.seek(0)
        programs = verify_programs(log, PureWindowsPath(combined.parents[2]), PureWindowsPath(build), native_target)
    pe_machine = runpy.run_path(str(QA / "windows-performance/build.py"))["pe_machine"]
    dumpbin = shutil.which("dumpbin.exe", path=env["PATH"])
    if not dumpbin:
        raise ValueError("The native MSVC dumpbin observer is required")
    (output / "bin").mkdir()
    (output / "imports").mkdir()
    images = {}
    for name, program in programs.items():
        relative = "bin/" + name + ".exe"
        binary = output / relative
        shutil.copyfile(program["executable"], binary)
        machine = pe_machine(binary)
        if machine != {TARGET: 0x8664, ARM64: 0xaa64}[native_target]:
            raise ValueError("Unexpected PE architecture: " + name)
        imports = output / "imports" / (name + ".txt")
        with imports.open("xb") as log:
            subprocess.run([dumpbin, "/nologo", "/dependents", str(binary)], stdout=log, check=True, env=env)
        lines = {line.strip().lower() for line in imports.read_bytes().splitlines()}
        if b"kernel32.dll" not in lines:
            raise ValueError("The MSVC observer did not return Windows PE dependencies: " + name)
        images[name] = dict(path=relative, machine=machine, sha256=digest(binary), importsSha256=digest(imports))
    return {"compiler": units, "programs": programs, "images": images}


def add_arguments(parser):
    parser.add_argument("--baseline", type=Path, required=True, help="original completed combined baseline directory")
    parser.add_argument("--vendor", type=Path, help="reuse a prepared reviewed combined registry directory")
    parser.add_argument("--fetch", action="store_true", help="acquire missing checksum-pinned inputs before Cargo")
    parser.add_argument("--output", type=Path, required=True, help="new combined-profile evidence directory")


def build(args, target):
    output = args.output.resolve()
    if not output.is_relative_to(SCOPE) or output == SCOPE or output.is_relative_to(args.baseline.resolve()):
        raise ValueError("Select a fresh ordinary output under artifacts/rust/combined-profile outside the baseline")
    arch = {TARGET: "x64", ARM64: "arm64"}[target]
    if os.name != "nt" or os.environ.get("VSCMD_ARG_TGT_ARCH", "").lower() != arch:
        raise ValueError(f"Enter the native {arch} Visual Studio developer environment first")
    compiler = subprocess.check_output([sys.executable, str(QA / "check-toolchain.py"), target, "--rustc",
                                        str(TOOLCHAIN / "bin/rustc.exe")], text=True).splitlines()
    rev = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    index = load_index(target)
    output.mkdir(parents=True, exist_ok=False)
    record = dict(format="ifw-ordinary-windows-compiler-v1", passed=False, revision=rev, target=target,
                  run=os.environ.get("GITHUB_RUN_ID"), attempt=os.environ.get("GITHUB_RUN_ATTEMPT"),
                  rustc=compiler, selection=index["selection"], selectionSource=index["selectionSource"],
                  selectionReceiptSha256=index["selectionReceiptSha256"])
    try:
        with TemporaryDirectory(prefix="ifw-dual-") as temp:
            combined, env = prepare(Path(temp).resolve(strict=True), output, args.baseline.resolve(), args.vendor, args.fetch, target)
            record.update(compile_native(combined, env, output, target))
        record["passed"] = True
    finally:
        record["outputs"] = {p.relative_to(output).as_posix(): digest(p) for p in sorted(output.rglob("*")) if p.is_file()}
        write(output / "compiler.json", record)

    return record

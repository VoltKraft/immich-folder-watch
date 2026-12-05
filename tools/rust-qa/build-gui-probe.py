"""Verify the target graph and build the GUI fixture with the pinned native compiler."""

import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile

QA = Path(__file__).resolve().parent
sys.path.insert(0, str(QA))
from gui import source_profile

ROOT = QA.parents[1]
ARTIFACTS = ROOT / "artifacts/rust"
MANIFEST = QA / "gui/Cargo.toml"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target")
    parser.add_argument("--offline", action="store_true", help="use pre-fetched locked registry archives")
    parser.add_argument("--jobs", type=int, choices=range(1, 9), help="limit parallel Cargo build jobs")
    parser.add_argument("--local-x64-inputs", type=Path, metavar="DIRECTORY",
                        help="compile the ordinary x64 GUI and its native test executables for the local VM")
    parser.add_argument("--comparison-wgpu", action="store_true",
                        help="compile the explicit unmodified WGPU control for a native Windows lifetime comparison")
    args = parser.parse_args()
    if args.comparison_wgpu and (os.name != "nt" or args.target not in ("x86_64-pc-windows-msvc", "aarch64-pc-windows-msvc")):
        parser.error("--comparison-wgpu requires a native Windows comparison compiler")
    if args.comparison_wgpu and not args.offline and os.getenv("GITHUB_REF") != "refs/heads/rewrite/rust":
        parser.error("Select the rewrite branch compiler or use --offline for the WGPU comparison")
    if args.local_x64_inputs and (os.name != "nt" or args.target != "x86_64-pc-windows-msvc"):
        parser.error("--local-x64-inputs requires the native Windows x64 compiler")
    output = ARTIFACTS / "gui-native" / args.target
    if os.name == "nt":
        output.mkdir(parents=True, exist_ok=True)
        return build_gui(args, output)
    from gui import publication

    with publication.writer(output), tempfile.TemporaryDirectory(prefix="gui-probe-", dir=output) as temporary:
        staging = Path(temporary)
        build_gui(args, staging)
        publication.publish(output, staging, publication.NATIVE_FILES)


def build_gui(args, output):
    if os.name == "nt":
        # Keep the registry and MSVC output paths short on the native builders.
        with tempfile.TemporaryDirectory(prefix="ifwg-") as private:
            return compile_gui(args, output, Path(private))
    return compile_gui(args, output)


def compile_gui(args, output, private=None):
    cargo_home = ARTIFACTS / "assessment-cache"
    build = ARTIFACTS / "gui-build"
    profile = source_profile.prepare(fetch=not args.offline, registry=cargo_home / "registry")
    env = {**os.environ, "CARGO_HOME": str(cargo_home), "CARGO_TARGET_DIR": str(build),
           "IFW_QA_FONT_DIR": str(ROOT / "rust/assets/fonts"), "IFW_QA_FALLBACK_DIR": str(source_profile.FONTS)}
    if args.jobs:
        env["CARGO_BUILD_JOBS"] = str(args.jobs)
    subprocess.run([sys.executable, str(QA / "check-toolchain.py"), args.target], check=True)
    subprocess.run([sys.executable, str(QA / "verify-gui-inputs.py")], check=True)
    if not args.local_x64_inputs:
        subprocess.run(["cargo", "fmt", "--manifest-path", str(MANIFEST), "--", "--check"], env=env, check=True)
    if not args.offline:
        source_profile.fetch_replay_registry(env)
        subprocess.run(["cargo", "fetch", "--locked", "--manifest-path", str(MANIFEST)], env=env, check=True)
    source_profile.validate()
    compiler_evidence = {}
    if private is not None:
        from gui import windows_build
        from gui.compiler_inputs import project_sources
        directory, env = windows_build.prepare(private, env, MANIFEST)
        source_paths = project_sources(ROOT, "windows")
        compiler_sources = {p.relative_to(ROOT).as_posix(): source_profile.sha(p) for p in source_paths}
        lock_hash, graph_hash = source_profile.verify_native_graph(args.target, env, output / "graph.json",
                                                                  directory_source=directory)
        project, manifest, painter = ROOT, MANIFEST, None
        renderer = {}
        retained = False
        if args.comparison_wgpu:
            renderer["rendererProfile"] = "comparison-wgpu"
        elif args.target == "aarch64-pc-windows-msvc":
            from gui import windows_arm64
            project = private / "project"
            gui = windows_arm64.stage(project, directory, env)
            manifest = gui / "Cargo.toml"
            shutil.copyfile(private / windows_arm64.ARCHIVE, output / windows_arm64.ARCHIVE)
            retained = True
            renderer = {"rendererProfile": windows_arm64.PROFILE, "windowLifetime": "retained",
                        "retained": windows_arm64.verify(ROOT, output / windows_arm64.ARCHIVE)}
        elif args.target == "x86_64-pc-windows-msvc":
            from gui import windows_painter
            from gui.windows_painter_audit import write_graph
            project = private / "project"
            gui = windows_painter.stage(project, directory, fetch=not args.offline, env=env)
            manifest = gui / "Cargo.toml"
            shutil.copyfile(private / "cpu-source.zip", output / "cpu-source.zip")
            painter = write_graph(gui, env, output / "graph.json", output / "cpu-source.zip", output / "cpu-graph.json")
            renderer = {"rendererProfile": "ordinary-x64-warp", "painter": windows_painter.receipt(output)}
        if not args.local_x64_inputs:
            subprocess.run(["cargo", "clippy", "--manifest-path", str(manifest), "--frozen",
                            "--all-targets", "--", "-D", "warnings"], env=env, check=True)
        with (output / "compiler.jsonl").open("wb") as stream:
            subprocess.run(["cargo", "build", "--manifest-path", str(manifest), "--release", "--frozen",
                            "--message-format=json-render-diagnostics"], stdout=stream, env=env, check=True)
        binary = Path(env["CARGO_TARGET_DIR"]) / "release/native-gui-assessment.exe"
        compiler_evidence = {**windows_build.release_evidence(output, project, directory, binary, lock_hash, painter=painter, retained=retained), **renderer}
        release_sha = source_profile.sha(binary)
        tests = ["cargo", "test", "--manifest-path", str(manifest), "--release", "--frozen",
                 "--lib", "--bin", "native-gui-assessment"]
    else:
        builder = [sys.executable, str(QA / "gui/build.py"), "--registry", str(cargo_home / "registry")]
        if args.jobs:
            builder += ["--jobs", str(args.jobs)]
        subprocess.run([*builder, "--clippy"], env=env, check=True)
        selected = output / "release-generation.txt"
        subprocess.run([*builder, "--generation-file", str(selected)], env=env, check=True)
        generation = Path(selected.read_text(encoding="utf-8").strip())
        binary = generation / "release/native-gui-assessment"
        inputs = json.loads(binary.with_suffix(".inputs.json").read_bytes())
        compiler_sources = dict(inputs["sources"])
        if compiler_sources.pop("tools/rust-qa/gui/Cargo.lock") != source_profile.sha(MANIFEST.with_name("Cargo.lock")):
            raise ValueError("The archived GUI compiler inputs differ from the selected lock")
        shutil.copyfile(generation / "gui-graph.json", output / "graph.json")
        shutil.copyfile(generation / "gui-compiler.jsonl", output / "compiler.jsonl")
        shutil.copyfile(generation / "gui-registry-sources.json", output / "registry-sources.json")
        lock_hash = source_profile.sha(MANIFEST.with_name("Cargo.lock"))
        graph_hash = source_profile.sha(output / "graph.json")
        if (inputs["graphSha256"] != graph_hash or inputs["binary_sha256"] != source_profile.sha(binary)
                or inputs["compilerStreamSha256"] != source_profile.sha(output / "compiler.jsonl")
                or inputs["registryReceiptSha256"] != source_profile.sha(output / "registry-sources.json")):
            raise ValueError("The Linux GUI and its compiler inputs differ from the build receipt")
        compiler_evidence = {key: inputs[key] for key in
                             ("compilerStreamSha256", "compilerUnits", "registryReceiptSha256", "compilerDrivers")}
        compiler_evidence["releaseGeneration"] = generation.name
        tests = [*builder, "--test"]
    if args.local_x64_inputs:
        kit = args.local_x64_inputs.resolve()
        kit.mkdir(parents=True, exist_ok=False)
        test_inputs = kit / "tests"
        pack = runpy.run_path(str(QA / "windows-local/workspace.py"))["build_harnesses"]
        pack(test_inputs, "gui", ["cargo", "test", "--manifest-path", str(manifest), "--release", "--all-targets", "--frozen"],
             env, graph=output / "graph.json", directory=directory, executable=binary, project=project,
             renderer=renderer)
        test_evidence = {"testHarnessReceiptSha256": source_profile.sha(test_inputs / "build.json")}
    else:
        test_log = output / "gui-unit-tests.log"
        with test_log.open("wb") as log:
            outcome = subprocess.run(tests, env=env, stdout=log, stderr=subprocess.STDOUT)
        if outcome.returncode:
            print(test_log.read_text(encoding="utf-8", errors="replace")[-8000:], file=sys.stderr)
            outcome.check_returncode()
        test_evidence = {"unitTestLogSha256": source_profile.sha(test_log)}
    if private is not None:
        if retained:
            windows_arm64.verify(ROOT, output / windows_arm64.ARCHIVE, project=project)
        if painter is not None:
            windows_painter.verify_application(ROOT, output / "cpu-source.zip")
            windows_painter.verify_stage(project, output / "cpu-source.zip")
        if any(source_profile.sha(ROOT / path) != digest for path, digest in compiler_sources.items()):
            raise ValueError("The Windows GUI sources changed during compilation")
        if compiler_sources.pop("tools/rust-qa/gui/Cargo.lock") != lock_hash:
            raise ValueError("The audited Windows GUI lock differs from the compiler input")
        if source_profile.sha(binary) != release_sha:
            raise ValueError("The GUI test build changed the original Windows release image")
        published = build / "release" / binary.name
        published.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=published.parent) as scratch:
            ready = Path(scratch) / binary.name
            shutil.copyfile(binary, ready)
            ready.replace(published)
    record = {"source": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
              "target": args.target, "graphSha256": graph_hash, "lockSha256": lock_hash,
              **test_evidence, **compiler_evidence,
              "binarySha256": source_profile.sha(binary),
              "sourceTrees": profile["trees"], "fallbackFonts": profile["fonts"],
              "textNotices": profile["noticeFiles"], "sourceProfileSha256": source_profile.sha(source_profile.REVIEW),
              "sourceReconstructionSha256": source_profile.sha(Path(source_profile.__file__)),
              "compilerSources": compiler_sources}
    (output / "build.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    if args.local_x64_inputs:
        desktop = kit / "desktop"
        desktop.mkdir()
        shutil.copyfile(binary, desktop / binary.name)
        for name in ("graph.json", "build.json", *windows_build.release_compiler_files(compiler_sources, painter=painter is not None)):
            shutil.copyfile(output / name, desktop / name)
    print(f"{args.target} built {record['binarySha256']}")


if __name__ == "__main__":
    main()

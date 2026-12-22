"""Build the assessment offline and retain its exact native source and input binding."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile

import source_profile
import publication
from compiler_inputs import linux_project_sources, verify_gui_units
from startup import vendor


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUTPUT = ROOT / "artifacts/rust"


def sha(path):
    with path.open("rb") as data:
        return hashlib.file_digest(data, "sha256").hexdigest()


def source_digests(paths):
    return {path.relative_to(ROOT).as_posix(): sha(path) for path in paths}


def main(args):
    build = args.output.resolve()
    if build == OUTPUT or not build.is_relative_to(OUTPUT.resolve()):
        raise ValueError("Use a build directory below artifacts/rust")
    with publication.writer(build):
        with tempfile.TemporaryDirectory(prefix="gui-inputs-", dir=build) as staging:
            return compile_gui(args, build, Path(staging))


def compile_gui(args, build, staging):
    toolchain = args.toolchain.resolve(strict=True)
    registry = args.registry.resolve(strict=True)
    fonts = ROOT / "rust/assets/fonts"
    profile = source_profile.prepare(fetch=False, registry=registry)
    directory = vendor.compiler_directory(registry)
    subprocess.run([sys.executable, str(ROOT / "tools/rust-qa/verify-gui-inputs.py")], check=True)
    target = f"{platform.machine()}-unknown-linux-gnu"
    version = subprocess.check_output([sys.executable, str(ROOT / "tools/rust-qa/check-toolchain.py"),
                                       target, "--rustc", str(toolchain / "bin/rustc")], text=True)
    registry_receipt = directory.parents[2] / "registry-sources.json"
    registry_digest = sha(registry_receipt)
    # Cargo identifies registry crates by their published version. Separate
    # target directories keep compiled originals out of a corrected build.
    target_dir = build / "targets" / registry_digest
    target_dir.mkdir(parents=True, exist_ok=True)
    sources = linux_project_sources(ROOT)
    with tempfile.TemporaryDirectory(dir=build) as home:
        vendor.configure_cargo_home(Path(home), directory)
        audit_env = dict(os.environ, PATH=str(toolchain / "bin") + os.pathsep + os.environ["PATH"],
                         CARGO_HOME=home, CARGO_TARGET_DIR=str(build))
        graph_file = staging / "gui-graph.json"
        _, graph_sha = source_profile.verify_native_graph(target, audit_env, graph_file, directory_source=directory)
        packages = json.loads(graph_file.read_bytes())["packages"]
    command = ["bwrap", "--unshare-all", "--die-with-parent", "--new-session", "--clearenv",
               "--ro-bind", "/usr", "/usr", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
               "--dir", "/test-home", "--dir", "/cargo"]
    for name in ("bin", "lib", "lib64"):
        path = Path("/") / name
        if path.is_symlink():
            command += ["--symlink", str(path.readlink()), str(path)]
        elif path.is_dir():
            command += ["--ro-bind", str(path), str(path)]
    for path in ("/etc/alternatives", "/etc/ld.so.cache"):
        if Path(path).exists():
            command += ["--ro-bind", path, path]
    command += ["--ro-bind", str(source_profile.FONTS), "/fallback-fonts",
                    "--setenv", "IFW_QA_FALLBACK_DIR", "/fallback-fonts"]
    if HERE.parent / "yaml/Cargo.toml" in sources:
        command += ["--ro-bind", str(HERE.parent / "yaml"), "/project/tools/rust-qa/yaml"]
    command += ["--ro-bind", str(directory), "/vendor", "--ro-bind", str(toolchain), "/toolchain",
                "--ro-bind", str(ROOT / "rust"), "/project/rust", "--ro-bind", str(HERE), "/project/tools/rust-qa/gui",
                "--ro-bind", str(fonts), "/fonts", "--bind", str(target_dir), "/build",
                "--setenv", "IFW_QA_FONT_DIR", "/fonts", "--setenv", "HOME", "/test-home",
                "--setenv", "PATH", "/toolchain/bin:/usr/bin", "--setenv", "CARGO_HOME", "/cargo",
                "--setenv", "CARGO_TARGET_DIR", "/build", "--chdir", "/project/tools/rust-qa/gui"]
    cargo = ["--", "/toolchain/bin/cargo"]
    selection = ["--config", 'source.crates-io.replace-with="combined-review"',
                 "--config", 'source.combined-review.directory="/vendor"']
    if args.clippy:
        subprocess.run([*command, *cargo, "clippy", *selection, "--frozen", "--all-targets", "--jobs", str(args.jobs),
                        "--", "-D", "warnings"], check=True)
        return
    if args.test:
        # The private test bus resolves the namespace UID for D-Bus EXTERNAL authentication.
        with tempfile.TemporaryDirectory(dir=build) as temporary:
            passwd, group = Path(temporary) / "passwd", Path(temporary) / "group"
            passwd.write_text(f"qa:x:{os.getuid()}:{os.getgid()}:Synthetic GUI:/test-home:/bin/false\n")
            group.write_text(f"qa:x:{os.getgid()}:\n")
            subprocess.run([*command, "--ro-bind", str(passwd), "/etc/passwd", "--ro-bind", str(group), "/etc/group",
                            *cargo, "test", *selection, "--release", "--frozen", "--jobs", str(args.jobs)], check=True)
        return
    drivers = [Path(__file__).resolve(), HERE / "compiler_inputs.py", HERE / "publication.py", HERE / "startup/vendor.py",
               HERE / "startup/audit_profile.py", HERE / "source_profile.py",
               HERE / "flatpak-accessibility/accesskit_source.py", HERE / "flatpak-accessibility/source-review.json",
               HERE / "flatpak-accessibility/application-bus.patch",
               HERE / "flatpak-accessibility/atspi_source.py", HERE / "flatpak-accessibility/atspi-review.json",
               HERE.parent / "combined-profile/sources.py", HERE.parent / "kit_sources.py", HERE.parent / "yaml/prepare.py",
               HERE.parent / "kit-sources.json", HERE.parent / "kit_samples.py", HERE.parent / "kit-keysym.rs", HERE.parent / "prototype/offline/libc_ioctl_trial.rs",
               HERE.parent / "prototype/offline/pxfm.py",
               HERE.parent / "prototype/offline/windows/fixture_archives.py",
               HERE.parents[2] / "rust/audit/notices/pxfm-credits.txt",
               HERE.parent / "prototype/offline/vello_projection.py",
               HERE.parents[2] / "rust/audit/notices/vello-credits.txt",
               HERE.parent / "audit-graph.py", HERE.parent / "storage/evidence.py"]
    original_sources = source_digests(sources)
    original_drivers = source_digests(drivers)
    log = staging / "gui-compiler.jsonl"
    with log.open("wb") as stream:
        subprocess.run([*command, *cargo, "build", *selection, "--release", "--frozen", "--jobs", str(args.jobs),
                        "--message-format=json-render-diagnostics"], stdout=stream, check=True)
    expected = {p["name"] + " v" + p["version"]: p["featureSets"] for p in packages}
    units = verify_gui_units(log, expected)
    if source_digests(sources) != original_sources or source_digests(drivers) != original_drivers:
        raise ValueError("The native GUI sources or compiler drivers changed during compilation")
    binary = target_dir / "release/native-gui-assessment"
    record = {"rustc": version.strip(), "target": target, "command": "cargo build --release --frozen",
              "binary_sha256": sha(binary), "fonts": {p.name: sha(p) for p in sorted(fonts.glob("*.ttf"))},
              "font_notice": sha(fonts / "OFL-1.1.txt"),
              "sources": original_sources}
    record["graphSha256"] = graph_sha
    saved_receipt = staging / "gui-registry-sources.json"
    shutil.copyfile(registry_receipt, saved_receipt)
    record["registryReceiptSha256"] = sha(saved_receipt)
    expected_receipt = vendor.GUI_LOCK_RECEIPTS[original_sources["tools/rust-qa/gui/Cargo.lock"]]
    if registry_digest != record["registryReceiptSha256"] or registry_digest != expected_receipt:
        raise ValueError("The GUI directory-source receipt changed during compilation")
    record["compilerStreamSha256"] = sha(log)
    record["compilerUnits"] = units
    record["compilerDrivers"] = original_drivers
    record["fallbackFonts"] = {name: asset["sha256"] for name, asset in profile["fonts"].items()}
    record["sourceTrees"] = profile["trees"]
    record["textNotices"] = profile["noticeFiles"]
    record["sourceProfileSha256"] = source_profile.sha(source_profile.REVIEW)
    record["sourceReconstructionSha256"] = sha(Path(source_profile.__file__))
    release = staging / "release"
    release.mkdir()
    staged = release / binary.name
    shutil.copy2(binary, staged)
    inputs = staged.with_suffix(".inputs.json")
    inputs.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    generation = publication.publish(build, staging, publication.BUILD_FILES)
    print(f"{target} {record['binary_sha256']} {build / 'release' / binary.name}")
    return generation


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--toolchain", type=Path, default=OUTPUT / "toolchain")
    parser.add_argument("--output", type=Path, default=OUTPUT / "gui-build",
                        help="Build directory for this isolated comparison")
    parser.add_argument("--registry", type=Path, default=OUTPUT / "assessment-cache/registry",
                        help="An offline Cargo registry directory containing all locked crate archives")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--generation-file", type=Path, help="write the published release generation into a new file")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--clippy", action="store_true", help="Lint every native fixture target with warnings denied")
    mode.add_argument("--test", action="store_true", help="Run native GUI library and adapter checks offline")
    args = parser.parse_args()
    if args.generation_file and (args.clippy or args.test):
        parser.error("--generation-file requires a release build")
    generation = main(args)
    if args.generation_file:
        with args.generation_file.open("x", encoding="utf-8") as output:
            output.write(str(generation) + "\n")

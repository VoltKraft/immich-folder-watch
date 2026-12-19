"""Build the ordinary GUI and combined smoke executable from the same frozen Linux resolution."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import run as selection
from native import exercise, linux_namespace, linux_renderer_symbols
from sources import QA, ROOT, SCOPE, read, sha256, source_config, write
from units import compiler_units

BINARIES = ("ifw-combined-assessment", "native-gui-assessment")
COMBINED_LOCK = "tools/rust-qa/combined-profile/Cargo.lock"


def archive_project(output, project, source_hashes, lock_sha256):
    files = {**source_hashes, COMBINED_LOCK: lock_sha256}
    sources = {}
    for name, expected in files.items():
        data = (project / name).read_bytes()
        if hashlib.sha256(data).hexdigest() != expected:
            raise ValueError("Changed staged source while creating the project archive: " + name)
        sources[name] = data
    sources["LICENSE"] = (ROOT / "LICENSE").read_bytes()
    return selection.notices.write_archive(output / "project-sources.zip", sources)


def verify_programs(stream, target):
    expected = dict(zip(BINARIES, ("combined-profile", "gui"), strict=True))
    observed = {}
    for line in stream:
        if not line.startswith("{"):
            continue
        item = json.loads(line)
        if item.get("reason") != "compiler-artifact" or item["target"]["kind"] != ["bin"]:
            continue
        name = item["target"]["name"]
        if name not in expected:
            raise ValueError("Unexpected executable in the two-program Cargo build: " + name)
        base = Path("/project/tools/rust-qa") / expected[name]
        executable = f"/build/{target}/release/{name}"
        if (name in observed or item["manifest_path"] != str(base / "Cargo.toml")
                or item["target"]["src_path"] != str(base / "src/main.rs")
                or item["executable"] != executable or executable not in item["filenames"] or item["profile"]["test"]):
            raise ValueError("Unexpected manifest, crate root or native executable for " + name)
        observed[name] = {"manifest": item["manifest_path"], "source": item["target"]["src_path"], "executable": executable}
    if observed.keys() != expected.keys():
        raise ValueError("Cargo did not produce both ordinary native executable targets")
    return observed


def build(args):
    target = {"x86_64": "x86_64-unknown-linux-gnu", "aarch64": "aarch64-unknown-linux-gnu"}.get(platform.machine())
    output = args.output.resolve()
    if sys.platform != "linux" or not target or not output.is_relative_to(SCOPE) or output == SCOPE:
        raise ValueError("Select a native Linux host and a new combined-profile evidence directory")
    profile = read(selection.POLICY)["targets"][target]
    inputs = args.selection.resolve()
    receipt = inputs / "receipt.json"
    if sha256(receipt) != args.selection_sha256:
        raise ValueError("The original ordinary selection receipt has a different digest")
    origin = read(receipt)
    lock = inputs / "linux/Cargo.lock"
    snapshot = inputs / "linux/project-sources.json"
    if (origin["passed"] is not True or origin["files"]["linux/project-sources.json"] != sha256(snapshot)
            or origin["files"]["linux/Cargo.lock"] != sha256(lock)):
        raise ValueError("The ordinary resolution did not qualify these original Linux sources and lock")
    vendor, toolchain = args.vendor.resolve(strict=True), ROOT / "artifacts/rust/toolchain"
    selection.select_inputs(args.baseline.resolve(), vendor)
    runpy.run_path(str(QA / "verify-gui-inputs.py"))["verify"]()
    selection.source_profile.validate()
    if sha256(lock) != profile["lockSha256"]:
        raise ValueError("The ordinary Linux lock differs from the selected four-target resolution")
    subprocess.run([sys.executable, str(QA / "check-toolchain.py"), target, "--rustc", str(toolchain / "bin/rustc")], check=True)
    output.mkdir(parents=True, exist_ok=False)
    sqlite = read(QA / "storage/inputs.json")["sqlite"]
    fixture = output / "synthetic-root"
    fixture.mkdir()
    sample = fixture / "sample.txt"
    sample.write_bytes(b"combined fixture\n")
    stamp = 1_795_219_200_000_000_199
    os.utime(sample, ns=(stamp, stamp))
    if sample.stat().st_mtime_ns != stamp:
        raise ValueError("The synthetic file requires nanosecond timestamps")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    record = dict(revision=revision, target=target, lockSha256=sha256(lock), selectionSha256=sha256(receipt),
                  selectedSource=origin["source"], projectSourcesSha256=sha256(snapshot), passed=False)
    try:
        with TemporaryDirectory(dir=output, prefix="compile-") as scratch:
            work = Path(scratch)
            project, build_dir = work / "project", work / "target"
            build_dir.mkdir()
            gui, libraries, _, _ = selection.editor_stage(project, selection.LINUX, vendor, {}, output)
            combined = selection.prepare(project, libraries)
            shutil.copyfile(lock, combined / "Cargo.lock")
            fonts = project / "rust/assets/fonts"
            fonts.mkdir(parents=True)
            record["fonts"] = {}
            for pin in read(ROOT / "rust/audit/gui-inputs.json")["files"]:
                source = Path(pin["path"])
                if source.suffix == ".ttf":
                    copied = Path(shutil.copyfile(ROOT / "rust" / source, fonts / source.name))
                    if sha256(copied) != pin["sha256"]:
                        raise ValueError("Wrong staged font " + source.name)
                    record["fonts"][source.name] = pin["sha256"]
            source_hashes = read(snapshot)
            if (sha256(combined / "Cargo.toml") != profile["manifestSha256"]
                    or selection.project_hashes(project, gui, combined, "linux") != source_hashes):
                raise ValueError("The generated manifest or staged sources differ from the ordinary Linux selection")
            record["projectArchiveSha256"] = archive_project(output, project, source_hashes, profile["lockSha256"])
            prefix = linux_namespace(toolchain, vendor, build_dir, fixture, sqlite["flags"])
            prefix[-1:] = ["--ro-bind", str(project / "rust"), "/project/rust",
                           "--ro-bind", str(gui), "/project/tools/rust-qa/gui",
                           "--ro-bind", str(gui.parent / "yaml"), "/project/tools/rust-qa/yaml",
                           "--ro-bind", str(combined), "/project/tools/rust-qa/combined-profile",
                           "--setenv", "IFW_QA_FONT_DIR", "/project/rust/assets/fonts", "--"]
            # Check the selection from inside the compiler's actual mount namespace.
            compiler_files = {**source_hashes, COMBINED_LOCK: profile["lockSha256"]}
            checksums = "".join(f"{digest}  /project/{name}\n" for name, digest in compiler_files.items())
            subprocess.run([*prefix, "/usr/bin/sha256sum", "--check", "--strict", "--quiet", "-"],
                           input=checksums, text=True, check=True)
            cargo = [*prefix, "/toolchain/bin/cargo"]
            options = ["--frozen", "--target", target, *source_config(Path("/vendor"))]
            tree = subprocess.check_output([*cargo, "tree", *options, "--edges", "normal,build", "--prefix", "depth",
                                            "--format", "{p}|{f}"], text=True)
            resolution = selection.windows_painter_audit.parse_tree(tree.splitlines())
            if selection.graphs.fingerprint(resolution) != profile["resolutionSha256"]:
                raise ValueError("The compiler namespace resolved different packages, features or edges")
            write(output / (target + ".json"), {"features": resolution["features"]})
            (output / "cargo-tree.txt").write_text(tree, encoding="utf-8")
            with (output / "build.log").open("xb") as log:
                subprocess.run([*cargo, "build", *options, "--release", "--jobs", "1", "--message-format=json-render-diagnostics",
                                "-p", BINARIES[0], "-p", BINARIES[1]], stdout=log, stderr=subprocess.STDOUT, check=True)
            record["compiler"] = compiler_units(output, target)
            with (output / "build.log").open(encoding="utf-8", errors="replace") as stream:
                record["programs"] = verify_programs(stream, target)
            out_bin = output / "bin"
            out_bin.mkdir()
            images = {}
            for name in BINARIES:
                binary = build_dir / target / "release" / name
                copied = Path(shutil.copy2(binary, out_bin / name))
                entry = "create_native" if name == "native-gui-assessment" else "run_native"
                symbols = linux_renderer_symbols(copied, output / (name + "-renderer.txt"), os.environ, entry_name=entry)
                images[name] = dict(sha256=sha256(copied), renderer=symbols)
            record["images"] = images
            record["smoke"] = exercise(target, prefix, [f"/build/{target}/release/{BINARIES[0]}", "/fixture"],
                                       fixture, os.environ, output, sqlite)
        record["passed"] = True
    finally:
        record["outputs"] = {p.name: sha256(p) for p in sorted(output.iterdir()) if p.is_file()}
        write(output / "native.json", record)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("baseline", "selection", "vendor", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--selection-sha256", required=True, help="SHA-256 of the original ordinary receipt.json")
    build(parser.parse_args())

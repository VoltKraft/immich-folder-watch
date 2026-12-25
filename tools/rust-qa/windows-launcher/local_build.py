"""Stage native Windows GUI pairs for the local x64 Explorer and hosted ARM64 display trials."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
QA, ROOT = HERE.parent, HERE.parents[2]
ART = ROOT / "artifacts/rust"
TARGET = "x86_64-pc-windows-msvc"


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inventory_sources(directory, target):
    archive = ART / "yaml-assessment/runs" / target / "filtered-sources.tar"
    subprocess.run([sys.executable, "-B", str(QA / "yaml/restore.py"),
                    "--vendor", str(directory / "vendor-inputs"), "--archive", str(archive)], check=True)


def hosted_revision():
    if (os.name != "nt" or os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted"
            or os.environ.get("GITHUB_REPOSITORY") != "VoltKraft/immich-folder-watch"
            or os.environ.get("GITHUB_REF") != "refs/heads/rewrite/rust"):
        raise ValueError("Use the branch-bound native Windows compiler")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if revision != os.environ.get("GITHUB_SHA"):
        raise ValueError("The compiler revision differs from the workflow revision")
    return revision


def canonical_arm64_profile(receipt, folder):
    if str(QA) not in sys.path:
        sys.path.insert(0, str(QA))
    from gui import windows_build
    target = "aarch64-pc-windows-msvc"
    windows_build.verify_release_sources(ROOT, receipt, folder, target, windows_build.release_sources(ROOT))
    profile = receipt.get("rendererProfile")
    if profile is None and "windowLifetime" not in receipt and "retained" not in receipt:
        return {}  # Historical teardown build accepted by the source verifier for its original revision.
    from gui import windows_arm64
    if (profile != windows_arm64.PROFILE or receipt.get("windowLifetime") != "retained"
            or not receipt.get("retained") or "painter" in receipt):
        raise ValueError("The ordinary ARM64 renderer and retained-window compiler receipt do not agree")
    return dict(rendererProfile=profile, windowLifetime="retained", retained=receipt["retained"])


def ordinary_archive(canonical, exe, target, revision):
    if target != "aarch64-pc-windows-msvc":
        return {}
    ordinary = json.loads((canonical / "build.json").read_bytes())
    if ordinary["source"] != revision or ordinary["binarySha256"] != sha(exe):
        raise ValueError("The ARM64 canonical compiler receipt, revision and GUI image differ")
    profile = canonical_arm64_profile(ordinary, canonical)
    if not profile:
        return {}
    archive = canonical / "arm64-source.zip"
    if sha(archive) != profile["retained"]["sourceArchiveSha256"]:
        raise ValueError("The ordinary ARM64 source archive differs from its native compiler receipt")
    return {"canonical/arm64-source.zip": archive}


def stage_built_pair(out, target, revision):
    canonical = ART / "gui-native" / target
    cold = ART / "gui-build/release/native-gui-assessment.exe"
    warm = ART / "windows-warm-window" / target
    gui = warm / "build/release/native-gui-assessment.exe"
    retained = json.loads((warm / "build.json").read_bytes())
    machine = runpy.run_path(str(QA / "windows-performance/build.py"))["pe_machine"]
    with TemporaryDirectory(prefix="ifw-tray-build-") as name:
        directory = Path(name)
        inventory_sources(directory, target)
        worker_build = runpy.run_path(str(QA / "windows-inventory/subject.py"))
        subject, _, inventory = worker_build["build_subject"](directory, out, gui, target, machine, compile_only=True)
        shutil.copyfile(subject.with_name("ifw-performance-worker.exe"), out / "ifw-performance-worker.exe")
    files = {"canonical/native-gui-assessment.exe": cold, "canonical/build.json": canonical / "build.json",
             "canonical/graph.json": canonical / "graph.json", "native-gui-assessment.exe": gui,
             "canonical/compiler.jsonl": canonical / "compiler.jsonl",
             "canonical/registry-sources.json": canonical / "registry-sources.json",
             "retained/build.json": warm / "build.json", "retained/compiler.jsonl": warm / "compiler.jsonl",
             "retained/eframe-source.zip": warm / "eframe-source.zip"}
    files.update(ordinary_archive(canonical, cold, target, revision))
    project = warm / "project/tools/rust-qa/gui"
    for source in [project / "Cargo.toml", project / "Cargo.lock", *(project / "src").glob("*.rs"),
                   project / "src/tray-icon.argb"]:
        files["retained/project/" + source.relative_to(project).as_posix()] = source
    for library in ("eframeUnit", "winitUnit"):
        for path, expected in retained[library]["outputs"].items():
            source = warm / "build" / path
            if sha(source) != expected:
                raise ValueError("The original retained library output changed")
            files["retained/build/" + path] = source
    for name, source in files.items():
        destination = out / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    hashes = {file.relative_to(out).as_posix(): sha(file) for file in sorted(out.rglob("*")) if file.is_file()}
    if "canonical/arm64-source.zip" in hashes:
        copied = json.loads((out / "canonical/build.json").read_bytes())
        if hashes["canonical/arm64-source.zip"] != copied["retained"]["sourceArchiveSha256"]:
            raise ValueError("The archived ARM64 source differs from the archived compiler receipt")
    return dict(revision=revision, target=target, run=os.environ["GITHUB_RUN_ID"], attempt=os.environ["GITHUB_RUN_ATTEMPT"],
                inventory=inventory, files=hashes)


def build(target):
    if target != TARGET:
        raise ValueError("Use the native Windows x64 compiler for local tray inputs")
    revision = hosted_revision()
    out = ART / "local-vm-inputs/tray"
    out.mkdir(parents=True, exist_ok=False)
    # Both window-lifetime controls must keep the same stock wgpu renderer.
    subprocess.run([sys.executable, "-B", str(QA / "build-gui-probe.py"), target, "--comparison-wgpu",
                    "--local-x64-inputs", str(ART / "local-vm-inputs/gui")], check=True)
    subprocess.run([sys.executable, "-B", str(QA / "windows-warm-window/build.py"), target, "--compile-only"], check=True)
    receipt = stage_built_pair(out, target, revision)
    (out / "tray-build.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=[TARGET])
    build(parser.parse_args().target)

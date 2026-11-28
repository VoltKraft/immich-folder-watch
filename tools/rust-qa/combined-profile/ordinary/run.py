"""Resolve the ordinary editor together with the reviewed storage, transport and platform graph."""
import argparse
from hashlib import sha256
from io import BytesIO
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import tomllib
from zipfile import ZipFile

FAMILY = Path(__file__).resolve().parent
sys.path.insert(0, str(FAMILY.parent))
import graphs
import notices
from sources import (FIRST_PARTY, HERE, HYPER_KEY, HYPER_ROOT, ROOT, SCOPE, catalog, hyper_tree, hyper_util_source,
                     local_caches, locked, prepare_registry, read, source_profile, write)
from gui import windows_arm64, windows_painter, windows_painter_audit, windows_retained
from gui.compiler_inputs import project_sources
from gui.startup import vendor

COMBINED = "ifw-combined-assessment v0.0.0"
GUI = "native-gui-assessment v0.0.0"
TARGETS = tuple(graphs.TARGETS)
LINUX = "linux"
X64 = windows_painter.TARGET
ARM64 = windows_arm64.TARGET
POLICY = FAMILY / "profile.json"


def select_inputs(baseline, directory):
    review = read(HERE / "review.json")
    sources = read(baseline / "source-trees.json")
    inventory = read(baseline / "inventory.json")
    if (read(baseline / "profile.json") != review or graphs.fingerprint(sources) != review["allCompilerTreesSha256"]
            or graphs.fingerprint(inventory) != review["inventorySha256"]
            or source_profile.sha(HERE / "Cargo.lock") != review["lockSha256"]):
        raise ValueError("The baseline source inventory, license catalog or combined lock differs")
    packages = locked(HERE)
    if len(packages) != review["registryLockCount"]:
        raise ValueError("Unexpected source count for the combined lock")
    vendor.verify_sources(directory, packages, sources)
    receipt = hyper_util_source.verify(hyper_util_source.ARCHIVE, HYPER_ROOT)
    if hyper_tree(receipt) != sources["hyper-util-" + HYPER_KEY[1]]:
        raise ValueError("The selected transport source differs from the archived combined review")
    return review


def graph(directory, target, env):
    args = ["cargo", "tree", "--manifest-path", str(directory / "Cargo.toml"), "--frozen", "--target", target,
            "--edges", "normal,build", "--prefix", "depth", "--format", "{p}|{f}"]
    raw = subprocess.check_output(args, env=env, cwd=directory, encoding="utf-8")
    return windows_painter_audit.parse_tree(raw.splitlines())


def checked_baseline(baseline, review, target, env):
    old = graph(HERE, target, env)
    stored = read(baseline / (target + ".json"))
    summary = review["targets"][target]
    typed = subprocess.check_output(["cargo", "tree", "--frozen", "--target", target, "--edges", "normal,build",
                                     "--prefix", "indent", "--charset", "ascii", "--format", "{p}|{f}"],
                                    cwd=HERE, env=env, encoding="utf-8")
    typed = re.sub(r" \((?!proc-macro\))[^\n|]*\)(?=\|)", "", typed)
    if (typed.encode() != (baseline / (target + ".tree")).read_bytes() or stored["summary"] != summary or old["features"] != stored["features"]
            or graphs.fingerprint(old["features"]) != summary["normalBuildFeatureSetsSha256"]
            or source_profile.sha(baseline / (target + ".tree")) != summary["treeSha256"]):
        raise ValueError("The original target's archived resolution differs: " + target)
    return old


def compare(old, editor, together):
    """Find feature unification on the shared dependencies and reject unreviewed nodes or edges."""
    previous, current = old["features"], together["features"]
    if set(current) != set(previous) | set(editor["features"]):
        raise ValueError("The combined graph introduced or removed a package outside its input graphs")
    expected_edges = set(map(tuple, old["edges"])) | set(map(tuple, editor["edges"])) | {(COMBINED, GUI)}
    if set(map(tuple, together["edges"])) != expected_edges:
        raise ValueError("Cargo produced new or missing dependency edges after combining the two roots")
    changed = {}
    for name, groups in current.items():
        other = editor["features"].get(name, [])
        existing = previous.get(name, [])
        if {flag for group in groups for flag in group} != {flag for g in existing + other for flag in g}:
            raise ValueError("Cargo activated or lost a feature outside the two input selections: " + name)
        if groups != existing:
            changed[name] = {"prior": existing, "editor": other, "combined": groups}
    return changed


def editor_stage(project, kind, directory, env, output):
    if kind == X64:
        gui = windows_painter.stage(project, directory, env=env)
        source = project.parent / "cpu-source.zip"
        windows_painter.verify_application(ROOT, source)
        windows_painter.verify_stage(project, source)
        records = windows_painter_audit.source_records(source, read(windows_painter_audit.POLICY))
        with ZipFile(source) as bundle:
            notice_files = {n: bundle.read(n) for n in bundle.namelist() if n.startswith("notices/")}
            nested = bundle.read("eframe-source.zip")
        libraries = windows_painter.LIBRARIES
    elif kind == ARM64:
        gui = windows_arm64.stage(project, directory, env)
        source = project.parent / windows_arm64.ARCHIVE
        records = windows_arm64.verify(ROOT, source, project=project)
        with ZipFile(source) as bundle:
            nested = bundle.read("eframe-source.zip")
        libraries, notice_files = windows_retained.LIBRARIES, {}
    else:
        gui = project / "tools/rust-qa/gui"
        for file in project_sources(ROOT, "linux"):
            dest = project / file.relative_to(ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(file, dest)
        shutil.copytree(source_profile.SOURCES, gui / "artifacts/text")
        return gui, {}, {}, {}
    shutil.copyfile(source, output / source.name)
    with ZipFile(BytesIO(nested)) as originals:
        for name in originals.namelist():
            if name.startswith("notices/"):
                notice_files["retained/" + name] = originals.read(name)
    return gui, libraries, records, notice_files


def prepare(project, libraries):
    for name in FIRST_PARTY:
        source = ROOT / "rust/crates" / name
        dest = project / source.relative_to(ROOT)
        shutil.copytree(source, dest, dirs_exist_ok=True)
    hyper = project / HYPER_ROOT.relative_to(ROOT)
    shutil.copytree(HYPER_ROOT, hyper)
    hyper_util_source.verify(hyper_util_source.ARCHIVE, hyper)
    combined = project / HERE.relative_to(ROOT)
    combined.mkdir(parents=True)
    shutil.copytree(HERE / "src", combined / "src")
    # Root patches from a path dependency do not apply to the consuming manifest.
    manifest = (HERE / "Cargo.toml").read_bytes() + b'\n[dependencies.native-gui-assessment]\npath = "../gui"\n'
    for name, path in sorted(libraries.items()):
        if name != "hdrshot-egui-backend":  # Direct target-specific path dependency of the patched egui-wgpu.
            manifest += f'\n[patch.crates-io.{name}]\npath = "../gui/{path.as_posix()}"\n'.encode()
    (combined / "Cargo.toml").write_bytes(manifest)
    return combined


def project_hashes(project, gui, combined, platform):
    paths = project_sources(project, platform)
    paths.extend((gui / "src").glob("*.rs"))
    for name in FIRST_PARTY:
        crate = project / "rust/crates" / name
        paths.extend([crate / "Cargo.toml", *(crate / "src").rglob("*.rs")])
    paths.extend([combined / "Cargo.toml", *(combined / "src").glob("*.rs")])
    return {p.relative_to(project).as_posix(): source_profile.sha(p) for p in set(paths)}


def save_lock(combined, output, env):
    args = ["cargo", "generate-lockfile", "--offline", "--manifest-path", str(combined / "Cargo.toml")]
    for i in range(2):
        subprocess.run(args, check=True, cwd=combined, env=env)
        data = (combined / "Cargo.lock").read_bytes()
        if i:
            if data != (output / "Cargo.lock").read_bytes():
                raise ValueError("Two clean Cargo resolutions produced different locks")
        else:
            (output / "Cargo.lock").write_bytes(data)
            (combined / "Cargo.lock").unlink()
    shutil.copyfile(combined / "Cargo.toml", output / "Cargo.toml")
    return sha256(data).hexdigest()


def lock_rows(path):
    document = tomllib.loads(path.read_text(encoding="utf-8"))
    if document.get("version") != 4 or set(document) != {"version", "package"}:
        raise ValueError("Expected the reviewed Cargo lock format")
    rows = {(row["name"], row["version"]): row for row in document["package"]}
    if len(rows) != len(document["package"]):
        raise ValueError("Multiple locked sources for one package and version")
    return rows


def verify_lock(combined, gui, libraries):
    expected = lock_rows(HERE / "Cargo.lock")
    editor = lock_rows(gui / "Cargo.lock")
    root = expected[("ifw-combined-assessment", "0.0.0")]
    root["dependencies"] = sorted([*root["dependencies"], "native-gui-assessment"])
    for identity, row in editor.items():
        name, _ = identity
        if name in {"native-gui-assessment", "ifw-yaml-assessment"} or (name in libraries and identity not in expected):
            expected[identity] = row
        elif name in libraries:
            previous = expected[identity]
            del previous["source"], previous["checksum"]
            if name == "egui-wgpu":
                previous["dependencies"] = sorted([*previous["dependencies"], "hdrshot-egui-backend"])
    if expected != lock_rows(combined / "Cargo.lock"):
        raise ValueError("The combined lock changed a version, source or dependency beyond the ordinary editor")


def verify_paths(combined, gui, libraries, directory, env):
    raw = subprocess.check_output(["cargo", "metadata", "--frozen", "--format-version", "1"], cwd=combined, env=env)
    packages = json.loads(raw)["packages"]
    project = combined.parents[2]
    selected = {**{n: gui / p for n, p in libraries.items()},
                **{n: gui / "artifacts/text" / n for n in ("egui", "epaint", "unicode-bidi")},
                **{n: project / "rust/crates" / n for n in FIRST_PARTY}, "ifw-combined-assessment": combined,
                "native-gui-assessment": gui, "ifw-yaml-assessment": gui.parent / "yaml",
                "hyper-util": project / HYPER_ROOT.relative_to(ROOT)}
    found = set()
    for row in packages:
        name, folder = row["name"], Path(row["manifest_path"]).resolve().parent
        if row["source"] is None:
            if folder != selected.get(name):
                raise ValueError("Unexpected local package for the combined graph: " + name)
            found.add(name)
        elif row["source"] != graphs.REGISTRY or folder != directory / (name + "-" + row["version"]):
            raise ValueError("Unexpected registry package for the combined graph: " + name)
    if found != set(selected):
        raise ValueError("A required local compiler source was absent: " + str(set(selected) - found))


def run(args):
    output, baseline = args.output.resolve(), args.baseline.resolve()
    if not output.is_relative_to(SCOPE) or output == SCOPE:
        raise ValueError("Choose a new output directory under artifacts/rust/combined-profile")
    output.mkdir(parents=True, exist_ok=False)
    kinds = (LINUX,) if args.linux_only else (LINUX, ARM64, X64)
    with TemporaryDirectory(prefix="ordinary-", dir=output) as scratch:
        scratch = Path(scratch)
        if args.vendor:
            directory = args.vendor.resolve()
        else:
            supply = scratch
            if args.prepare_vendor:
                supply = args.prepare_vendor.resolve()
                if not supply.is_relative_to(SCOPE) or supply == SCOPE:
                    raise ValueError("Choose a new compiler source directory under artifacts/rust/combined-profile")
                supply.mkdir(parents=True, exist_ok=False)
            pool = catalog()
            pool[HYPER_KEY] = hyper_util_source.ARCHIVE_SHA
            directory, _ = prepare_registry(supply, [p / "registry" for p in local_caches()], False, pool, jobs=1)
        review = select_inputs(baseline, directory)
        source_profile.validate()
        profile = {"priorLockSha256": review["lockSha256"], "priorInventorySha256": review["inventorySha256"], "targets": {}}
        home = scratch / "cargo"
        home.mkdir()
        vendor.configure_cargo_home(home, directory)
        env = {**os.environ, "CARGO_HOME": str(home), "CARGO_NET_OFFLINE": "true", "CARGO_BUILD_JOBS": "1",
               "PATH": str(ROOT / "artifacts/rust/toolchain/bin") + os.pathsep + os.environ["PATH"]}
        version = subprocess.check_output(["cargo", "-Vv"], text=True, env=env).splitlines()
        if "commit-hash: 3acc79c0c841844675bc53a605922dbfc441e750" not in version:
            raise ValueError("Use the reviewed Cargo resolver")
        for kind in kinds:
            work = scratch / kind
            project = work / "project"
            output_kind = output / kind
            output_kind.mkdir()
            gui, libraries, records, rights = editor_stage(project, kind, directory, env, output_kind)
            combined = prepare(project, libraries)
            write(output_kind / "project-sources.json", project_hashes(project, gui, combined, LINUX if kind == LINUX else "windows"))
            lock = save_lock(combined, output_kind, env)
            verify_lock(combined, gui, libraries)
            verify_paths(combined, gui, libraries, directory, env)
            if rights:
                notices.write_archive(output_kind / "additional-notices.zip", rights)
                write(output_kind / "integrated-sources.json", records)
            for target in (t for t in TARGETS if kind == t or kind == LINUX and "linux" in t):
                old = checked_baseline(baseline, review, target, env)
                current = graph(gui, target, env)
                both = graph(combined, target, env)
                diff = compare(old, current, both)
                write(output_kind / (target + ".json"), {"resolution": both, "featureChanges": diff})
                profile["targets"][target] = {"lockSha256": lock, "manifestSha256": source_profile.sha(combined / "Cargo.toml"),
                     "resolutionSha256": graphs.fingerprint(both), "editorResolutionSha256": graphs.fingerprint(current),
                     "packages": len(both["features"]), "edges": len(both["edges"]), "changes": sorted(diff),
                     "additionalNoticesSha256": source_profile.sha(output_kind / "additional-notices.zip") if rights else None}
    write(output / "profile.json", profile)
    expected = read(POLICY)
    if args.linux_only:
        expected["targets"] = {key: value for key, value in expected["targets"].items() if key.endswith("-linux-gnu")}
    if expected != profile:
        raise ValueError("The resolved current combined profile differs from the reviewed results")
    outputs = {p.relative_to(output).as_posix(): source_profile.sha(p) for p in sorted(output.rglob("*")) if p.is_file()}
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    write(output / "receipt.json", {"passed": True, "source": revision, "cargo": version, "files": outputs,
                                    "baselineProfileSha256": source_profile.sha(baseline / "profile.json"),
                                    "replayDriverSha256": source_profile.sha(Path(__file__))})
    print("Verified offline target graphs: " + ", ".join(sorted(profile["targets"])))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    sources = parser.add_mutually_exclusive_group()
    sources.add_argument("--vendor", type=Path, help="reuse a complete reviewed registry instead of extracting the cached originals")
    sources.add_argument("--prepare-vendor", type=Path, help="retain verified compiler sources below this new directory for a native build")
    parser.add_argument("--linux-only", action="store_true", help="reproduce both Linux targets from the reviewed four-target selection")
    for option in ("baseline", "output"):
        parser.add_argument("--" + option, type=Path, required=True)
    run(parser.parse_args())

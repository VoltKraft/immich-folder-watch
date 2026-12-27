"""Read the Windows Cargo, PE import and native selection receipts from their original ZIPs."""
from collections import defaultdict
import json
from pathlib import Path, PureWindowsPath
import re
import runpy
import sys
import tomllib
from urllib.parse import unquote, urlsplit
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import pe_fonts
from source_index import ARCHIVES, ARM64, TARGET, checked_index, derive, digest, verify_files
import sbom_sources
from sbom_ordinary import sbom, sbom_inputs
from sources import HYPER_ROOT, ROOT
from units import compiler_units

require = sbom.require


def zip_prefix(archive, basename, choices):
    names = archive.namelist()
    require(len(names) == len(set(names)), "Duplicate Windows archive member")
    matches = [c for c in choices if c + basename in names]
    require(len(matches) == 1, "Missing or ambiguous original " + basename)
    return matches[0]


def verified_archive(path, sha256):
    require(digest(path) == sbom.require_hash(sha256), "Different Windows Actions archive")
    return ZipFile(path)


def staged(directory, archive, original_selection):
    prefix = zip_prefix(archive, "compiler.json", ("", "ordinary-arm64-inputs/"))
    raw = archive.read(prefix + "compiler.json")
    rec = json.loads(raw)
    target, revision = rec["target"], rec["revision"]
    require(rec["passed"] is True and rec["format"] == "ifw-ordinary-windows-compiler-v1" and target in ARCHIVES
            and re.fullmatch("[0-9a-f]{40}", revision), "Missing complete native Windows compiler receipt")
    file = "source-index.json" if target == TARGET else "arm64-source-index.json"
    index = checked_index(json.loads(sbom.blob(revision, sbom.PROFILE + "/ordinary/windows/" + file)), target)
    require(derive(original_selection, index["selectionReceiptSha256"], target) == index,
            "Windows pins differ from the original source selection")
    require(all(rec[k] == index[k] for k in ("selection", "selectionSource", "selectionReceiptSha256")),
            "Different original Windows selection receipt or seven selected inputs")
    expected = {"build.log", target + ".json", "compiler-units.json", "project-sources.zip",
                *("selection/" + name for name in index["selection"]),
                *("bin/" + name + ".exe" for name in pe_fonts.BINARIES),
                *("imports/" + name + ".txt" for name in pe_fonts.BINARIES)}
    require(set(rec["outputs"]) == expected, "Unexpected Windows compiler output set")
    (directory / "compiler.json").write_bytes(raw)
    for name in sorted(expected):
        data = archive.read(prefix + name)
        require(sbom.sha(data) == rec["outputs"][name], "Changed Windows output: " + name)
        path = directory / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    verify_files(directory / "selection", index, target)
    return rec


def verify_baseline(archive, rec, directory):
    target = rec["target"]
    pre = target + "/" if target == ARM64 else ""
    name = "result.json" if target == ARM64 else "compiler.json"
    zip_prefix(archive, name, (pre,))
    native = json.loads(archive.read(pre + name))
    require(native["passed"] is True and native["revision"] == rec["revision"]
            and str(native["workflow"]) == str(rec["run"]) and "host: " + target in native["cargo"],
            "The ordinary and baseline inputs require the same native target, revision and job run")
    review = json.loads(sbom.blob(rec["revision"], sbom.PROFILE + "/review.json"))

    def original(name):
        data = archive.read(pre + name)
        require(sbom.sha(data) == native["outputs"][name], "Changed baseline evidence: " + name)
        return data

    require(json.loads(original("profile.json")) == review, "Different combined-license baseline")
    inv = original("inventory.json")
    inventory = json.loads(inv)
    require(inventory["sourceNoticeFormat"] == 2 and sbom.sha(sbom.canonical(inventory).encode()) == review["inventorySha256"],
            "Different source-reviewed inventory")
    (directory / "inventory.json").write_bytes(inv)
    tree = original(target + ".tree")
    features = json.loads(original(target + ".json"))["features"]
    summary = review["targets"][target]
    require(sbom.sha(tree) == summary["treeSha256"]
            and sbom.sha(sbom.canonical(features).encode()) == summary["normalBuildFeatureSetsSha256"],
            "Changed typed native dependency tree")
    _, roles = sbom.graph_edges(tree.decode(), features)
    return inventory, roles


def compiler_sources(log, target, project, build_sources, graph, inventory, lock):
    rows = {r["name"] + " v" + r["version"]: r for r in inventory["packages"]}
    locked = {r["name"] + " v" + r["version"]: r for r in tomllib.loads(lock.decode())["package"]}
    local = {}
    for name, data in build_sources.items():
        if name.endswith("/Cargo.toml") and (package := tomllib.loads(data.decode()).get("package")):
            local[package["name"]] = project / PureWindowsPath(name).parent
    gui = project / "tools/rust-qa/gui"
    for name in ("egui", "epaint", "unicode-bidi"):
        local[name] = gui / "artifacts/text" / name
    local["hyper-util"] = project / HYPER_ROOT.relative_to(ROOT)
    paths = (sbom_sources.windows_painter_audit.PATHS if target == TARGET else sbom_sources.windows_retained.LIBRARIES)
    local.update({name: gui / directory for name, directory in paths.items()})
    observed = set()
    registry_root = None
    for line in log:
        if not line.startswith("{"):
            continue
        unit = json.loads(line)
        if unit.get("reason") != "compiler-artifact":
            continue
        origin, fragment = unit["package_id"].rsplit("#", 1)
        manifest = PureWindowsPath(unit["manifest_path"])
        folder = manifest.parent
        name, version = fragment.split("@", 1) if "@" in fragment else (folder.name, fragment)
        key = name + " v" + version
        require(key in graph["features"], "Unknown Windows Cargo package")
        package = locked[key]
        require(manifest.name == "Cargo.toml" and manifest.is_absolute() and ".." not in manifest.parts
                and PureWindowsPath(unit["target"]["src_path"]).is_relative_to(folder)
                and ".." not in PureWindowsPath(unit["target"]["src_path"]).parts, "Unexpected Cargo manifest or crate root")
        if name in local:
            url = urlsplit(origin)
            require("source" not in package and not url.netloc and not url.query and url.scheme == "path+file"
                    and PureWindowsPath(unquote(url.path).removeprefix("/")) == folder == local[name],
                    "Different Windows reconstructed or project source")
        else:
            row = rows[key]
            require(origin == package["source"] == row["source"] == "registry+https://github.com/rust-lang/crates.io-index"
                    and package["checksum"] == row["archiveSha256"] and folder.name == name + "-" + version
                    and folder.parent.name == "reviewed", "Unreviewed Windows registry source")
            if registry_root is None:
                registry_root = folder.parent
            require(folder.parent == registry_root, "Different Windows registry directories in the native build")
        observed.add(key)
    require(observed == graph["features"].keys(), "Missing Windows compiler source")


def import_rows(report, table):
    # MSVC may emit separate descriptors (and separate symbols) for kernel32.dll and KERNEL32.dll.
    observed = [line.strip() for line in report.splitlines() if re.fullmatch(r"\s+[A-Za-z0-9._+-]+\.dll", line, re.I)]
    require(any(dll.lower() == "kernel32.dll" for dll in table) and sorted(table) == sorted(observed)
            and all(table.values()), "Original PE imports differ from native dumpbin")
    return table


def read(archive, baseline, scratch, original_selection):
    rec = staged(scratch, archive, original_selection)
    target, revision = rec["target"], rec["revision"]
    inventory, prior_roles = verify_baseline(baseline, rec, scratch)
    native_hash = digest(scratch / "compiler.json")
    font_results = pe_fonts.verify(scratch, native_hash, scratch / "inventory.json")
    folder = scratch / "selection"
    index = json.loads((folder / "project-sources.json").read_bytes())
    lock = (folder / "Cargo.lock").read_bytes()
    with ZipFile(scratch / "project-sources.zip") as project_zip:
        project_files = {**index, sbom.PROFILE + "/Cargo.lock": sbom.sha(lock), "LICENSE": None}
        require(sorted(project_zip.namelist()) == sorted(project_files), "Missing Windows project source")
        project = {n: project_zip.read(n) for n in project_files}
        require(all(sbom.sha(project[n]) == v for n, v in project_files.items() if n != "LICENSE"),
                "Changed Windows project source")
        sbom.source_matches(sbom.blob(revision, "LICENSE"), sbom.sha(project["LICENSE"]), True, "LICENSE")
    require(project[sbom.PROFILE + "/Cargo.toml"] == (folder / "Cargo.toml").read_bytes(), "Different combined project")
    graph = json.loads((folder / (target + ".json")).read_bytes())["resolution"]
    policy = json.loads(sbom.blob(revision, sbom.PROFILE + "/ordinary/profile.json"))["targets"][target]
    require(sbom.sha(sbom.canonical(graph).encode()) == policy["resolutionSha256"], "Wrong Windows Cargo graph")
    files, changes, new, manifests = sbom_sources.additions(folder, target, revision, inventory)
    for path in ("tools/rust-qa/gui/Cargo.toml", "tools/rust-qa/yaml/Cargo.toml", sbom.PROFILE + "/Cargo.toml"):
        m = tomllib.loads(project[path].decode())
        manifests[m["package"]["name"] + " v" + m["package"]["version"]] = m
    roles = sbom_inputs.dependency_roles(graph, prior_roles, manifests)
    actual = (scratch / "compiler-units.json").read_bytes()
    require(json.loads((scratch / (target + ".json")).read_bytes())["features"] == graph["features"]
            and compiler_units(scratch, target) == rec["compiler"] and (scratch / "compiler-units.json").read_bytes() == actual,
            "Windows native units differ from original Cargo messages")
    log = (scratch / "build.log").read_text(encoding="utf-8", errors="replace").splitlines()
    base = PureWindowsPath(rec["programs"]["native-gui-assessment"]["manifest"]).parents[3]
    compiler_sources(log, target, base, project, graph, inventory, lock)
    edges = defaultdict(set)
    for a, b in graph["edges"]:
        edges[a].add(b)
    closures = {name: sbom_inputs.closure(edges, name + " v0.0.0") for name in pe_fonts.BINARIES}
    require(set(closures["ifw-combined-assessment"]) == graph["features"].keys(), "Disconnected compiler packages")
    imports = {}
    pe_imports = runpy.run_path(str(ROOT / "tools/rust-qa/windows-imports/formats.py"))["pe_imports"]
    for name, image in rec["images"].items():
        path = "imports/" + name + ".txt"
        require(image["importsSha256"] == rec["outputs"][path], "Changed dumpbin receipt")
        native = (scratch / path).read_bytes().decode("ascii", errors="replace")
        imports[name] = import_rows(native, pe_imports(scratch / image["path"], image["machine"]))
    return dict(receipt=rec, nativeSha=native_hash, graph=graph, closures=closures, roles=roles, units=json.loads(actual),
                inventory=inventory, project=project, fonts=font_results, imports=imports, extraFiles=files,
                integratedSources=changes, addedPackages=new)

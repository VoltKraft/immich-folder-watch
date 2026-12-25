"""Verify the ordinary Linux archive, its original Cargo streams, project sources and ELF inputs."""
from collections import defaultdict
from io import BytesIO
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import tomllib
from zipfile import ZipFile

import native_linux
import elf_fonts
from gui import windows_painter_audit
import sbom
from sources import HYPER_ROOT, ROOT
from units import compiler_units

require = sbom.require


def project_files(raw, index, lock, revision):
    expected = {**index, sbom.PROFILE + "/Cargo.lock": sbom.sha(lock), "LICENSE": sbom.sha(sbom.blob(revision, "LICENSE"))}
    with ZipFile(BytesIO(raw)) as archive:
        require(sorted(archive.namelist()) == sorted(expected), "Incomplete or duplicate project source")
        files = {name: archive.read(name) for name in expected}
    require(all(sbom.sha(data) == expected[name] for name, data in files.items()), "Changed project source")
    return files


def closure(graph, root):
    reached, pending = set(), [root]
    while pending:
        name = pending.pop()
        if name not in reached:
            reached.add(name)
            pending.extend(graph.get(name, ()))
    return sorted(reached)


def compiler_sources(log, expected, inventory, project, lock):
    local = {}
    for path, data in project.items():
        if path.endswith("/Cargo.toml") and (package := tomllib.loads(data.decode()).get("package")):
            local[package["name"]] = PurePosixPath("/project", path).parent
    reviewed = {(r["name"], r["version"]): r for r in inventory["packages"]}
    locked = {(r["name"], r["version"]): r for r in tomllib.loads(lock.decode())["package"]}
    manifests = {}
    for key in expected:
        name, version = key.split(" v")
        item = locked[name, version]
        row = reviewed.get((name, version))
        if "source" in item:
            require(row and item["source"] == row["source"] == "registry+https://github.com/rust-lang/crates.io-index"
                    and item["checksum"] == row["archiveSha256"], "Changed registry source or checksum")
            directory = PurePosixPath("/vendor", name + "-" + version)
            origin = item["source"] + "#" + name + "@" + version
        else:
            if name in local:
                require(row is None, "External package shadows a project source")
                directory = local[name]
            else:
                require(row and row.get("reconstructedSource"), "Unreviewed path dependency")
                if name == "hyper-util":
                    directory = PurePosixPath("/project", HYPER_ROOT.relative_to(ROOT))
                else:
                    require(name in ("egui", "epaint", "unicode-bidi"), "Unknown reconstructed source path")
                    directory = PurePosixPath("/project/tools/rust-qa/gui/artifacts/text", name)
            fragment = version if directory.name == name else name + "@" + version
            origin = "path+file://" + str(directory) + "#" + fragment
        manifests[origin] = str(directory / "Cargo.toml")
    seen = set()
    for line in log:
        if not line.startswith("{"):
            continue
        item = json.loads(line)
        if item.get("reason") == "compiler-artifact":
            manifest = manifests.get(item["package_id"])
            source = PurePosixPath(item["target"]["src_path"])
            require(manifest == item["manifest_path"] and ".." not in source.parts
                    and source.is_relative_to(PurePosixPath(manifest).parent), "Different compiler source or crate root")
            seen.add(item["package_id"])
    require(seen == manifests.keys(), "Compiler omitted a reviewed source")


def dependency_roles(graph, baseline, manifests):
    pairs = set(map(tuple, graph["edges"]))
    observed = {(dst, src) if rel == "BUILD_DEPENDENCY_OF" else (src, dst) for src, rel, dst in baseline}
    require(observed <= pairs, "Lost a reviewed baseline dependency")
    roles = set(baseline)
    for parent, child in pairs - observed:
        manifest = manifests.get(parent)
        require(manifest is not None, "New edge outside the ordinary project manifests")
        name = child.split(" v")[0]
        sections = [manifest, *manifest.get("target", {}).values()]
        def declares(section, kind):
            return any((spec.get("package", alias) if isinstance(spec, dict) else alias) == name
                       for alias, spec in section.get(kind, {}).items())
        require(any(declares(section, "dependencies") for section in sections)
                and not any(declares(section, "build-dependencies") for section in sections),
                "Ambiguous new dependency role for " + child)
        roles.add((parent, "DEPENDS_ON", child))
    return roles


def elf_imports(path):
    env = {**os.environ, "LC_ALL": "C"}
    output = subprocess.check_output(["readelf", "--wide", "--dynamic", path], text=True, env=env)
    rows = [line for line in output.splitlines() if "(NEEDED)" in line]
    names = [re.fullmatch(r".*Shared library: \[([A-Za-z0-9._+-]+)\]", line) for line in rows]
    require(names and all(names), "Cannot identify original ELF shared libraries")
    needed = [match[1] for match in names]
    require(len(needed) == len(set(needed)), "Repeated ELF shared library")
    output = subprocess.check_output(["readelf", "--wide", "--program-headers", path], text=True, env=env)
    loaders = re.findall(r"\[Requesting program interpreter: (/[^\]\s]+)\]", output)
    require(len(loaders) == 1, "Cannot identify the ELF interpreter")
    symbols = {"sqlite3_sourceid": 0, "ring_core": 0}
    with subprocess.Popen(["readelf", "--wide", "--symbols", path], text=True, env=env, stdout=subprocess.PIPE) as reader:
        for line in reader.stdout:
            if "ring_core_0_17_14__" not in line and "sqlite3_sourceid" not in line:
                continue
            fields = line.split()
            if len(fields) == 8 and fields[3] == "FUNC" and fields[6].isdigit():
                if fields[7] == "sqlite3_sourceid":
                    symbols["sqlite3_sourceid"] += 1
                elif fields[7].startswith("ring_core_0_17_14__"):
                    symbols["ring_core"] += 1
        require(reader.wait() == 0, "Cannot identify native definitions")
    return {"needed": sorted(needed), "interpreter": loaders[0], "definedFunctions": symbols}


def read(archive, archive_hash, scratch):
    with archive.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == sbom.require_hash(archive_hash),
                "Native archive checksum mismatch")
    with ZipFile(archive) as z:
        require(len(z.namelist()) == len(set(z.namelist())), "Duplicate native archive member")

        def original(name, digest=None):
            data = z.read("combined-profile/" + name)
            if digest is not None:
                require(sbom.sha(data) == digest, "Changed archived " + name)
            return data

        raw = original("native/native.json")
        receipt = json.loads(raw)
        target, revision = receipt["target"], receipt["revision"]
        require(receipt["passed"] is True and target in elf_fonts.MACHINES
                and re.fullmatch("[0-9a-f]{40}", revision), "Invalid native revision or target")
        policy = json.loads(sbom.blob(revision, sbom.PROFILE + "/ordinary/profile.json"))
        cfg = policy["targets"][target]
        selection = json.loads(original("selection/receipt.json", receipt["selectionSha256"]))
        require(selection["passed"] is True and selection["source"] == receipt["selectedSource"] == revision,
                "Different ordinary source selection")

        def selected(name):
            return original("selection/" + name, selection["files"][name])

        require(json.loads(selected("profile.json"))["targets"][target] == cfg, "Unreviewed Linux selection")
        baseline = json.loads(sbom.blob(revision, sbom.PROFILE + "/review.json"))
        require(json.loads(original("runs/baseline/profile.json", selection["baselineProfileSha256"])) == baseline,
                "Different baseline review")
        inv_raw = original("runs/baseline/inventory.json")
        inventory = json.loads(inv_raw)
        require(sbom.sha(sbom.canonical(inventory).encode()) == policy["priorInventorySha256"] == baseline["inventorySha256"]
                and inventory["sourceNoticeFormat"] == 2, "Different source or attribution inventory")
        trees = json.loads(original("runs/baseline/source-trees.json"))
        require(sbom.sha(sbom.canonical(trees).encode()) == baseline["allCompilerTreesSha256"],
                "Different reviewed compiler source trees")
        for row in inventory["packages"]:
            key = row["name"] + "-" + row["version"]
            if row["source"] or key in trees:
                require(trees[key] == row["compilerTree"], "Changed compiler tree for " + key)
        lock = selected("linux/Cargo.lock")
        require(sbom.sha(lock) == cfg["lockSha256"] == receipt["lockSha256"], "Changed ordinary Cargo.lock")
        index = selected("linux/project-sources.json")
        require(sbom.sha(index) == receipt["projectSourcesSha256"], "Wrong project source index")

        def native(name):
            return original("native/" + name, receipt["outputs"][name])

        project = native("project-sources.zip")
        require(sbom.sha(project) == receipt["projectArchiveSha256"], "Different compiled project archive")
        files = project_files(project, json.loads(index), lock, revision)
        require(files[sbom.PROFILE + "/Cargo.toml"] == selected("linux/Cargo.toml")
                and sbom.sha(files[sbom.PROFILE + "/Cargo.toml"]) == cfg["manifestSha256"], "Changed combined manifest")
        graph = windows_painter_audit.parse_tree(native("cargo-tree.txt").decode().splitlines())
        require(graph == json.loads(selected("linux/" + target + ".json"))["resolution"]
                and sbom.sha(sbom.canonical(graph).encode()) == cfg["resolutionSha256"], "Unreviewed native Cargo graph")
        prior = baseline["targets"][target]
        tree = original("runs/baseline/" + target + ".tree", prior["treeSha256"])
        features = json.loads(original("runs/baseline/" + target + ".json"))["features"]
        require(sbom.sha(sbom.canonical(features).encode()) == prior["normalBuildFeatureSetsSha256"], "Changed baseline features")
        _, prior_roles = sbom.graph_edges(tree.decode(), features)
        manifests = {}
        for path in ("tools/rust-qa/gui/Cargo.toml", "tools/rust-qa/yaml/Cargo.toml", sbom.PROFILE + "/Cargo.toml"):
            manifest = tomllib.loads(files[path].decode())
            manifests[manifest["package"]["name"] + " v" + manifest["package"]["version"]] = manifest
        roles = dependency_roles(graph, prior_roles, manifests)
        sources = defaultdict(set)
        for parent, child in graph["edges"]:
            sources[parent].add(child)
        roots = {name: name + " v0.0.0" for name in elf_fonts.PROGRAMS}
        closures = {name: closure(sources, root) for name, root in roots.items()}
        require(set(closures["ifw-combined-assessment"]) == set(graph["features"])
                and roots["ifw-combined-assessment"] not in closures["native-gui-assessment"], "Different Cargo roots")
        build_log = native("build.log")
        log = build_log.decode("utf-8").splitlines()
        compiler_sources(log, graph["features"], inventory, files, lock)
        require(native_linux.verify_programs(log, target) == receipt["programs"], "Different compiled programs")
        (scratch / "build.log").write_bytes(build_log)
        (scratch / (target + ".json")).write_bytes(native(target + ".json"))
        require(json.loads((scratch / (target + ".json")).read_bytes())["features"] == graph["features"]
                and compiler_units(scratch, target) == receipt["compiler"]
                and (scratch / "compiler-units.json").read_bytes() == native("compiler-units.json"),
                "Compiler units differ from native Cargo JSON messages")
        units = json.loads((scratch / "compiler-units.json").read_bytes())
        (scratch / "inventory.json").write_bytes(inv_raw)
        (scratch / "native.json").write_bytes(raw)
        (scratch / "bin").mkdir()
        images = {}
        for name in roots:
            image = scratch / "bin" / name
            image.write_bytes(original("native/bin/" + name, receipt["images"][name]["sha256"]))
            images[name] = elf_imports(image)
        fonts = elf_fonts.verify(scratch, sbom.sha(raw), scratch / "inventory.json")
        require(fonts == json.loads(original("elf-fonts.json")) and all(
            len(hits) == 1 for image in fonts["images"].values() for hits in image["matches"].values()),
            "Original embedded font observations differ")
        smoke = json.loads(native("smoke.json"))
        require(smoke["tessellatedPrimitives"] > 0, "Missing native smoke")
    return dict(receipt=receipt, nativeSha=sbom.sha(raw), graph=graph, roles=roles, closures=closures, units=units,
                inventory=inventory, project=files, fonts=fonts, imports=images, smoke=smoke)

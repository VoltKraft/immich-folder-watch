"""Verify the ordinary x64 painter's Cargo graph, original crate archives and attribution files."""

from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys
from zipfile import ZipFile

if __package__:
    from . import windows_retained
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import windows_retained


ROOT = Path(__file__).resolve().parents[3]
QA = ROOT / "tools/rust-qa"
CPU = QA / "windows-cpu-paint"
POLICY = ROOT / "rust/audit/gui-windows-x64-painter.json"
TARGET = "x86_64-pc-windows-msvc"
SYN = "syn v2.0.119"
PATHS = {"egui-wgpu": "artifacts/gdi/egui-wgpu",
         **{name: "artifacts/cpu/" + name for name in ("constify", "hdrshot-egui-backend", "strength_reduce")},
         **{name: p.as_posix() for name, p in windows_retained.LIBRARIES.items()}}


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode()


def digest(data):
    return sha256(data).hexdigest()


def cargo_tree(gui, env):
    """Keep every normal/build edge and every feature set, including host macro dependencies."""
    args = ["cargo", "tree", "--frozen", "--target", TARGET, "--manifest-path", str(gui / "Cargo.toml"),
            "--edges", "normal,build", "--prefix", "depth", "--format", "{p}|{f}"]
    lines = subprocess.check_output(args, cwd=gui, env=env, encoding="utf-8").splitlines()
    return parse_tree(lines)


def parse_tree(lines):
    features, edges, parents = defaultdict(set), set(), []
    for line in lines:
        match = re.fullmatch(r"(\d+)([a-zA-Z0-9_-]+ v[^ |]+)(?: [^|]+)?\|([^ ]*)(?: \(\*\))?", line)
        if not match:
            raise ValueError(f"Unexpected Cargo dependency line: {line}")
        depth, name, flags = match.groups()
        depth = int(depth)
        if depth > len(parents) or (not depth and parents):
            raise ValueError("Expected a single rooted Cargo dependency tree")
        if depth:
            edges.add((parents[depth - 1], name))
        parents[depth:] = [name]
        features[name].add(tuple(sorted(filter(None, flags.split(",")))))
    if not parents:
        raise ValueError("Cargo returned an empty dependency tree")
    return {"features": {name: sorted(map(list, sets)) for name, sets in sorted(features.items())},
            "edges": sorted(map(list, edges))}


def checked_base(path):
    data = path.read_bytes()
    policy = json.loads((ROOT / "rust/audit/gui-profile.json").read_bytes())
    expected = policy["targetReportSha256"][TARGET]
    report = json.loads(data)
    if (digest(data) != expected or report["target"] != TARGET
            or report["lockSha256"] != policy["lockSha256"] or report["excludedPackagesOrFeatures"]):
        raise ValueError("The painter needs the reviewed ordinary x64 base graph")
    return expected, {p["name"] + " v" + p["version"]: p["featureSets"] for p in report["packages"]}


def check_resolution(base, graph, policy):
    expected = {**base, **policy["additionalFeatureSets"], SYN: policy["synFeatureSets"]}
    if graph["features"] != expected or digest(canonical(graph)) != policy["resolutionSha256"]:
        raise ValueError("The Windows x64 painter's full Cargo dependency edges or features changed")


def checked_roots(gui, env):
    args = ["cargo", "metadata", "--frozen", "--format-version", "1", "--manifest-path", str(gui / "Cargo.toml")]
    packages = json.loads(subprocess.check_output(args, cwd=gui, env=env))["packages"]
    for name, relative in PATHS.items():
        rows = [p for p in packages if p["name"] == name]
        if len(rows) != 1:
            raise ValueError(f"Unexpected Cargo identity count for {name}")
        row = rows[0]
        if (row["source"] is not None or Path(row["manifest_path"]).resolve() != (gui / relative / "Cargo.toml").resolve()
                or row["license"] != ("Apache-2.0" if name == "winit" else "MIT OR Apache-2.0")):
            raise ValueError(f"Unexpected painter source or license for {name}")


def source_records(source_archive, policy):
    """Check the ZIP in place so a disconnected guest can authenticate the actual compiler sources."""
    review = json.loads((CPU / "upstream.json").read_bytes())
    archives = {name + "-" + p["version"] + ".crate": p["sha256"] for name, p in review["packages"].items()}
    # The selected revision fixes one archive identity. Historical evidence predates the WGSL change.
    archives["egui-wgpu-0.37.0.crate"] = policy.get("eguiWgpuProjectedArchiveSha256", policy["eguiWgpuArchiveSha256"])
    notices = {"notices/cpu/" + name: p["sha256"] for name, p in review["notices"].items()}
    for license_name in ("MIT", "Apache-2.0"):
        filename = "LICENSE-MIT" if license_name == "MIT" else "LICENSE-APACHE"
        notices["notices/egui-wgpu/" + filename] = digest((ROOT / "rust/audit/notices" / ("egui-" + license_name)).read_bytes())
    with ZipFile(source_archive) as archive:
        retained = windows_retained.library_receipt(archive, policy)
        names = archive.namelist()
        if (len(set(names)) != len(names) or len(review["notices"]) != 12
                or {p.removeprefix("archives/") for p in names if p.startswith("archives/")} != set(archives)
                or {p for p in names if p.startswith(("notices/cpu/", "notices/egui-wgpu/"))} != set(notices)):
            raise ValueError("Unexpected original painter attribution inventory")

        def check(name, expected):
            if digest(archive.read(name)) != expected:
                raise ValueError(f"Changed Windows x64 painter source input: {name}")

        for name, expected in archives.items():
            check("archives/" + name, expected)
        for name, expected in notices.items():
            check(name, expected)
        check("notices/first-party/LICENSE", digest((ROOT / "LICENSE").read_bytes().replace(b"\r\n", b"\n")))
        check("cpu-paint.patch", json.loads((CPU / "renderer-inputs.json").read_bytes())["patchSha256"])
        check("compiled/Cargo.toml", policy["manifestSha256"])
        check("compiled/Cargo.lock", policy["lockSha256"])
        upstream = json.loads(archive.read("upstream-receipt.json"))
        if (upstream["manifestSha256"] != digest((CPU / "upstream.json").read_bytes())
                or upstream["archiveSha256"] != {name: p["sha256"] for name, p in review["packages"].items()}):
            raise ValueError("Painter upstream receipt differs from the reviewed originals")
        upstream_files = {"notices/" + name: p["sha256"] for name, p in review["notices"].items()}
        for name, relative in PATHS.items():
            prefix = "compiled/" + relative + "/"
            files = {n.removeprefix(prefix): digest(archive.read(n)) for n in names if n.startswith(prefix)}
            if (len(files) != policy["compilerTrees"][name]["files"]
                    or digest(canonical(files)) != policy["compilerTrees"][name]["sha256"]):
                raise ValueError(f"The compiled {name} tree differs from the measured native painter")
            if name in review["packages"]:
                version = review["packages"][name]["version"]
                upstream_files.update({f"sources/{name}-{version}/{file}": sha for file, sha in files.items()})
        if upstream["files"] != upstream_files:
            raise ValueError("Painter source and notice files differ from the upstream receipt")
    return dict(archives=archives, notices=notices, retainedLibraries=retained, compilerTrees=policy["compilerTrees"])


def write_graph(gui, env, base_graph, source_archive, output):
    """Resolve the actual staged x64 manifest and produce a relocatable report for native replay."""
    gui = Path(gui).resolve()
    policy = json.loads(POLICY.read_bytes())
    base_sha, base = checked_base(base_graph)
    graph = cargo_tree(gui, env)
    check_resolution(base, graph, policy)
    checked_roots(gui, env)
    if (digest((gui / "Cargo.lock").read_bytes()) != policy["lockSha256"]
            or digest((gui / "Cargo.toml").read_bytes()) != policy["manifestSha256"]):
        raise ValueError("The staged painter manifest or lock differs from the reviewed dependency selection")
    for name, relative in PATHS.items():
        source = gui / relative
        files = {f.relative_to(source).as_posix(): digest(f.read_bytes()) for f in source.rglob("*") if f.is_file()}
        if digest(canonical(files)) != policy["compilerTrees"][name]["sha256"]:
            raise ValueError(f"The compiler selected an unreviewed {name} tree")
    report = dict(target=TARGET, baseGraphSha256=base_sha, lockSha256=policy["lockSha256"], resolution=graph,
                  sources=source_records(source_archive, policy))
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return graph["features"]


def verify_graph(base_graph, source_archive, output):
    """Replay the x64 archive offline and return the feature slots expected in its actual compiler stream."""
    policy = json.loads(POLICY.read_bytes())
    base_sha, base = checked_base(base_graph)
    report = json.loads(output.read_bytes())
    if (report["target"] != TARGET or report["baseGraphSha256"] != base_sha or report["lockSha256"] != policy["lockSha256"]
            or report["sources"] != source_records(source_archive, policy)):
        raise ValueError("The Windows painter report is not bound to the reviewed graph and sources")
    check_resolution(base, report["resolution"], policy)
    return report["resolution"]["features"]


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="directory containing the original three compiler graph and source files")
    folder = parser.parse_args().directory
    features = verify_graph(folder / "graph.json", folder / "cpu-source.zip", folder / "cpu-graph.json")
    print(f"Verified the Windows x64 painter sources, notices and dependency graph for {len(features)} packages.")

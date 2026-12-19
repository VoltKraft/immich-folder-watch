"""Materialize the reviewed directory source, then check the actual frozen product graphs."""
import argparse
from collections import defaultdict
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import tomllib

import kit_sources
import workspace_http as http
from legacy.casing_profiles import LICENSE_SHA256, PROFILES


QA = Path(__file__).resolve().parent
ROOT = QA.parents[1]
STORAGE = QA / "storage/inputs.json"
YAML = QA / "yaml/inputs.json"

CRATES_IO = "registry+https://github.com/rust-lang/crates.io-index"
MANIFEST_SHA256 = "8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937"
DIRECTORY = Path("..", "artifacts", "rust", "workspace-sources", MANIFEST_SHA256, "vendor")


def sha256(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def yaml_inputs():
    pins = ROOT / "rust/audit/yaml-text-profiles.json"
    digests = json.loads(pins.read_bytes())
    tables = ROOT / "rust/crates/ifw-persistence/src/config_yaml/profiles"
    profiles = ["icu-15.1.0", "icu-17.0.0", "managed-10.0.12"]
    if set(digests["profileSha256"]) != set(profiles):
        raise ValueError("The expected set of qualified text profiles changed")
    assets = {tables / (name + ".json"): digests["profileSha256"][name] for name in profiles}
    assets[tables / "Unicode-LICENSE.txt"] = digests["unicodeNoticeSha256"]
    for path, expected in assets.items():
        if sha256(path) != expected:
            raise ValueError("Unexpected embedded YAML text input: " + path.name)
    return [pins, *assets, YAML.parent / "text-profiles/generate.py", QA / "legacy/casing_profiles.py",
            QA / "legacy/licenses/Unicode-LICENSE.txt", QA / "legacy-invariant/managed-invariant-10.0.12.tsv",
            YAML, YAML.parent / "prepare.py", YAML.parent / "Cargo.lock", YAML.parent / "Cargo.toml",
            *sorted((YAML.parent / "src").rglob("*.rs"))]


def yaml_hashes():
    return {p.relative_to(ROOT).as_posix(): sha256(p) for p in yaml_inputs()}


def mapping_inputs():
    crate = ROOT / "rust/crates/ifw-persistence/src"
    tables = crate / "mapping"
    pins = {tables / profile.table.name: profile.table_sha256 for profile in PROFILES}
    pins[tables / "managed-invariant-10.0.12.tsv"] = "51e3c6f44c782e8e99c355b504f32900da56c9e4a500da83a15a2f807b95b6e4"
    pins[crate / "config_yaml/profiles/Unicode-LICENSE.txt"] = LICENSE_SHA256
    for path, expected in pins.items():
        if sha256(path) != expected:
            raise ValueError("Unexpected embedded mapping input: " + path.name)
    return list(pins)


def mapping_hashes():
    return {p.relative_to(ROOT).as_posix(): sha256(p) for p in mapping_inputs()}


def union_packages(storage, yaml):
    packages = {p["name"]: p for p in storage["packages"]}
    for item in yaml["packages"]:
        previous = packages.get(item["name"])
        if previous:
            def identity(row):
                return (row["version"], row["archive_sha256"], row["license_selected"],
                        {n["path"]: n["sha256"] for n in row["notices"]})
            if identity(previous) != identity(item):
                raise ValueError("Conflicting original archive or license notice for " + item["name"])
        packages[item["name"]] = item
    return [packages[k] for k in sorted(packages)]


def workspace_inputs(workspace, packages, sqlite_flags):
    config = tomllib.loads((workspace / ".cargo/config.toml").read_text(encoding="utf-8"))
    for key, value in (("LIBSQLITE3_FLAGS", sqlite_flags), ("LIBSQLITE3_SYS_USE_PKG_CONFIG", "0")):
        if config["env"].get(key) != {"value": value, "force": True}:
            raise ValueError("Unexpected SQLite configuration for " + key)
    sources = {"crates-io": {"replace-with": "reviewed-workspace"},
               "reviewed-workspace": {"directory": DIRECTORY.as_posix()}}
    if config.get("source") != sources or config.get("registries") != {"ifw-reviewed": {"index": "https://github.com/rust-lang/crates.io-index"}}:
        raise ValueError("Missing mandatory reviewed Cargo directory source")
    if config.get("patch") != {"crates-io": {"hyper-util": {"path": http.HYPER_PATH.as_posix()}}}:
        raise ValueError("Missing original reconstructed hyper-util source")
    locked = {(p["source"], p["name"], p["version"], p["checksum"])
              for p in tomllib.loads((workspace / "Cargo.lock").read_text(encoding="utf-8"))["package"] if "source" in p}
    if locked != {(CRATES_IO, p["name"], p["version"], p["archive_sha256"]) for p in packages}:
        raise ValueError("Workspace lock differs from the original reviewed archives")


def read_vendor(root, packages):
    manifest_path = root / "source-manifest.json"
    if sha256(manifest_path) != MANIFEST_SHA256:
        raise ValueError("Unexpected product source manifest")
    manifest = json.loads(manifest_path.read_bytes())
    vendor = root / "vendor"
    if {p.name for p in vendor.iterdir()} != {v["name"] for v in manifest["packages"]}:
        raise ValueError("Unexpected package in the filtered workspace source")
    reviews = {p["name"] + "-" + p["version"]: p for p in packages}
    if set(reviews) != {p["name"] for p in manifest["packages"]}:
        raise ValueError("The reviewed archive set changed")
    for row in manifest["packages"]:
        pin = reviews[row["name"]]
        if (row["original_archive_sha256"] != pin["archive_sha256"]
                or any(row["files"].get(item["path"]) != item["sha256"]
                       for item in [*pin["notices"], *pin.get("native_sources", [])])
                or ("source_filter" in pin and ([] if row["name"] in kit_sources.PINS else row["changes"])
                    != pin["source_filter"])
                or ("resolution" in pin and row["files"] != pin["resolution"])):
            raise ValueError("The original native sources, filter or notices changed for " + row["name"])
        name = row["name"]
        if name in kit_sources.PINS and (
                row["original_archive_sha256"] != kit_sources.PINS[name]
                or row.get("kit_archive_sha256") != kit_sources.DERIVED[name]
                or row["changes"] != kit_sources.changes(name)
                or row["filtered_tree_sha256"] != http.yaml_source.digest(http.yaml_source.canonical(row["files"]))
                or http.fingerprint(row["files"]) != kit_sources.TREES[name]):
            raise ValueError("Changed projected workspace input " + name)
        folder = vendor / name
        expected = row["files"]
        files = list(folder.rglob("*"))
        if folder.is_symlink() or any(p.is_symlink() for p in files):
            raise ValueError("A checked source was replaced by a link in " + row["name"])
        observed = {p.relative_to(folder).as_posix(): sha256(p) for p in files if p.is_file()}
        checksum = ".cargo-checksum.json"
        checksum_hash = observed.pop(checksum, None)
        expected_checksum = {"files": expected, "package": row["original_archive_sha256"]}
        if not checksum_hash or observed != expected or json.loads((folder / checksum).read_bytes()) != expected_checksum:
            raise ValueError("Changed filtered product files in " + row["name"])
    return manifest


def materialize(workspace, packages, archive_home, fetch):
    root = (workspace / DIRECTORY).resolve().parent
    if not root.exists():
        root.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="preparing-", dir=root.parent) as tmp:
            staged = Path(tmp) / "checked"
            staged.mkdir()
            manifest = http.prepare(packages, archive_home, staged / "vendor", fetch)
            http.yaml_source.write_json(staged / "source-manifest.json", manifest)
            if sha256(staged / "source-manifest.json") != MANIFEST_SHA256:
                raise ValueError("Original crate files did not reproduce the qualified product directory source")
            try:
                staged.rename(root)
            except OSError:
                if not root.exists():
                    raise
    return read_vendor(root, packages)


def union_graph(storage, yaml, target):
    features = defaultdict(set)
    for p in storage["target_graphs"][target] + yaml["target_graphs"][target]:
        features[p["name"], p["version"]].update(p["features"])
    # The product reads sealed checkpoint bytes using the audited read-only image API.
    features["rusqlite", "0.43.0"].add("serialize")
    return [{"name": n, "version": v, "features": sorted(f)} for (n, v), f in sorted(features.items())]


def verify(workspace, target, env, fetch, archive_home=None):
    storage, yaml = (json.loads(p.read_bytes()) for p in (STORAGE, YAML))
    review = json.loads(http.REVIEW.read_bytes())
    packages = http.package_reviews(union_packages(storage, yaml), json.loads(http.REALTIME.read_bytes()), review)
    notices = http.supplemental_notices(packages)
    if workspace != ROOT / "rust":
        # Compare the actual compiler input bytes even when another workspace has the same path declarations.
        def compiler_hashes(folder):
            return {p.relative_to(folder).as_posix(): sha256(p)
                    for p in [folder / "Cargo.toml", *(folder / "src").rglob("*.rs")]}

        for relative in ("tools/rust-qa/yaml", "rust/crates/ifw-http"):
            if compiler_hashes(workspace.parent / relative) != compiler_hashes(ROOT / relative):
                raise ValueError("Staged compiler sources differ from the reviewed originals: " + relative)
        for path in [*yaml_inputs(), *mapping_inputs()]:
            if path.is_relative_to(ROOT / "rust"):
                if sha256(workspace / path.relative_to(ROOT / "rust")) != sha256(path):
                    raise ValueError("Staged Unicode profile data or provenance differs: " + path.name)
    workspace_inputs(workspace, packages, storage["sqlite"]["flags"])
    archive_home = archive_home or Path(env["CARGO_HOME"])
    hyper = http.hyper(workspace, archive_home, fetch)
    manifest = materialize(workspace, packages, archive_home, fetch)
    vendor = (workspace / DIRECTORY).resolve()
    http.retain_notices(vendor.parent, notices)

    def cargo(*args):
        return subprocess.check_output(["cargo", *args], cwd=workspace, env=env, encoding="utf-8")

    all_packages = json.loads(cargo("metadata", "--frozen", "--all-features", "--format-version", "1"))["packages"]
    for name, relative in (("ifw-yaml-assessment", "tools/rust-qa/yaml"), ("ifw-http", "rust/crates/ifw-http")):
        canonical = [p for p in all_packages if p["name"] == name]
        if len(canonical) != 1 or Path(canonical[0]["manifest_path"]).resolve() != workspace.parent / relative / "Cargo.toml":
            raise ValueError("Cargo did not select the canonical first-party library " + name)
    directories = set()
    for p in all_packages:
        if p["source"]:
            folder = Path(p["manifest_path"]).resolve().parent
            if folder.parent != vendor or folder.name != p["name"] + "-" + p["version"]:
                raise ValueError("Cargo selected unreviewed workspace source for " + p["name"])
            directories.add(folder.name)
    if directories != {p["name"] for p in manifest["packages"]}:
        raise ValueError("Cargo did not resolve all original reviewed package identities")
    patched = [p for p in all_packages if p["name"] == "hyper-util"]
    if (len(patched) != 1 or patched[0]["source"] is not None
            or Path(patched[0]["manifest_path"]).resolve().parent != (workspace / http.HYPER_PATH).resolve()):
        raise ValueError("The compiler did not select the reviewed hyper-util reconstruction")
    prior = union_graph(storage, yaml, target)
    graphs = http.check_graphs(cargo, target, packages, review, prior)
    return {"target": target, "lockSha256": sha256(workspace / "Cargo.lock"), "reviewSha256": sha256(STORAGE),
            "mappingInputs": mapping_hashes(), "yamlInputs": yaml_hashes(),
            "yamlReviewSha256": sha256(YAML), "filteredSourceManifestSha256": MANIFEST_SHA256,
            "httpInputs": {p.relative_to(ROOT).as_posix(): sha256(p) for p in http.sources()},
            "graph": graphs["ordinary"]["metadata"], "normalBuildGraph": graphs["ordinary"]["normalBuild"],
            "realtimeGraph": graphs["realtime"], "persistenceNormalBuildGraph": prior, "hyperUtil": hyper,
            "resolutionOnlyPackages": sum("resolution" in p for p in packages),
            "supplementalNotices": notices, "originalNotices": sum(len(p["notices"]) for p in packages),
            "verifiedSourceFiles": {p["name"]: len(p["files"]) for p in manifest["packages"]}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=sorted(json.loads(STORAGE.read_bytes())["target_graphs"]))
    parser.add_argument("--workspace", type=Path, default=ROOT / "rust")
    parser.add_argument("--archive-home", type=Path, help="Cargo cache containing reviewed originals or their pinned kit archives")
    parser.add_argument("--fetch", action="store_true", help="Fetch missing originals for the private source preparation")
    parser.add_argument("--output", type=Path, help="Write the JSON receipt separately from compiler diagnostics")
    args = parser.parse_args()
    env = os.environ.copy()
    env.setdefault("CARGO_HOME", str(ROOT / "artifacts/rust/cargo-home"))
    env["CARGO_HOME"] = str(Path(env["CARGO_HOME"]).resolve())
    result = json.dumps(verify(args.workspace.resolve(), args.target, env, args.fetch,
                               args.archive_home.resolve() if args.archive_home else None), indent=2)
    if args.output:
        args.output.write_text(result + "\n", encoding="utf-8", newline="\n")
    print(result)

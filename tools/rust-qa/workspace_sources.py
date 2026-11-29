"""Verify the product's locked SQLite, JSON and SHA-256 inputs before running build scripts."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import tomllib

from storage.evidence import sha256, target_graph, verify_sources


QA = Path(__file__).resolve().parent
ROOT = QA.parents[1]
REVIEW = QA / "storage/inputs.json"
CRATES_IO = "registry+https://github.com/rust-lang/crates.io-index"
# Locked product subset of the reviewed storage assessment, including inactive dependencies.
PRODUCT_PACKAGES = {
    "bitflags", "block-buffer", "cc", "cfg-if", "cpufeatures", "crypto-common", "digest",
    "fallible-iterator", "fallible-streaming-iterator", "find-msvc-tools", "hybrid-array",
    "itoa", "libc", "libsqlite3-sys", "memchr", "pkg-config", "proc-macro2", "quote", "rusqlite",
    "serde", "serde_core", "serde_derive", "serde_json", "sha2", "shlex", "smallvec", "syn",
    "typenum", "unicode-ident", "vcpkg", "zmij",
}


def verify(workspace, target, env, fetch):
    review = json.loads(REVIEW.read_bytes())
    expected = [p for p in review["packages"] if p["name"] in PRODUCT_PACKAGES]
    lock = workspace / "Cargo.lock"
    locked = {(p["source"], p["name"], p["version"], p["checksum"])
              for p in tomllib.loads(lock.read_text(encoding="utf-8"))["package"] if "source" in p}
    if locked != {(CRATES_IO, p["name"], p["version"], p["archive_sha256"]) for p in expected}:
        raise ValueError("Product Cargo.lock differs from the reviewed storage and JSON archives")
    config = tomllib.loads((workspace / ".cargo/config.toml").read_text(encoding="utf-8"))["env"]
    for key, value in (("LIBSQLITE3_FLAGS", review["sqlite"]["flags"]), ("LIBSQLITE3_SYS_USE_PKG_CONFIG", "0")):
        if config.get(key) != {"value": value, "force": True}:
            raise ValueError(f"Workspace config differs from the reviewed SQLite input for {key}")

    def cargo(*args):
        return subprocess.check_output(["cargo", *args], cwd=workspace, env=env, encoding="utf-8")

    # Unfiltered metadata includes archives for inactive conditional dependencies.
    all_packages = json.loads(cargo("metadata", "--locked" if fetch else "--frozen", "--format-version", "1"))
    metadata = json.loads(cargo("metadata", "--frozen", "--format-version", "1", "--filter-platform", target))
    expected_graph = [p for p in review["target_graphs"][target] if p["name"] in PRODUCT_PACKAGES]
    if target_graph(metadata) != expected_graph:
        raise ValueError("Product package features differ from the reviewed target metadata")

    # Cargo metadata includes serde_core/result from an inactive serde dependency.
    # The original native assessment's normal/build tree and compiler enable only std.
    normal_build = [dict(p, features=["std"]) if p["name"] == "serde_core" else p for p in expected_graph]
    tree = cargo("tree", "--frozen", "--workspace", "--target", target, "--edges", "normal,build",
                 "--prefix", "none", "--no-dedupe", "--format", "{p}|{f}")
    registry_ids = {f"{p['name']} v{p['version']}" for p in expected}
    actual_rows = {line for line in tree.splitlines() if line.partition("|")[0] in registry_ids}
    expected_rows = {f"{p['name']} v{p['version']}|{','.join(p['features'])}" for p in normal_build}
    if actual_rows != expected_rows:
        raise ValueError("Product normal/build features differ from the reviewed native graph")
    with tempfile.TemporaryDirectory() as scratch:
        counts = verify_sources(all_packages, {"packages": expected}, Path(env["CARGO_HOME"]), Path(scratch))
    return {"target": target, "lockSha256": sha256(lock), "reviewSha256": sha256(REVIEW),
            "graph": expected_graph, "normalBuildGraph": normal_build, "verifiedSourceFiles": counts,
            "originalNotices": sum(len(p["notices"]) for p in expected)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=sorted(json.loads(REVIEW.read_bytes())["target_graphs"]))
    parser.add_argument("--workspace", type=Path, default=ROOT / "rust")
    parser.add_argument("--fetch", action="store_true", help="Allow Cargo to fetch missing pinned inputs")
    args = parser.parse_args()
    env = os.environ.copy()
    env.setdefault("CARGO_HOME", str(ROOT / "artifacts/rust/cargo-home"))
    env["CARGO_HOME"] = str(Path(env["CARGO_HOME"]).resolve())
    print(json.dumps(verify(args.workspace.resolve(), args.target, env, args.fetch), indent=2))

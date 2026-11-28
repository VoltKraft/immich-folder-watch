"""Verify the product workspace's locked SQLite sources before compiling any build scripts."""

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
# The bundled rusqlite closure of the reviewed storage assessment.
SQLITE_PACKAGES = {
    "bitflags", "cc", "fallible-iterator", "fallible-streaming-iterator", "find-msvc-tools",
    "libsqlite3-sys", "pkg-config", "rusqlite", "shlex", "smallvec", "vcpkg",
}


def verify(workspace, target, env, fetch):
    review = json.loads(REVIEW.read_bytes())
    expected = [p for p in review["packages"] if p["name"] in SQLITE_PACKAGES]
    lock = workspace / "Cargo.lock"
    locked = {(p["source"], p["name"], p["version"], p["checksum"])
              for p in tomllib.loads(lock.read_text(encoding="utf-8"))["package"] if "source" in p}
    if locked != {(CRATES_IO, p["name"], p["version"], p["archive_sha256"]) for p in expected}:
        raise ValueError("Product Cargo.lock differs from the reviewed SQLite archives")
    config = tomllib.loads((workspace / ".cargo/config.toml").read_text(encoding="utf-8"))["env"]
    for key, value in (("LIBSQLITE3_FLAGS", review["sqlite"]["flags"]), ("LIBSQLITE3_SYS_USE_PKG_CONFIG", "0")):
        if config.get(key) != {"value": value, "force": True}:
            raise ValueError(f"Workspace config differs from the reviewed SQLite input for {key}")

    command = ["cargo", "metadata", "--locked", "--format-version", "1", "--filter-platform", target]
    if not fetch:
        command.append("--offline")
    metadata = json.loads(subprocess.check_output(command, cwd=workspace, env=env))
    expected_graph = [p for p in review["target_graphs"][target] if p["name"] in SQLITE_PACKAGES]
    if target_graph(metadata) != expected_graph:
        raise ValueError("Product SQLite features differ from the reviewed target graph")
    # Reuse the full archive, unpacked file, original notice and native source checks.
    with tempfile.TemporaryDirectory() as scratch:
        counts = verify_sources(metadata, {"packages": expected}, Path(env["CARGO_HOME"]), Path(scratch))
    return {"target": target, "lockSha256": sha256(lock), "reviewSha256": sha256(REVIEW),
            "graph": expected_graph, "verifiedSourceFiles": counts,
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

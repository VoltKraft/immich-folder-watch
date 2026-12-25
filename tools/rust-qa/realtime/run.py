"""Verify reviewed realtime inputs and exercise the real native client on loopback."""

import argparse
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo


HERE = Path(__file__).resolve().parent
QA = HERE.parent
ROOT = QA.parents[1]
WORKSPACE = ROOT / "rust"
sys.path.insert(0, str(QA))
sys.path.insert(0, str(QA / "storage"))
from evidence import relative_member, sha256, verify_archive
import workspace_http
import workspace_sources
import hyper_util_source
from guest import UNIT_TARGETS, compiler_test


def canonical_digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def verify_graph(graph, inputs, metadata, cargo_home):
    canonical = canonical_digest(graph)
    if canonical != inputs["graphs"][graph["target"]]["sha256"]:
        raise ValueError("Resolved target graph does not match the reviewed graph")
    decoders = workspace_http.decoder_packages(workspace_http.DECODERS.read_bytes())
    reviewed = {(p["name"], p["version"]): p for p in [*inputs["packages"], *decoders]}
    sources = {(p["name"], p["version"]): Path(p["manifest_path"]).parent for p in metadata["packages"]
               if p["source"]}
    count = files = notices = rebuilt = 0
    for package in graph["packages"]:
        if not package["source"] and "reconstructedSource" not in package:
            continue
        key = package["name"], package["version"]
        entry = reviewed[key]
        if (entry["archiveSha256"] != package["archiveSha256"] or entry["notices"] != package["notices"]
                or entry["declared"] != package["license"]):
            raise ValueError(f"Reviewed source or notice differs for {key}")
        if "reconstructedSource" in package:
            if key != ("hyper-util", "0.1.21"):
                raise ValueError("Unexpected reconstructed transport input")
            target = hyper_util_source.verify(hyper_util_source.ARCHIVE, hyper_util_source.SOURCE)
            if target != package["reconstructedSource"]:
                raise ValueError("CONNECT metadata source differs from the resolved graph")
            files += target["fileCount"]
            notices += len(target["notices"])
            rebuilt += 1
            continue
        source = sources[key]
        registry = cargo_home / "registry"
        if not source.is_relative_to(registry / "src"):
            raise ValueError("Source is outside the dedicated Cargo registry")
        archive = registry / "cache" / source.parent.name / (source.name + ".crate")
        files += verify_archive(archive, source, entry["archiveSha256"])
        count += 1
        notices += len(entry["notices"])
    if rebuilt != 1:
        raise ValueError("Missing reconstructed CONNECT metadata source")
    return {"canonicalInventorySha256": canonical, "registryPackages": count, "reconstructedPackages": rebuilt,
            "verifiedUnpackedFiles": files, "verifiedNotices": notices}, sources


def retain_transport_notices(output, graph, sources, record):
    """Keep the standalone Cargo notices with every compiler output, including failed trials."""
    texts = {}

    def add(name, path, expected):
        data = path.read_bytes()
        if name in texts or hashlib.sha256(data).hexdigest() != expected:
            raise ValueError(f"Different or repeated transport notice: {name}")
        texts[name] = data

    add("LICENSE", output / "LICENSE", record["sourceFiles"]["LICENSE"])
    for name, digest in record["decoderUpstreamNotices"].items():
        add("upstream-notices/" + name, output / "upstream-notices" / name, digest)
    for package in graph["packages"]:
        if not package["source"] and "reconstructedSource" not in package:
            continue
        key = package["name"], package["version"]
        root = hyper_util_source.SOURCE if "reconstructedSource" in package else sources[key]
        for name, digest in package["notices"].items():
            add(f"crates/{key[0]}-{key[1]}/{name}", root / relative_member(name), digest)

    revision = record["head"]
    project = (f"https://github.com/VoltKraft/immich-folder-watch/tree/{revision}" if revision else
               "No Git revision available. Obtain the exact checkout from the operator.")
    texts["SOURCE.txt"] = (
        "Immich Folder Watch realtime probe (AGPL-3.0-only). See LICENSE. No warranty.\n"
        f"Project sources and build scripts at {project}\n"
        "See tools/rust-qa/realtime/README.md. Compare result.json sourceFiles before building.\n"
        "Use tools/rust-qa/realtime/Cargo.lock and graph.json for versions and archive hashes.\n"
        "Original crates at https://static.crates.io/crates/{name}/{name}-{version}.crate\n"
        "Apply the recorded hyper-util change using the project runner.\n"
        "These notices cover the standalone transport graph, including build dependencies.\n"
        "Check the separate HTTP test workspace, native inputs, tool rights and actual source\n"
        "availability before transferring any copy. This index grants no approval.\n"
    ).encode()
    texts["graph.json"] = (json.dumps(graph, sort_keys=True, indent=2) + "\n").encode()
    buffer = BytesIO()
    with ZipFile(buffer, "w") as archive:
        for name, data in sorted(texts.items()):
            archive.writestr(ZipInfo(name), data, compress_type=ZIP_DEFLATED)
    with (output / "transport-notices.zip").open("xb") as stream:
        stream.write(buffer.getvalue())


def main():
    inputs = json.loads((HERE / "inputs.json").read_text(encoding="utf-8"))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=sorted(inputs["graphs"]))
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--cargo-home", type=Path, default=ROOT / "artifacts/rust/realtime-cargo")
    parser.add_argument("--offline", action="store_true", help="use the already-populated isolated Cargo cache")
    parser.add_argument("--build-only", action="store_true",
                        help="compile the Windows x64 subject and native test executables for the local guest")
    args = parser.parse_args()
    if args.build_only and args.target != "x86_64-pc-windows-msvc":
        parser.error("--build-only requires the Windows x64 compiler host")
    output = args.output.resolve()
    if output.exists() and any(output.iterdir()):
        raise ValueError("Use an empty output directory to keep individual native results separate")
    output.mkdir(parents=True, exist_ok=True)
    target_dir = ROOT / "artifacts/rust/realtime-build" / args.target
    cargo_home = args.cargo_home.resolve()
    env = {k: v for k, v in os.environ.items()
           if not (k.startswith(("CARGO_", "RUSTC_", "RUSTDOC", "RING_"))
                   or k in {"RUSTFLAGS", "RUSTC", "CFLAGS", "CPPFLAGS", "CXXFLAGS", "LDFLAGS"})}
    env.update(CARGO_HOME=str(cargo_home), CARGO_TARGET_DIR=str(target_dir), GIT_OPTIONAL_LOCKS="0")
    manifest = HERE / "Cargo.toml"
    record = {"target": args.target, "lockSha256": sha256(HERE / "Cargo.lock"), "steps": {},
              "sourceFiles": {}, "workflowRun": os.getenv("GITHUB_RUN_ID")}
    if args.build_only:
        record["mode"] = "build-only"
    files = [p for p in HERE.iterdir() if p.is_file()] + list((HERE / "src").rglob("*.rs"))
    for crate in ("ifw-http", "ifw-immich", "ifw-legacy"):
        files.extend((WORKSPACE / "crates" / crate / "src").rglob("*.rs"))
    files.extend(WORKSPACE.glob("crates/*/Cargo.toml"))
    files.extend(WORKSPACE.glob("apps/*/Cargo.toml"))
    files.extend(workspace_sources.yaml_inputs())
    files.extend(workspace_http.sources())
    files.extend([ROOT / "LICENSE", WORKSPACE / "Cargo.toml", WORKSPACE / "Cargo.lock", WORKSPACE / ".cargo/config.toml",
                  WORKSPACE / "toolchain-inputs.json", QA / "workspace_sources.py", QA / "audit-graph.py",
                  QA / "check-toolchain.py", QA / "storage/evidence.py", QA / "storage/inputs.json",
                  QA / "storage/Cargo.toml", QA / "storage/Cargo.lock"])
    for file in sorted(set(files)):
        record["sourceFiles"][file.relative_to(ROOT).as_posix()] = sha256(file)
    revision = subprocess.run(["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True)
    record["head"] = revision.stdout.strip() if revision.returncode == 0 else None
    if record["lockSha256"] != inputs["lockSha256"]:
        raise ValueError("Lockfile does not match the reviewed network profile")

    def step(name, command, timeout=900, cwd=HERE):
        with (output / (name + ".txt")).open("wb") as stream:
            print("Running " + name, flush=True)
            try:
                status = subprocess.run(command, cwd=cwd, env=env, stdout=stream,
                                        stderr=subprocess.STDOUT, timeout=timeout).returncode
            except subprocess.TimeoutExpired:
                status = 124
        record["steps"][name] = status
        if status:
            raise RuntimeError(f"{name} failed ({status}), see {output / (name + '.txt')}")

    try:
        shutil.copyfile(ROOT / "LICENSE", output / "LICENSE")
        original = hyper_util_source.original(cargo_home, fetch=not args.offline)
        record["reconstructedHyperUtil"] = hyper_util_source.reconstruct(original, hyper_util_source.SOURCE)
        shutil.copyfile(original, output / original.name)
        shutil.copyfile(hyper_util_source.PATCH, output / hyper_util_source.PATCH.name)
        shutil.copyfile(hyper_util_source.SOURCE / "LICENSE", output / "hyper-util-0.1.21-LICENSE.txt")
        step("compiler", [sys.executable, QA / "check-toolchain.py", args.target])
        if not args.offline:
            step("fetch", ["cargo", "fetch", "--locked", "--manifest-path", manifest])
        step("inventory", [sys.executable, QA / "audit-graph.py", manifest, args.target, output / "graph.json"])
        metadata = json.loads(subprocess.check_output(
            ["cargo", "metadata", "--frozen", "--format-version", "1", "--manifest-path", manifest], cwd=HERE, env=env))
        graph = json.loads((output / "graph.json").read_text(encoding="utf-8"))
        record["inputs"], sources = verify_graph(graph, inputs, metadata, cargo_home)
        decoders = workspace_http.decoder_packages(workspace_http.DECODERS.read_bytes())
        supplemental = workspace_http.supplemental_notices(decoders)
        workspace_http.retain_notices(output, supplemental)
        record["decoderUpstreamNotices"] = supplemental
        retain_transport_notices(output, graph, sources, record)
        source_args = ["--archive-home", cargo_home, "--output", output / "http-unit-sources.json"]
        if not args.offline:
            source_args.append("--fetch")
        step("http-unit-sources", [sys.executable, "-B", QA / "workspace_sources.py", args.target, *source_args],
             cwd=WORKSPACE)
        http_test = ["cargo", "test", "--frozen", "-p", "ifw-http", "--features", "realtime", "--lib"]
        if args.build_only:
            for name, command, cwd in (("unit", ["cargo", "test", "--frozen"], HERE), ("http-unit", http_test, WORKSPACE)):
                stage = name + "-build"
                step(stage, [*command, "--no-run", "--message-format=json"], cwd=cwd)
                executable = compiler_test((output / (stage + ".txt")).read_bytes(), name)
                shutil.copy2(executable, output / UNIT_TARGETS[name][-1])
        else:
            # rustfmt also visits the product workspace that owns the transport's path dependency.
            step("format", ["cargo", "fmt", "--manifest-path", manifest, "--all", "--check"],
                 cwd=ROOT / "rust")
            step("unit", ["cargo", "test", "--frozen"])
            step("http-unit", http_test, cwd=WORKSPACE)
            step("clippy", ["cargo", "clippy", "--frozen", "--all-targets", "--", "-D", "warnings"])
            step("http-clippy", ["cargo", "clippy", "--frozen", "-p", "ifw-http", "--features", "realtime",
                                 "--all-targets", "--", "-D", "warnings"], cwd=WORKSPACE)
        step("build", ["cargo", "build", "--frozen", "--release"])
        binary = target_dir / "release" / ("ifw-realtime-probe.exe" if os.name == "nt" else "ifw-realtime-probe")
        if os.name == "nt":
            # Replay the compiler's actual executable alongside the installed reference.
            binary = Path(shutil.copy2(binary, output / binary.name))
        if not args.build_only:
            step("access-check", [sys.executable, "-B", HERE / "access_check.py",
                                  "--probe", binary, "--output", output / "access-check.json"])
            step("sessions", [sys.executable, HERE / "verify.py", "--probe", binary, "--output", output / "sessions.json"])
        record["passed"] = True
    finally:
        record.setdefault("passed", False)
        record["outputs"] = {p.name: sha256(p) for p in sorted(output.iterdir()) if p.is_file() and p.name != "result.json"}
        (output / "result.json").write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

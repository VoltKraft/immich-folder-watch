"""Compile the public apply API and trusted transport into one native Linux x64 trial."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib

HERE = Path(__file__).resolve().parent
QA = HERE.parents[1]
ROOT = QA.parents[1]
ARTIFACTS = ROOT / "artifacts/rust"
NETWORK = QA / "realtime"
TARGET = "x86_64-unknown-linux-gnu"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fresh(path):
    path = path.absolute()
    if path != path.resolve() or not path.is_relative_to(ARTIFACTS.resolve()) or path == ARTIFACTS:
        raise ValueError("Use a fresh directory below repository artifacts/rust")
    path.mkdir(mode=0o700)
    return path


def compiler_artifacts(output, name, cwd, cargo_home, target_dir, selection, env):
    env = {**env, "CARGO_HOME": str(cargo_home.resolve()), "CARGO_TARGET_DIR": str(target_dir.resolve())}
    with (output / f"{name}.jsonl").open("xb") as messages, (output / f"{name}.log").open("xb") as log:
        subprocess.run(["cargo", "build", "--frozen", "--release", "--message-format=json", *selection],
                       check=True, env=env, cwd=cwd, stdout=messages, stderr=log)
    return libraries(output / f"{name}.jsonl")


def libraries(messages):
    rows = [json.loads(line) for line in messages.read_bytes().splitlines()]
    if not rows[-1].get("success"):
        raise ValueError("Native compiler did not finish")
    libs, searches, package_libraries = {}, set(), {}
    for record in rows:
        if record["reason"] == "build-script-executed":
            searches.update(record["linked_paths"])
        if record["reason"] == "compiler-artifact":
            for path in map(Path, record["filenames"]):
                if path.suffix in (".rmeta", ".rlib", ".so"):
                    searches.add("dependency=" + str(path.parent))
                if path.suffix == ".rlib":
                    target = record["target"]["name"]
                    libs.setdefault(target, []).append(path)
                    package = tomllib.loads(Path(record["manifest_path"]).read_text())["package"]["name"]
                    package_libraries[package] = target
    return libs, searches, package_libraries


def select(libs, name):
    path, = libs[name]
    return path


def checked_sources():
    paths = {HERE / "subject.rs", HERE / "build.py", ROOT / "rust/Cargo.lock", ROOT / "rust/Cargo.toml",
             ROOT / "rust/.cargo/config.toml", NETWORK / "Cargo.toml", NETWORK / "Cargo.lock"}
    for package in (ROOT / "rust/apps/immich-folder-watch", ROOT / "rust/crates/ifw-immich",
                    ROOT / "rust/crates/ifw-persistence", ROOT / "rust/crates/ifw-legacy",
                    ROOT / "rust/crates/safe-fs", NETWORK, QA / "yaml"):
        paths.add(package / "Cargo.toml")
        paths.update(p for p in (package / "src").rglob("*") if p.is_file())
    return {str(p.relative_to(ROOT)): digest(p) for p in sorted(paths)}


def review_graphs(output, product_home, transport_home, env):
    product_env = {**env, "CARGO_HOME": str(product_home.resolve())}
    with (output / "product-sources.json").open("xb") as stream:
        subprocess.run([sys.executable, "-B", QA / "workspace_sources.py", TARGET], check=True,
                       cwd=ROOT, env=product_env, stdout=stream)
    transport_env = {**env, "CARGO_HOME": str(transport_home.resolve())}
    inventory = output / "transport-graph.json"
    with (output / "transport-audit.log").open("xb") as stream:
        subprocess.run([sys.executable, "-B", QA / "audit-graph.py", NETWORK / "Cargo.toml", TARGET, inventory],
                       check=True, cwd=NETWORK, env=transport_env, stdout=stream)
    # Use the same package archive, notice and reconstructed-source checks as the native assessment.
    sys.path.insert(0, str(NETWORK))
    spec = importlib.util.spec_from_file_location("native_realtime_review", NETWORK / "run.py")
    review = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(review)
    metadata = json.loads(subprocess.check_output(["cargo", "metadata", "--frozen", "--format-version", "1"],
                                                  cwd=NETWORK, env=transport_env))
    return review.verify_graph(json.loads(inventory.read_bytes()), json.loads((NETWORK / "inputs.json").read_bytes()),
                               metadata, transport_home.resolve())


def build(args):
    output = fresh(args.output)
    sdk = ARTIFACTS / "toolchain/bin"
    env = {**os.environ, "PATH": str(sdk) + os.pathsep + os.environ["PATH"], "CCACHE_DIR": str(output / "ccache")}
    with (output / "toolchain.log").open("xb") as log:
        subprocess.run([sys.executable, "-B", QA / "check-toolchain.py", TARGET], check=True, env=env, stdout=log)
    if digest(NETWORK / "Cargo.lock") != json.loads((NETWORK / "inputs.json").read_bytes())["lockSha256"]:
        raise ValueError("The realtime lock differs from its reviewed graph")

    # Give independently reviewed copies of transitive crates distinct rustc
    # metadata: directory and registry sources can share a Cargo filename but
    # contain different source paths. The extra metadata selects no code or features.
    inputs = checked_sources()
    review = review_graphs(output, args.product_cargo_home, args.transport_cargo_home, env)
    product_env = {**env, "CARGO_ENCODED_RUSTFLAGS": "-Cmetadata=ifw_apply_connection_product"}
    product, product_paths, _ = compiler_artifacts(
        output, "product", ROOT / "rust", args.product_cargo_home, args.product_target or output / "product-target",
        ["-p", "immich-folder-watch", "--lib"], product_env)
    network, network_paths, network_packages = compiler_artifacts(
        output, "transport", NETWORK, args.transport_cargo_home, args.transport_target or output / "transport-target",
        ["--bin", "ifw-realtime-probe"], env)
    manifest = tomllib.loads((NETWORK / "Cargo.toml").read_text())
    direct = {*manifest["dependencies"], *manifest["target"]['cfg(target_os = "linux")']["dependencies"]}
    network_names = {network_packages[name] for name in direct} | {manifest["lib"]["name"]}
    first_party = ("immich_folder_watch", "ifw_immich", "ifw_persistence", "safe_fs")
    # The two isolated Cargo graphs each have an ifw-immich crate. Both callers
    # must use the exact crate instance that defines the app's GetTransport trait.
    externs = {name: select(network, name) for name in network_names - {"ifw_immich"}}
    externs.update({name: select(product, name) for name in first_party})

    source = output / "transport-source"
    shutil.copytree(NETWORK / "src", source)
    if any(digest(source / path.relative_to(NETWORK / "src")) != inputs[str(path.relative_to(ROOT))]
           for path in (NETWORK / "src").rglob("*.rs")):
        raise ValueError("Original transport source copy changed")
    with (source / "main.rs").open("ab") as stream:
        stream.write(b"\n#[cfg(test)]\nmod apply_connection;\n")
    shutil.copyfile(HERE / "subject.rs", source / "apply_connection.rs")

    executable = output / "apply-connection"
    command = [str(sdk / "rustc"), "--edition=2024", "--test", "--crate-name", "ifw_apply_connection_trial",
               "-C", "opt-level=3", str(source / "main.rs"), "-o", str(executable)]
    for name, path in sorted(externs.items()):
        command.extend(["--extern", f"{name}={path}"])
    for search in sorted(product_paths | network_paths):
        command.extend(["-L", search])
    (output / "link-command.json").write_text(json.dumps(command) + "\n")
    with (output / "link.log").open("xb") as log:
        subprocess.run(command, check=True, cwd=ROOT, env={**env, "IFW_QA_ARTIFACT_ROOT": str(ARTIFACTS)},
                       stdout=log, stderr=subprocess.STDOUT)
    if inputs != checked_sources():
        raise ValueError("A first-party compiler input changed during the build")
    result = {"target": TARGET, "programSha256": digest(executable), "firstPartySources": inputs,
              "externs": {n: {"filename": p.name, "sha256": digest(p)} for n, p in externs.items()},
              "originalTransportImmich": digest(select(network, "ifw_immich")),
              "sourceReviews": {"product": digest(output / "product-sources.json"), "transport": review},
              "productMetadata": "ifw_apply_connection_product",
              "productCompiler": digest(output / "product.jsonl"), "transportCompiler": digest(output / "transport.jsonl"),
              "toolchain": digest(output / "toolchain.log"), "linkCommand": command}
    (output / "build.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n")
    print(executable, result["programSha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--product-cargo-home", type=Path, required=True)
    parser.add_argument("--transport-cargo-home", type=Path, required=True)
    parser.add_argument("--product-target", type=Path, help="Existing product build cache")
    parser.add_argument("--transport-target", type=Path, help="Existing transport build cache")
    build(parser.parse_args())

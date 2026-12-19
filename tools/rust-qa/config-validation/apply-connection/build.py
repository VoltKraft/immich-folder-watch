"""Build the ordinary application integration test with its native Cargo workspace."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

HERE = Path(__file__).resolve().parent
QA = HERE.parents[1]
ROOT = QA.parents[1]
ARTIFACTS = ROOT / "artifacts/rust"
SUBJECT = ROOT / "rust/apps/immich-folder-watch/tests/native_http.rs"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def fresh(path, *, external=False):
    path = path if external else path.absolute()
    if not path.is_absolute() or path != path.resolve():
        raise ValueError("Use an absolute output directory through its real parent")
    if not external and (not path.is_relative_to(ARTIFACTS) or path == ARTIFACTS):
        raise ValueError("Use a fresh directory below repository artifacts/rust")
    path.mkdir(mode=0o700)
    return path


def checked_sources():
    workspace = ROOT / "rust"
    inputs = {workspace / "Cargo.toml", workspace / "Cargo.lock", workspace / ".cargo/config.toml",
              workspace / "toolchain-inputs.json", SUBJECT}
    for crate in ("apps/immich-folder-watch", "crates/ifw-http", "crates/ifw-immich",
                  "crates/ifw-persistence", "crates/ifw-legacy", "crates/safe-fs", "../tools/rust-qa/yaml"):
        package = (workspace / crate).resolve()
        inputs.add(package / "Cargo.toml")
        inputs.update(path for path in (package / "src").rglob("*") if path.is_file())
    return {path.relative_to(ROOT).as_posix(): digest(path) for path in sorted(inputs)}


def build(args):
    out = fresh(args.output)
    env = os.environ.copy()
    sdk = ARTIFACTS / "toolchain/bin"
    if sdk.is_dir():
        env["PATH"] = str(sdk) + os.pathsep + env["PATH"]
    if args.product_cargo_home:
        env["CARGO_HOME"] = str(args.product_cargo_home.resolve())
    env.setdefault("CARGO_HOME", str(ARTIFACTS / "cargo-home"))
    target = next(line.removeprefix("host: ") for line in
                  subprocess.check_output(["rustc", "-vV"], text=True, env=env).splitlines() if line.startswith("host: "))
    if args.product_target:
        env["CARGO_TARGET_DIR"] = str(args.product_target.resolve())
    env.setdefault("CARGO_TARGET_DIR", str(ARTIFACTS / "build" / target))
    with (out / "toolchain.log").open("xb") as log:
        subprocess.run([sys.executable, "-B", QA / "check-toolchain.py", target], check=True, env=env, stdout=log)
    review = out / "workspace-sources.json"
    if args.source_receipt:
        shutil.copyfile(args.source_receipt, review)
    else:
        with review.open("xb") as stream:
            subprocess.run([sys.executable, "-B", QA / "workspace_sources.py", target], check=True,
                           cwd=ROOT, env=env, stdout=stream)
    src = json.loads(review.read_bytes())
    if src["target"] != target or src["lockSha256"] != digest(ROOT / "rust/Cargo.lock"):
        raise ValueError("The workspace source receipt differs from the selected target or Cargo.lock")

    sources = checked_sources()
    selection = ["cargo", "test", "--frozen", "-p", "immich-folder-watch", "--test", "native_http",
                 "--no-run", "--message-format=json"]
    messages = out / "compiler.jsonl"
    with messages.open("xb") as stream, (out / "compiler.log").open("xb") as log:
        subprocess.run(selection, check=True, cwd=ROOT / "rust", env=env, stdout=stream, stderr=log)
    records = (json.loads(line) for line in messages.read_bytes().splitlines())
    binary, = [Path(row["executable"]) for row in records if row["reason"] == "compiler-artifact"
               and row["target"]["kind"] == ["test"] and Path(row["target"]["src_path"]).resolve() == SUBJECT
               and row["target"]["name"] == "native_http" and row["profile"]["test"] and row.get("executable")]
    if sources != checked_sources():
        raise ValueError("A first-party compiler input changed during the build")
    result = {"target": target, "program": str(binary.resolve()), "programSha256": digest(binary),
              "firstPartySources": sources, "workspaceSources": digest(review),
              "compiler": digest(messages), "command": selection, "toolchain": digest(out / "toolchain.log")}
    (out / "build.json").write_text(json.dumps(result, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(binary, result["programSha256"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--source-receipt", type=Path, help="Same build's verified workspace_sources.py receipt")
    parser.add_argument("--product-cargo-home", type=Path, help="Override CARGO_HOME")
    parser.add_argument("--product-target", type=Path, help="Override CARGO_TARGET_DIR")
    # The original CLI accepted a second transport Cargo home and build cache.
    parser.add_argument("--transport-cargo-home", type=Path, help=argparse.SUPPRESS)
    parser.add_argument("--transport-target", type=Path, help=argparse.SUPPRESS)
    build(parser.parse_args())

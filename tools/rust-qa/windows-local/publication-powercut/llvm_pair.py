"""Cross-build or check the two Windows publication examples without running either image."""
import argparse
from functools import cache
import hashlib
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
import tempfile
import tomllib
from zipfile import ZipFile, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
TARGET = "x86_64-pc-windows-gnullvm"
HOST = "x86_64-unknown-linux-gnu"
FORMAT = "ifw-publication-gnullvm-v1"
FIXTURE = "rust/tests/fixtures/legacy/windows/sqlite/insensitive.expected.json"
EXAMPLES = {"initialize_profile": "crates/ifw-persistence", "storage_startup": "apps/immich-folder-watch"}
MANIFEST = "storage-build.json"
SOURCES = "workspace-sources.json"


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


@cache
def workspace():
    # Use the same toolchain pins and AMD64 UCRT checks as the offline workspace harnesses.
    previous = sys.path.copy()
    try:
        return runpy.run_path(str(HERE.parent / "workspace.py"))
    finally:
        sys.path[:] = previous


def git(root, *args):
    return subprocess.check_output(["git", "--no-replace-objects", "--no-optional-locks", *args],
                                   cwd=root, env=dict(os.environ, GIT_NO_LAZY_FETCH="1", GIT_ALLOW_PROTOCOL=""))


def sources(root, revision):
    require(re.fullmatch("[0-9a-f]{40}", revision), "Expected a full product commit")
    require(git(root, "rev-parse", revision + "^{commit}").decode().strip() == revision, "Missing product commit")
    paths = ["rust/Cargo.lock", "rust/Cargo.toml", "rust/toolchain-inputs.json", FIXTURE]
    for name, owner in EXAMPLES.items():
        paths.extend([f"rust/{owner}/Cargo.toml", f"rust/{owner}/examples/{name}.rs"])
    return {path: git(root, "cat-file", "blob", revision + ":" + path) for path in paths}


def check_stream(raw, name, originals):
    version = tomllib.loads(originals["rust/Cargo.toml"].decode())["workspace"]["package"]["version"]
    rows = [json.loads(line) for line in raw.splitlines()]
    require(rows and rows[-1] == {"reason": "build-finished", "success": True}, "Incomplete Cargo stream")
    programs = [r for r in rows if r.get("executable")]
    require(len(programs) == 1, "Expected one release example")
    row = programs[0]
    target, profile = row["target"], row["profile"]
    owner = Path(row["manifest_path"]).parent
    image = Path(row["executable"])
    require(row["reason"] == "compiler-artifact" and owner.is_absolute()
            and owner.as_posix().endswith("/rust/" + EXAMPLES[name])
            and row["manifest_path"] == str(owner / "Cargo.toml")
            and row["package_id"] == "path+" + owner.as_uri() + "#" + version
            and target["kind"] == ["example"] and target["crate_types"] == ["bin"] and target["name"] == name
            and target["src_path"] == str(owner / "examples" / (name + ".rs"))
            and profile["test"] is False and profile["debug_assertions"] is False and profile["opt_level"] == "3"
            and image.is_absolute() and image.parts[-4:] == (TARGET, "release", "examples", name + ".exe")
            and str(image) in row["filenames"], "Unexpected Cargo release artifact " + name)
    return image


def manifest(revision, originals, version, files):
    toolchain = json.loads(originals["rust/toolchain-inputs.json"])
    require({"host: " + HOST, "commit-hash: " + toolchain["commit"], "release: " + toolchain["version"]}
            <= set(version.splitlines()), "Different Rust compiler or host")
    review = json.loads(files[SOURCES])
    require(review["target"] == HOST and review["lockSha256"] == sha(originals["rust/Cargo.lock"])
            and review["filteredSourceManifestSha256"] ==
            "8b43400a9b4ff6882ab8ffdc9fc49aacc357d1c34d4f7023f4e285199a7e9937",
            "Different offline workspace source review")
    for name in EXAMPLES:
        check_stream(files[name + ".jsonl"], name, originals)
    return dict(format=FORMAT, revision=revision, target=TARGET, rustc=version, gnullvm=workspace()["llvm_inputs"](),
                inputs={k: sha(v) for k, v in originals.items()}, files={k: sha(v) for k, v in files.items()})


def encode(record):
    return (json.dumps(record, sort_keys=True, indent=2) + "\n").encode()


def verify(revision, archive, expected, *, root=ROOT, fixture=None):
    """Bind the caller's independent archive pin to both Cargo streams, original tree and images."""
    originals = sources(root, revision)
    if fixture is not None:
        require(originals[FIXTURE] == fixture, "Candidate differs from the measured Windows fixture")
    require(re.fullmatch("[0-9a-f]{64}", expected), "Expected an independent archive SHA-256")
    with archive.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == expected, "Different LLVM pair ZIP")
        stream.seek(0)
        names = [SOURCES, *(name + suffix for name in EXAMPLES for suffix in (".jsonl", ".exe"))]
        with ZipFile(stream) as z:
            require(sorted(z.namelist()) == sorted([MANIFEST, *names]), "Unexpected LLVM archive inventory")
            raw = z.read(MANIFEST)
            record = json.loads(raw)
            files = {k: z.read(k) for k in names}
    require(raw == encode(manifest(revision, originals, record["rustc"], files)), "Different LLVM compiler receipt")
    programs = {name + ".exe": files[name + ".exe"] for name in EXAMPLES}
    with tempfile.TemporaryDirectory() as tmp:
        for name, data in programs.items():
            require(data.startswith(b"MZ"), "Invalid Windows image " + name)
            path = Path(tmp) / name
            path.write_bytes(data)
            workspace()["check_llvm_image"](path)
    return programs, raw


def select(revision, archive, expected, media, fixture):
    programs, raw = verify(revision, archive, expected, fixture=fixture)
    for name, data in programs.items():
        (media / name).write_bytes(data)
    (media / MANIFEST).write_bytes(raw)
    return ({k: sha(v) for k, v in programs.items()},
            dict(revision=revision, buildArchive=expected, compilerTarget=TARGET, compilerManifest=sha(raw)))


def build(revision, project, inputs, work, archive):
    originals = sources(project, revision)

    def checkout():
        require(git(project, "rev-parse", "HEAD").decode().strip() == revision
                and not git(project, "status", "--porcelain"), "Use a clean checkout of the exact product")
        require(all((project / k).read_bytes() == data for k, data in originals.items()), "Different product sources")

    checkout()
    require(not archive.exists() and not archive.is_symlink() and not re.search(r"[\s,]", str(work) + str(project)),
            "Supply a fresh archive and space-free private work and project paths")
    pins = workspace()["llvm_inputs"]()
    require(digest(inputs / "llvm.tar.xz") == pins["toolchainSha256"]
            and digest(inputs / "x86_64.tar.xz") == pins["stdSha256"], "Unexpected LLVM or Rust target archive")
    work.mkdir(mode=0o700, exist_ok=False)
    llvm, sysroot, home = work / "llvm", work / "sysroot", work / "home"
    for folder in (llvm, sysroot, home):
        folder.mkdir()
    subprocess.run(["tar", "-xJf", inputs / "llvm.tar.xz", "--strip-components=1", "-C", llvm], check=True)
    subprocess.run(["tar", "-xJf", inputs / "x86_64.tar.xz", "--strip-components=2", "-C", sysroot,
                    "--wildcards", "*/rust-std-*/lib/rustlib/*"], check=True)
    require(digest(llvm / "bin/lld") == pins["linkerSha256"], "Different LLVM linker")
    host = project / "artifacts/rust/toolchain/bin"
    qa = project / "tools/rust-qa"
    cc = llvm / "bin/x86_64-w64-mingw32-clang"
    flags = (f"--sysroot={sysroot} -Cdebuginfo=0 --remap-path-prefix={project}=/ifw/source "
             f"--remap-path-prefix={work}/target=/ifw/cargo-target -Clink-arg=-Wl,-s,--no-insert-timestamp,--build-id=none")
    env = dict(PATH=f"{host}:/usr/bin:/bin:{llvm}/bin", HOME=str(home), LC_ALL="C.UTF-8",
               CARGO_NET_OFFLINE="true", CARGO_HOME=str(home / "cargo"), CARGO_TARGET_DIR=str(work / "target"),
               CARGO_BUILD_JOBS="2", CARGO_INCREMENTAL="0", CC_x86_64_pc_windows_gnullvm=str(cc),
               AR_x86_64_pc_windows_gnullvm=str(llvm / "bin/x86_64-w64-mingw32-ar"),
               CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_LINKER=str(cc), CARGO_TARGET_X86_64_PC_WINDOWS_GNULLVM_RUSTFLAGS=flags)
    subprocess.run([sys.executable, "-IB", qa / "check-toolchain.py", HOST], cwd=project, env=env, check=True)
    version = subprocess.check_output(["rustc", "-vV"], text=True, env=env)
    subprocess.run([sys.executable, "-B", qa / "workspace_sources.py", HOST, "--output", work / SOURCES],
                   cwd=project, env=env, stdout=subprocess.DEVNULL, check=True)
    files = {SOURCES: (work / SOURCES).read_bytes()}
    for name, owner in EXAMPLES.items():
        raw = subprocess.check_output([host / "cargo", "build", "--frozen", "--release", "--target", TARGET,
                                       "-p", Path(owner).name, "--example", name, "--message-format=json-render-diagnostics"],
                                      cwd=project / "rust", env=env)
        image = work / "target" / TARGET / "release/examples" / (name + ".exe")
        require(check_stream(raw, name, originals) == image, "Unexpected output path")
        files[name + ".jsonl"], files[name + ".exe"] = raw, image.read_bytes()
    receipt = manifest(revision, originals, version, files)
    checkout()
    with ZipFile(archive, "x", ZIP_DEFLATED) as z:
        for key, data in files.items():
            z.writestr(key, data)
        z.writestr(MANIFEST, encode(receipt))
    pin = digest(archive)
    verify(revision, archive, pin, root=project)
    print(pin, archive)


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser(description=__doc__)
    modes = cli.add_subparsers(dest="action", required=True)
    make = modes.add_parser("build")
    make.add_argument("revision")
    for key in ("project", "inputs", "work", "archive"):
        make.add_argument(key, type=Path)
    check = modes.add_parser("verify")
    check.add_argument("revision")
    check.add_argument("archive", type=Path)
    check.add_argument("sha256")
    args = cli.parse_args()
    if args.action == "build":
        build(args.revision, args.project.resolve(), args.inputs.resolve(), args.work.absolute(), args.archive)
    else:
        images, _ = verify(args.revision, args.archive, args.sha256)
        print(json.dumps({name: sha(data) for name, data in images.items()}, indent=2))

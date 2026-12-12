"""Prepare or exercise the Rust rewrite in a Linux x64 development checkout."""
import argparse
import json
import os
from pathlib import Path
import platform
import runpy
import shutil
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / "tools/rust-qa"
CACHE = ROOT / "artifacts/rust"
BUILD = CACHE / "codex-cloud"
BIN = CACHE / "toolchain/bin"
TARGET = "x86_64-unknown-linux-gnu"


def run(*command, cwd=ROOT, **kwargs):
    print("+", *command, flush=True)
    subprocess.run(command, cwd=cwd, check=True, **kwargs)


def python(script, *args, **kwargs):
    run(sys.executable, "-B", QA / script, *args, **kwargs)


def prepare(action):
    fetch = action == "setup"
    if sys.platform != "linux" or platform.machine() != "x86_64" or sys.version_info < (3, 11):
        sys.exit("Use Linux x64 with Python 3.11 or newer.")
    required = ["bash", "git", "cc", "c++", "ar", "pkg-config", "openssl", "stat"]
    if fetch:
        required.extend(["curl", "tar", "xz", "sha256sum"])
    missing = [name for name in required if not shutil.which(name)]
    if missing:
        sys.exit("Missing tools (see docs/rust/codex-cloud.md): " + ", ".join(missing))
    BUILD.mkdir(parents=True, exist_ok=True)
    # Match the native build path and keep assertions in the Python fixtures active.
    os.environ.pop("CARGO_BUILD_TARGET", None)
    os.environ.pop("PYTHONOPTIMIZE", None)
    os.environ.update(PATH=str(BIN) + os.pathsep + os.environ["PATH"],
                      RUSTC=str(BIN / "rustc"), CARGO_HOME=str(CACHE / "cargo-home"),
                      CARGO_NET_OFFLINE="true", CARGO_TARGET_DIR=str(BUILD / "worker"),
                      PYTHONDONTWRITEBYTECODE="1")
    os.environ.setdefault("CARGO_BUILD_JOBS", "2")
    os.environ.setdefault("CARGO_PROFILE_DEV_DEBUG", "0")
    installed = all((BIN / name).is_file() for name in ("cargo", "rustc", "cargo-fmt", "cargo-clippy"))
    if fetch and installed:
        installed = subprocess.run([sys.executable, QA / "check-toolchain.py", TARGET],
                                   stdout=subprocess.DEVNULL).returncode == 0
    if fetch and not installed:
        run("bash", QA / "install-toolchain.sh", TARGET)
    elif not installed:
        sys.exit("Run python3 tools/codex-cloud/ifw.py setup in the repository first.")
    python("check-toolchain.py", TARGET)
    python("workspace_sources.py", TARGET, *(["--fetch"] if fetch else []),
           "--output", BUILD / "sources.json", stdout=subprocess.DEVNULL)
    if action == "worker":
        return None
    # Use precisely the same lock, compiler-tree and font checks as the analysis build.
    stage = runpy.run_path(str(ROOT / "tools/codeql-rust/stage.py"))
    registry, _, receipt = stage["prepare_gui"](fetch)
    print("Verified GUI registry", receipt, flush=True)
    return registry


def gui(registry, command, *args, manifest="rust/desktop/Cargo.toml"):
    # Start outside rust/ so Cargo cannot inherit the worker-only hyper-util patch.
    run("cargo", command, "--frozen", "--manifest-path", manifest,
        "--config", 'source.crates-io.replace-with="reviewed-gui"',
        "--config", "source.reviewed-gui.directory=" + json.dumps(str(registry)),
        *args, stdout=subprocess.DEVNULL if command == "metadata" else None,
        env=dict(os.environ, CARGO_TARGET_DIR=str(BUILD / "desktop")))


def fixture_parent():
    # The worker deliberately declines to record file generations on OverlayFS.
    # Keep compiler scratch files off small, often noexec /dev/shm mounts.
    for path in (tempfile.gettempdir(), "/dev/shm"):
        if os.access(path, os.W_OK | os.X_OK) and not any(c.isspace() for c in path):
            kind = subprocess.check_output(["stat", "-f", "-c", "%T", path], text=True).strip()
            if kind in {"tmpfs", "ext2/ext3", "btrfs", "xfs"}:
                print("Test filesystem:", path, kind, flush=True)
                return path
    sys.exit("Set TMPDIR to a short writable path without spaces on tmpfs, ext4, Btrfs or XFS.")


def worker_tests(home, *args):
    env = dict(os.environ, CARGO_TARGET_X86_64_UNKNOWN_LINUX_GNU_RUNNER=f"env TMPDIR={home}")
    run("cargo", "test", "--frozen", "-p", "immich-folder-watch", *args, cwd=ROOT / "rust", env=env)


def tests(registry, home):
    worker = ROOT / "rust"
    run("cargo", "fmt", "--all", "--check", cwd=worker)
    run("cargo", "clippy", "--frozen", "--workspace", "--all-targets", "--", "-D", "warnings", cwd=worker)
    # Keep the large SQLite fixtures on disk even when the worker needs a small tmpfs.
    # The excluded app normally enables the HTTP realtime tests via feature unification.
    run("cargo", "test", "--frozen", "--workspace", "--exclude", "immich-folder-watch",
        "--features", "ifw-http/realtime", cwd=worker)
    worker_tests(home)
    gui(registry, "test")
    gui(registry, "test", manifest="tools/rust-qa/desktop-consumer/Cargo.toml")
    # The workspace ignores the native HTTP cases until their private TLS peer is ready.
    tls = "config-validation/apply-connection"
    trial = Path(tempfile.mkdtemp(prefix="tls-", dir=BUILD))
    python(f"{tls}/build.py", "--output", trial / "build", "--source-receipt", BUILD / "sources.json")
    python(f"{tls}/check.py", "--build", trial / "build", "--output", trial / "trusted")
    python(f"{tls}/check.py", "--build", trial / "build", "--system-untrusted", "--output", trial / "refused")
    shutil.rmtree(trial)
    run("cargo", "build", "--frozen", "-p", "immich-folder-watch", "--bin", "immich-folder-watch-worker", cwd=worker)
    binary = BUILD / "worker/debug/immich-folder-watch-worker"
    # These peers need disk space for the download reserve, but no desktop log service.
    for script, args in (("accepted_clock", ["--expected", "atomic"]), ("download_order", [])):
        with (BUILD / f"{script}.json").open("wb") as report:
            python(f"prototype/{script}.py", binary, *args, stdout=report)
        print(f"{script} passed. Report: {report.name}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["setup", "check", "test", "worker", "desktop"])
    parser.add_argument("args", nargs=argparse.REMAINDER, help="Cargo test arguments for worker or desktop")
    args = parser.parse_args()
    if args.args and args.action not in ("worker", "desktop"):
        parser.error("Only worker and desktop take extra arguments")
    registry = prepare(args.action)
    if args.action == "setup":
        gui(registry, "metadata", "--format-version", "1")
        print("Setup complete. Run the offline check or test command.")
        return
    parent = fixture_parent() if args.action in ("worker", "test") else None
    with tempfile.TemporaryDirectory(prefix="ifw-", dir=parent) as home:
        os.environ.update(HOME=home, XDG_CONFIG_HOME=home + "/config", XDG_DATA_HOME=home + "/data",
                          XDG_CACHE_HOME=home + "/cache", XDG_STATE_HOME=home + "/state",
                          XDG_RUNTIME_DIR=home)
        if args.action == "worker":
            worker_tests(home, *args.args)
        elif args.action == "desktop":
            gui(registry, "test", *args.args)
        else:
            python("workspace-boundaries/check.py", TARGET, "--output", BUILD / "boundaries.json")
            if args.action == "check":
                run("cargo", "check", "--frozen", "--workspace", "--all-targets", cwd=ROOT / "rust")
                gui(registry, "check", "--all-targets")
            else:
                tests(registry, home)


if __name__ == "__main__":
    main()

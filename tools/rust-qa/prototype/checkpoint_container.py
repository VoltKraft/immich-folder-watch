"""Run checkpoint_deletion.py --repair-dates on a separate Linux x64 inotify quota.

Pass the packaged worker, the .NET 10.0.12 host, its ICU library and a Release StorageReadback.dll.
The pinned local Docker image runs the observer and three .NET readbacks on
loopback. Only the input hashes and JSON report leave the disposable filesystem.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
IMAGE = runpy.run_path(str(HERE / "native_watch_container.py"))["IMAGE"]
VERSION = "10.0.12"
SCRIPTS = ("checkpoint_deletion.py", "checkpoint.py", "checkpoint_dates.py", "sync_flow.py")


def stage(payload, worker, dotnet, reader, icu):
    """Copy just the harness, worker, framework and Linux x64 reader inputs before relabeling."""
    inputs = {}

    def copy(source, name, executable=False):
        target = payload / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        target.chmod(0o555 if executable else 0o444)
        with target.open("rb") as stream:
            inputs[str(name)] = hashlib.file_digest(stream, "sha256").hexdigest()

    copy(worker, "worker", True)
    for name in SCRIPTS:
        copy(HERE / name, name)
    copy(dotnet, "runtime/dotnet", True)
    # The pinned Python image has no ICU. Retain the host reader's globalization behavior.
    for kind in ("uc", "data", "i18n"):
        library = icu.with_name(icu.name.replace("icuuc", "icu" + kind))
        copy(library, Path("icu") / library.name)
    copy(dotnet.parent / f"host/fxr/{VERSION}/libhostfxr.so", f"runtime/host/fxr/{VERSION}/libhostfxr.so")
    framework = Path("shared/Microsoft.NETCore.App") / VERSION
    for source in (dotnet.parent / framework).iterdir():
        if source.is_file():
            copy(source, Path("runtime") / framework / source.name)
    for source in reader.parent.glob("*.dll"):
        copy(source, Path("reader") / source.name)
    for name in ("StorageReadback.deps.json", "StorageReadback.runtimeconfig.json",
                 "runtimes/linux-x64/native/libe_sqlite3.so"):
        copy(reader.parent / name, Path("reader") / name)
    # The observer UID needs traversal even when the host uses umask 077.
    for directory in [payload, *payload.rglob("*")]:
        if directory.is_dir():
            directory.chmod(0o755)
    return inputs


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    parser.add_argument("--dotnet", type=Path, required=True)
    parser.add_argument("--icu", type=Path, required=True, help="Host SONAME path, e.g. /usr/lib64/libicuuc.so.78")
    parser.add_argument("--reader", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True, help="New private report directory")
    args = parser.parse_args()
    if args.reader.name != "StorageReadback.dll":
        parser.error("Use StorageReadback.dll from the shipping comparison.")
    if not re.fullmatch(r"libicuuc\.so\.[0-9]+", args.icu.name):
        parser.error("Supply the versioned libicuuc SONAME alongside the matching data and i18n libraries.")
    args.output.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(prefix="ifw-checkpoint-") as private:
        payload = Path(private) / "trial"
        inputs = stage(payload, args.worker, args.dotnet.resolve(strict=True), args.reader.resolve(strict=True), args.icu)
        receipt = dict(image=IMAGE, uid=65532, inputs=inputs)
        (args.output / "inputs.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
        # A download requires 1 GiB of free space. The RAM limit still applies to allocated pages.
        run = subprocess.run([
            "docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
            "--user", "65532:65532", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--memory=512m", "--cpus=1", "--pids-limit=96", "--env", "HOME=/tmp",
            "--env", "LD_LIBRARY_PATH=/trial/icu",
            "--tmpfs", "/tmp:rw,nodev,nosuid,noexec,size=1536m,mode=1777",
            "--volume", f"{payload}:/trial:ro,Z", IMAGE,
            "timeout", "240", "python", "-IB", "/trial/checkpoint_deletion.py", "/trial/worker",
            "--dotnet", "/trial/runtime/dotnet", "--reader", "/trial/reader/StorageReadback.dll",
            "--repair-dates", "--output", "/tmp/checkpoint",
        ], capture_output=True, timeout=270)
        if run.returncode:
            # Keep fixture locations for diagnosis without copying worker errors or profile contents.
            locations = re.findall(r'File "/trial/([a-z_]+\.py)", line (\d+)', run.stderr.decode(errors="replace"))
            failure = dict(exit=run.returncode, frames=locations)
            (args.output / "failure.json").write_text(json.dumps(failure, indent=2) + "\n")
            raise RuntimeError(f"Checkpoint container exited with status {run.returncode} at {locations}")
        result = json.loads(run.stdout)
        if result["workerSha256"] != inputs["worker"] or result["dotnetSha256"] != inputs["runtime/dotnet"]:
            raise ValueError("Unexpected checkpoint binaries")
        for generation in [*result["generations"], result["dateRepair"]["generation"]]:
            readback = generation["shippingReadback"]
            if (readback["readerSha256"] != inputs["reader/StorageReadback.dll"]
                    or readback["coreSha256"] != inputs["reader/ImmichFolderWatch.Core.dll"]
                    or readback["runtime"] != VERSION):
                raise ValueError("Unexpected shipping reader or runtime")
        (args.output / "result.json").write_bytes(run.stdout)


if __name__ == "__main__":
    main()

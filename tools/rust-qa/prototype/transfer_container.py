"""Replay the eight NTFS transfer fixtures with the packaged Linux worker on a separate inotify quota."""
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
OBSERVER = HERE.parent / "windows-local/desktop-connection/ntfs_transfers.py"
ENTRY = """import json, os, sys, tempfile
from pathlib import Path
sys.path.insert(0, "/trial")
import ntfs_transfers
if os.getuid() != 65532 or os.getgid() != 65532:
    raise RuntimeError("Unexpected transfer observer identity")
reports, errors = {}, {}
with tempfile.TemporaryDirectory(dir="/tmp") as work:
    ntfs_transfers.exercise(Path(work), Path("/trial/worker"), os.environ.copy(), reports, errors)
print(json.dumps([reports, errors]))
"""


def stage(payload, worker):
    """Keep package files and the checkout outside the read-only, relabeled bind mount."""
    inputs = {}

    def copy(source, name):
        target = payload / name
        shutil.copyfile(source, target)
        target.chmod(0o555 if name == "worker" else 0o444)
        with target.open("rb") as stream:
            inputs[name] = hashlib.file_digest(stream, "sha256").hexdigest()

    payload.mkdir()
    copy(worker.with_name("REVISION.txt"), "REVISION.txt")
    revision = (payload / "REVISION.txt").read_text("ascii").strip()
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Expected a full package revision.")
    copy(worker, "worker")
    copy(OBSERVER, OBSERVER.name)
    observer = runpy.run_path(str(payload / OBSERVER.name))
    for name in (*observer["SCRIPTS"], "worker_flow.py", "sync_flow.py"):
        copy(HERE / name, name)
    payload.chmod(0o755)
    return observer, dict(sourceRevision=revision, image=IMAGE, uid=65532, inputs=inputs)


def run(worker, output):
    output.mkdir(mode=0o700)
    with tempfile.TemporaryDirectory(prefix="ifw-transfer-") as private:
        payload = Path(private) / "trial"
        observer, receipt = stage(payload, worker)
        (output / "inputs.json").write_text(json.dumps(receipt, sort_keys=True, indent=2) + "\n")
        # The worker requires 1 GiB free before a download. Limit actual memory use separately.
        # The observer runs ten subprocesses with a 300-second timeout each.
        trial = subprocess.run([
            "docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
            "--user", "65532:65532", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--memory=512m", "--cpus=1", "--pids-limit=96", "--env", "HOME=/tmp",
            "--tmpfs", "/tmp:rw,nodev,nosuid,noexec,size=2048m,mode=1777",
            "--volume", f"{payload}:/trial:ro,Z", IMAGE,
            "timeout", "3060", "python", "-IB", "-c", ENTRY,
        ], capture_output=True, check=True, timeout=3090)
        reports, errors = json.loads(trial.stdout)
        if errors != {}:
            raise RuntimeError(f"Transfer fixtures failed in {sorted(errors)}")
        observer["verify"](reports, receipt["inputs"]["worker"], receipt["sourceRevision"])
        (output / "result.json").write_text(json.dumps(reports, indent=2) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path, help="Extracted Linux x64 package worker beside REVISION.txt")
    parser.add_argument("--output", type=Path, required=True, help="New private report directory")
    args = parser.parse_args()
    run(args.worker, args.output)


if __name__ == "__main__":
    main()

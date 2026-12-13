"""Run the ordinary Linux worker watch trial on an isolated UID with only loopback networking."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile

IMAGE = "python@sha256:65a65fc7b30b06cb6df4930fd4650697cb23f4c2698ab81fc87e4b031bc36928"
HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("worker", type=Path)
    trials = parser.add_mutually_exclusive_group()
    trials.add_argument("--open-writer", choices=("control", "scan", "live", "keep-after-upload", "export-after-cleanup"),
                        help="edit a shared original after an upload cleanup attempt")
    trials.add_argument("--cleanup-retry", choices=("recover", "stuck-control"),
                        help="exercise the verified inbox cleanup with a separate native watch quota")
    trials.add_argument("--remote-poll", action="store_true",
                        help="check album polling, local scan deadlines and recovery of a refused upload")
    trials.add_argument("--final-inventory", action="store_true",
                        help="check uploadNew arrivals at shutdown with 16 native watch subscriptions")
    trials.add_argument("--upload-new-replacement", action="store_true",
                        help="replace an unmapped uploadNew baseline file with an equal-size, equal-time original")
    args = parser.parse_args()
    trial = "native_watch.py"
    scripts = ["worker_flow.py"]
    if args.open_writer:
        trial = "cleanup_open_writer.py"
        scripts.extend(["accepted_clock.py", "upload_new_stop.py", "cleanup_retry.py"])
    elif args.cleanup_retry:
        trial = "cleanup_retry.py"
        scripts.extend(["accepted_clock.py", "upload_new_stop.py"])
    elif args.remote_poll:
        trial = "remote_poll.py"
        scripts.append("native_watch.py")
    elif args.final_inventory:
        trial = "upload_new_final_inventory.py"
        scripts.append("upload_new_stop.py")
    elif args.upload_new_replacement:
        trial = "upload_new_replacement.py"
        scripts = ["overlapping_uploads.py", "upload_queue_order.py"]
    scripts.append(trial)
    # The remote poll downloads one small original while retaining the 1 GiB free-space reserve.
    tmpfs_size = "1536m" if args.remote_poll else "128m"
    with tempfile.TemporaryDirectory(prefix="ifw-native-watch-") as temporary:
        payload = Path(temporary)
        inputs = {}
        for original, name in [(args.worker, "worker"), *((HERE / name, name) for name in scripts)]:
            target = payload / name
            shutil.copyfile(original, target)
            target.chmod(0o555 if name == "worker" else 0o444)
            with target.open("rb") as stream:
                inputs[name] = hashlib.file_digest(stream, "sha256").hexdigest()
        payload.chmod(0o755)
        result = subprocess.run([
            "docker", "run", "--rm", "--pull=never", "--network=none", "--read-only",
            "--user", "65532:65532", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--pids-limit=96", "--memory=384m", "--cpus=1", "--env", "HOME=/tmp",
            "--tmpfs", f"/tmp:rw,nodev,nosuid,noexec,size={tmpfs_size},mode=1777",
            "--volume", f"{payload}:/trial:ro,Z", IMAGE,
            "python", "-IB", "/trial/" + trial, "/trial/worker",
            *(["--" + args.open_writer] if args.open_writer in ("control", "live", "keep-after-upload", "export-after-cleanup") else []),
            *(["--expected", args.cleanup_retry] if args.cleanup_retry else []),
        ], check=True, stdout=subprocess.PIPE, text=True, timeout=150)
        print(json.dumps({"image": IMAGE, "uid": 65532, "inputs": inputs, **json.loads(result.stdout)}, indent=2))


if __name__ == "__main__":
    main()

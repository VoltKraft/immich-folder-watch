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
    parser.add_argument("--cleanup-retry", choices=("recover", "stuck-control"),
                        help="exercise the verified inbox cleanup with a separate native watch quota")
    args = parser.parse_args()
    trial = "cleanup_retry.py" if args.cleanup_retry else "native_watch.py"
    scripts = [trial, "worker_flow.py"]
    if args.cleanup_retry:
        scripts.extend(["accepted_clock.py", "upload_new_stop.py"])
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
            "--tmpfs", "/tmp:rw,nodev,nosuid,noexec,size=128m,mode=1777",
            "--volume", f"{payload}:/trial:ro,Z", IMAGE,
            "python", "-IB", "/trial/" + trial, "/trial/worker",
            *(["--expected", args.cleanup_retry] if args.cleanup_retry else []),
        ], check=True, stdout=subprocess.PIPE, text=True, timeout=150)
        print(json.dumps({"image": IMAGE, "uid": 65532, "inputs": inputs, **json.loads(result.stdout)}, indent=2))


if __name__ == "__main__":
    main()

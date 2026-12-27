"""Check tray registration after the watcher's current owner exports its object late."""
import argparse
import json
import os
from pathlib import Path
import platform
import subprocess
import sys

HERE = Path(__file__).resolve().parent
GUI = HERE.parent
ROOT = GUI.parents[2]
ART = ROOT / "artifacts/rust"
sys.path[:0] = [str(GUI.parent / "performance"), str(GUI)]
from compiler_inputs import linux_project_sources
from linux import namespace, sha256


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--subject", type=Path, required=True, help="Paired regular GUI and inventory worker directory")
    parser.add_argument("--output", type=Path, required=True, help="Fresh evidence directory under artifacts/rust")
    parser.add_argument("--historical-control", action="store_true", help="Observe the original Fedora ELF")
    args = parser.parse_args()
    subject = args.subject.resolve(strict=True)
    out = args.output.resolve()
    if not out.is_relative_to(ART) or not subject.is_relative_to(ART / "performance/subjects"):
        parser.error("Use the private Rust artifact directories")
    gui = subject / "native-gui-assessment"
    worker = subject / "ifw-performance-worker"
    receipt = gui.with_suffix(".inputs.json")
    build = json.loads(receipt.read_bytes())
    pair = json.loads((subject / "worker.inputs.json").read_bytes())
    worker_sources = json.loads((GUI.parent / "performance/worker-inputs.json").read_bytes())
    if (build["target"] != platform.machine() + "-unknown-linux-gnu"
            or build["binary_sha256"] != sha256(gui) or pair["gui_sha256"] != build["binary_sha256"]
            or pair["worker_sha256"] != sha256(worker) or pair["sources"] != worker_sources
            or any(sha256(ROOT / path) != digest for path, digest in worker_sources.items())):
        raise ValueError("The native GUI and inventory worker differ from their source-bound compiler receipts")
    if args.historical_control:
        if (build["binary_sha256"] != "8701338776267200c277de2dc7a7f73969716509e0dcc6f9524770531524aeaa"
                or sha256(receipt) != "ad0dddb8465313754d08012e990bc7dc530a41b6773dd80d5abfdc17dbccbcaa"):
            raise ValueError("The historical control requires the retained Fedora GUI and receipt")
    elif any(build["sources"].get(p.relative_to(ROOT).as_posix()) != sha256(p) for p in linux_project_sources(ROOT)):
        raise ValueError("Rebuild the ordinary native GUI from the current sources")
    drivers = [*sorted(HERE.glob("*.py")), GUI / "native.py", GUI / "compiler_inputs.py",
               *(GUI.parent / "performance" / name for name in ("linux.py", "session.py", "x11.py", "observations.py"))]
    inputs = {"gui": build, "worker": pair, "historicalControl": args.historical_control,
              "drivers": {str(p.relative_to(ROOT)): sha256(p) for p in drivers},
              "namespaces": {k: os.readlink(f"/proc/self/ns/{k}") for k in ("user", "net", "ipc", "pid", "mnt")}}
    out.mkdir(parents=True, exist_ok=False)
    (out / "inputs.json").write_text(json.dumps(inputs, indent=2) + "\n")
    command = namespace(out, subject, None, desktop_spike=True)
    command[command.index("--chdir"):] = [
        "--ro-bind", str(GUI), "/gui", "--setenv", "XDG_RUNTIME_DIR", "/tmp/runtime",
        "--setenv", "LP_NUM_THREADS", "2", "--chdir", "/qa", "--",
        "/usr/bin/python3", "-B", "/gui/delayed-watcher/observe.py"]
    subprocess.run(command, check=True, timeout=60)
    print(out / "result.json")


if __name__ == "__main__":
    main()

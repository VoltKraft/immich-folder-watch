"""Compile the selected ordinary ARM64 programs and observe both on the same disposable runner."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import sys
from tempfile import TemporaryDirectory

HERE = Path(__file__).resolve().parent
QA = HERE.parents[2]
ROOT = QA.parents[1]
sys.path.insert(0, str(HERE))
from source_index import ARM64, digest, load_index, verify_files


def require_host():
    if (sys.platform != "win32" or os.getenv("RUNNER_OS") != "Windows" or os.getenv("RUNNER_ARCH") != "ARM64"
            or os.getenv("GITHUB_ACTIONS") != "true" or os.getenv("RUNNER_ENVIRONMENT") != "github-hosted"
            or os.getenv("GITHUB_REPOSITORY", "").lower() != "voltkraft/immich-folder-watch"
            or os.getenv("GITHUB_REF") != "refs/heads/rewrite/rust"):
        raise ValueError("Use the native Windows ARM64 rewrite job")
    native = runpy.run_path(str(QA / "check-toolchain.py"))["native_architecture"]
    rev = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if (native() != "aarch64" or rev != os.getenv("GITHUB_SHA")
            or not all(re.fullmatch(r"[1-9]\d*", os.getenv(name, "")) for name in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"))):
        raise ValueError("Unexpected native host, run or compiler revision")
    return rev


def binaries(area, revision):
    receipt = area / "compiler.json"
    record = json.loads(receipt.read_bytes())
    index = load_index(ARM64)
    if (record.get("format") != "ifw-ordinary-windows-compiler-v1" or record.get("passed") is not True
            or record.get("revision") != revision or record.get("run") != os.getenv("GITHUB_RUN_ID")
            or record.get("attempt") != os.getenv("GITHUB_RUN_ATTEMPT") or set(record["images"]) != {
                "ifw-combined-assessment", "native-gui-assessment"}
            or any(record[key] != index[key] for key in ("target", "selection", "selectionSource", "selectionReceiptSha256"))):
        raise ValueError("Expected the ordinary ARM64 compiler products from this native job")
    verify_files(area / "selection", index, ARM64)
    paths = {}
    pe_machine = runpy.run_path(str(QA / "windows-performance/build.py"))["pe_machine"]
    for name, value in record["images"].items():
        path = "bin/" + name + ".exe"
        binary = area / path
        if (value["path"] != path or value["sha256"] != digest(binary) or record["outputs"][path] != value["sha256"]
                or value["machine"] != 0xaa64 or pe_machine(binary) != 0xaa64):
            raise ValueError("Wrong ARM64 compiler executable: " + name)
        paths[name] = binary
    return record, paths


def observe(area, output, revision):
    from windows_compiler import read, write
    from native import exercise
    record, images = binaries(area, revision)
    result = dict(passed=False, revision=revision, target=ARM64, run=record["run"], attempt=record["attempt"],
                  compilerSha256=digest(area / "compiler.json"), images=record["images"])
    output.mkdir(parents=True)
    failures = []
    with TemporaryDirectory(prefix="ifw-ordinary-arm64-") as temp:
        work = Path(temp).resolve()
        env = {k: v for k, v in os.environ.items() if k.upper() in
               {"SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PATHEXT", "PROCESSOR_ARCHITECTURE", "PATH",
                "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432", "NUMBER_OF_PROCESSORS", "GITHUB_ACTIONS",
                "RUNNER_OS", "RUNNER_ARCH", "RUNNER_ENVIRONMENT", "GITHUB_REF", "GITHUB_SHA",
                "GITHUB_REPOSITORY", "GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT"}}
        env.update({key: str(work) for key in ("USERPROFILE", "HOME", "TEMP", "TMP", "APPDATA", "LOCALAPPDATA")})
        fixture = work / "synthetic-root"
        fixture.mkdir()
        (fixture / "sample.txt").write_bytes(b"combined fixture\n")
        try:
            subject = [str(images["ifw-combined-assessment"]), str(fixture)]
            result["combined"] = exercise(ARM64, [], subject, fixture, env, output, read(QA / "storage/inputs.json")["sqlite"])
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            failures.append(f"combined: {error}")
        try:
            # Close the whole owned worker/GUI tree even if the WinEvent observer times out.
            sys.path.insert(0, str(QA / "windows-desktop"))
            from job import run_worker
            from win32 import Desktop, ordinary_console
            if not ordinary_console(Desktop().context(), "Default"):
                raise ValueError("The runtime worker requires the original unlocked input desktop")
            block = "\0".join(f"{key}={env[key]}" for key in sorted(env, key=str.upper)) + "\0"
            worker = result["editorWorker"] = {}
            code = run_worker(HERE / "arm64_editor.py", [area, output / "editor", "--compiler-sha256",
                              result["compilerSha256"]], "Default", ROOT, worker, timeout_seconds=240,
                              environment_block=ctypes.create_unicode_buffer(block))
            if code:
                raise RuntimeError(f"The native editor observer exited with {code}")
            result["editorSha256"] = digest(output / "editor/result.json")
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
            failures.append(f"editor: {error}")
    result["passed"] = not failures
    result["errors"] = failures
    result["outputs"] = {p.relative_to(output).as_posix(): digest(p) for p in sorted(output.rglob("*")) if p.is_file()}
    write(output / "native.json", result)
    if failures:
        raise RuntimeError("Native ARM64 comparison failed: " + ", ".join(failures))


def main():
    from windows_compiler import SCOPE, add_arguments, build
    parser = argparse.ArgumentParser(description=__doc__)
    add_arguments(parser)
    parser.add_argument("--observations", type=Path, required=True, help="new directory beside the ARM64 compiler outputs")
    args = parser.parse_args()
    output, area = args.observations.resolve(), args.output.resolve()
    if (not output.is_relative_to(SCOPE) or output.parent != area.parent or output == area
            or output.is_relative_to(args.baseline.resolve()) or output.exists()):
        parser.error("Select a separate fresh sibling for the native ARM64 observations")
    revision = require_host()
    build(args, ARM64)
    observe(area, output, revision)


if __name__ == "__main__":
    main()

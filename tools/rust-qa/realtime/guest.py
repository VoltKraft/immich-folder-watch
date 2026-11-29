"""Run source-bound Windows x64 realtime tests inside a local native guest."""

import argparse
import ctypes
import hashlib
import importlib.util
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import platform
import re
import subprocess
import sys
import tempfile
import zipfile


# The compiler and the guest select the same Cargo test targets from the original streams.
UNIT_TARGETS = {
    "unit": ("tools/rust-qa/realtime", "bin", "ifw-realtime-probe", "src/main.rs", "ifw-realtime-unit.exe"),
    "http-unit": ("rust/crates/ifw-http", "lib", "ifw_http", "src/lib.rs", "ifw-http-unit.exe"),
}


def compiler_test(stream, target):
    project, kind, name, entry, _ = UNIT_TARGETS[target]
    messages = [json.loads(line) for line in stream.splitlines() if line.startswith(b"{")]
    if not messages or messages[-1] != {"reason": "build-finished", "success": True}:
        raise ValueError(f"Incomplete Cargo test compiler stream for {name}")
    matches = []
    for message in messages:
        if (message["reason"] != "compiler-artifact" or not message["profile"]["test"]
                or not message["executable"] or message["target"]["name"] != name):
            continue
        manifest = PureWindowsPath(message["manifest_path"])
        if (not manifest.is_absolute() or not manifest.match(project + "/Cargo.toml")
                or message["target"]["kind"] != [kind]
                or PureWindowsPath(message["target"]["src_path"]) != manifest.parent / entry):
            raise ValueError(f"Unexpected compiler input for {name}")
        matches.append(message["executable"])
    if len(matches) != 1:
        raise ValueError(f"Expected one compiled test executable for {name}")
    return matches[0]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_sources(root, manifest):
    for name, expected in manifest.items():
        relative = PurePosixPath(name)
        if relative.is_absolute() or ".." in relative.parts or ":" in name or "\\" in name:
            raise ValueError(f"Invalid source name {name}")
        source = (root / relative).resolve(strict=True)
        if not source.is_relative_to(root) or digest(source) != expected:
            raise ValueError(f"Compiler input differs from its source archive: {name}")


def unpack_subject(archive, name, directory, expected):
    info = archive.getinfo(name)
    if not 0 < info.file_size <= 32 * 1024 * 1024:
        raise ValueError(f"Invalid size for {name}")
    output = directory / name
    output.write_bytes(archive.read(info))
    if digest(output) != expected:
        raise ValueError(f"Compiler output hash differs for {name}")
    return output


def unpack_tests(archive, compiled, directory, split_tests):
    steps = compiled["steps"]
    if (steps.get("unit-build") != 0
            or {"format", "clippy", "http-clippy", "sessions", "access-check", "unit", "http-unit"}.intersection(steps)):
        raise ValueError("Expected compiler-only output before executing guest tests")
    if split_tests and (steps.get("http-unit-build") != 0 or steps.get("http-unit-sources") != 0
                        or "rust/crates/ifw-http/Cargo.toml" not in compiled["sourceFiles"]):
        raise ValueError("Missing product HTTP test compiler or audited workspace inputs")
    if split_tests:
        source_data = archive.read("http-unit-sources.json")
        source_review = json.loads(source_data)
        if (hashlib.sha256(source_data).hexdigest() != compiled["outputs"]["http-unit-sources.json"]
                or source_review["lockSha256"] != compiled["sourceFiles"]["rust/Cargo.lock"]
                or source_review["target"] != compiled["target"] or not source_review["realtimeGraph"]["normalBuild"]
                or any(compiled["sourceFiles"].get(name) != value for key in ("httpInputs", "yamlInputs")
                       for name, value in source_review[key].items())):
            raise ValueError("Product test inputs differ from the original workspace graph")
    units = {}
    for target in UNIT_TARGETS if split_tests else ("unit",):
        output = UNIT_TARGETS[target][-1]
        if split_tests:
            stream = target + "-build.txt"
            data = archive.read(stream)
            if hashlib.sha256(data).hexdigest() != compiled["outputs"][stream]:
                raise ValueError(f"Cargo compiler stream hash differs for {target}")
            compiler_test(data, target)
        units[target] = unpack_subject(archive, output, directory, compiled["outputs"][output])
    return units


def verify_host():
    if os.name != "nt":
        raise ValueError("Windows x64 guest required")
    # IsWow64Process2 reports the native machine independently of the child environment.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    probe = kernel.IsWow64Process2
    probe.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ushort), ctypes.POINTER(ctypes.c_ushort)]
    probe.restype = ctypes.c_int
    process = ctypes.c_ushort()
    native = ctypes.c_ushort()
    if not probe(ctypes.c_void_p(-1), ctypes.byref(process), ctypes.byref(native)):
        raise ctypes.WinError(ctypes.get_last_error())
    if native.value != 0x8664 or process.value != 0:
        raise ValueError("The test driver must be a native AMD64 process on an x64 guest")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--archive-sha256", required=True, help="digest from the Actions artifact metadata")
    parser.add_argument("--head", required=True, help="full Git commit recorded by the native compiler")
    parser.add_argument("--source-root", required=True, type=Path, help="source checkout or export at that commit")
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--system-proxy", action="store_true",
                        help="exercise and restore the current user's connection settings on this disposable guest")
    args = parser.parse_args()
    if not __debug__:
        raise ValueError("Python assertions must be enabled")
    verify_host()
    if not re.fullmatch("[0-9a-f]{40}", args.head):
        parser.error("--head requires the full Git commit")
    expected = args.archive_sha256.removeprefix("sha256:")
    if not re.fullmatch("[0-9a-f]{64}", expected) or digest(args.archive) != expected:
        raise ValueError("Actions archive digest mismatch")
    source = args.source_root.resolve(strict=True)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        raise ValueError("Use an empty guest output directory")
    result = {"head": args.head, "host": platform.platform(), "machine": platform.machine(),
              "python": platform.python_version(), "runner": "local-guest", "archiveSha256": expected,
              "guestVerifierSha256": digest(Path(__file__)), "steps": {}}

    def step(name, command, timeout):
        with (output / (name + ".txt")).open("wb") as stream:
            status = subprocess.run(command, cwd=source, stdout=stream, stderr=subprocess.STDOUT, timeout=timeout).returncode
        result["steps"][name] = status
        if status:
            raise RuntimeError(f"{name} failed; see {output / (name + '.txt')}")

    try:
        with zipfile.ZipFile(args.archive) as archive, tempfile.TemporaryDirectory(prefix="ifw-local-realtime-") as temp:
            if len(archive.namelist()) != len(set(archive.namelist())):
                raise ValueError("Duplicate Actions archive members")
            receipt = archive.read("result.json")
            compiled = json.loads(receipt)
            if (compiled["head"] != args.head or compiled["target"] != "x86_64-pc-windows-msvc"
                    or not compiled["passed"] or compiled["steps"].get("build") != 0):
                raise ValueError("Invalid Windows compiler receipt")
            verify_sources(source, compiled["sourceFiles"])
            locked = digest(source / "tools/rust-qa/realtime/Cargo.lock")
            if locked != compiled["lockSha256"]:
                raise ValueError("Lockfile differs from the compiler receipt")
            result.update(compilerReceiptSha256=hashlib.sha256(receipt).hexdigest(),
                          compilerWorkflowRun=compiled["workflowRun"], verifiedSourceFiles=len(compiled["sourceFiles"]))
            native = Path(temp)
            subject = unpack_subject(archive, "ifw-realtime-probe.exe", native,
                                     compiled["outputs"]["ifw-realtime-probe.exe"])
            result["probeSha256"] = digest(subject)
            split_tests = (source / "rust/crates/ifw-http/Cargo.toml").exists()
            if compiled.get("mode") == "build-only":
                for name, unit in unpack_tests(archive, compiled, native, split_tests).items():
                    result["unitSha256" if name == "unit" else "httpUnitSha256"] = digest(unit)
                    step(name, [unit], 60)
            elif not split_tests and "unit" in compiled["steps"] and "sessions" in compiled["steps"]:
                # Early compiler archives contain only the release executable.
                result["unitAvailability"] = "compiler archive did not include a unit executable"
            else:
                raise ValueError("Unrecognized compiler artifact")
            access_fixture = "tools/rust-qa/realtime/access_check.py"
            if access_fixture in compiled["sourceFiles"]:
                step("access-check", [sys.executable, "-B", source / access_fixture, "--probe", subject,
                                      "--output", output / "access-check.json"], 240)
                access = json.loads((output / "access-check.json").read_bytes())
                if access["probeSha256"] != result["probeSha256"]:
                    raise ValueError("The access check used a different executable")
                result["accessCheckCases"] = len(access["cases"])
            step("sessions", [sys.executable, source / "tools/rust-qa/realtime/verify.py",
                              "--probe", subject, "--output", output / "sessions.json"], 600)
            sessions = json.loads((output / "sessions.json").read_text(encoding="utf-8"))
            if sessions["probeSha256"] != result["probeSha256"] or sessions.get("failure") or not sessions["cases"]:
                raise ValueError("Incomplete wire result or unexpected executable")
            result["wireCases"] = len(sessions["cases"])
            if args.system_proxy:
                fixture = "tools/rust-qa/realtime/windows_system_fixture.py"
                if fixture not in compiled["sourceFiles"]:
                    raise ValueError("The compiler receipt does not include the Windows system proxy fixture")
                # Keep a second copy of the settings in the supervisor. A
                # timed-out worker may have been terminated before its finally.
                spec = importlib.util.spec_from_file_location("ifw_proxy_fixture", source / fixture)
                module = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(module)
                connection = module.Connection()
                saved = connection.settings()
                try:
                    step("system-proxy", [sys.executable, source / fixture, "--probe", subject,
                                          "--output", output / "system-proxy.json"], 240)
                finally:
                    if [v or None for v in connection.settings()] != [v or None for v in saved]:
                        connection.settings(saved)
                    result["supervisorSettingsRestored"] = [v or None for v in connection.settings()] == [v or None for v in saved]
                    if not result["supervisorSettingsRestored"]:
                        raise RuntimeError("The local supervisor could not restore the Windows proxy settings")
                system = json.loads((output / "system-proxy.json").read_text(encoding="utf-8"))
                if system["probeSha256"] != result["probeSha256"] or not system["settingsRestored"]:
                    raise ValueError("System proxy fixture could not verify the tested binary or restored settings")
                result["systemProxyCases"] = len(system["cases"])
            result["passed"] = True
    finally:
        result.setdefault("passed", False)
        result["outputs"] = {p.name: digest(p) for p in sorted(output.iterdir()) if p.is_file() and p.name != "result.json"}
        (output / "result.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

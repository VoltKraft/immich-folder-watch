"""Authenticate the ordinary x64 dual build and exercise its combined executable in the disposable guest."""
import argparse
import ctypes
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import platform
import re
import runpy
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
QA, ROOT = HERE.parent, HERE.parents[2]
COMBINED = QA / "combined-profile"
WINDOWS = COMBINED / "ordinary/windows"
# The local storage.py is a different entry point from the shared storage package.
original_path = sys.path.copy()
try:
    sys.path[:] = [str(WINDOWS), str(COMBINED), str(QA), *[p for p in original_path if Path(p).resolve() != HERE]]
    from source_index import TARGET, checked_index, digest, verify_files
    from cargo_witness import BINARIES, verify_programs
    from realtime.guest import verify_host
    from native import exercise
    from sources import read, write
    from units import compiler_units
finally:
    sys.path[:] = original_path

FORMAT = "ifw-ordinary-windows-compiler-v1"
INDEX = "tools/rust-qa/combined-profile/ordinary/windows/source-index.json"


def git_file(head, path):
    return subprocess.check_output(["git", "cat-file", "blob", head + ":" + path], cwd=ROOT)


def verify_project(area, head):
    selected = area / "selection"
    expected = {**read(selected / "project-sources.json"),
                "tools/rust-qa/combined-profile/Cargo.lock": digest(selected / "Cargo.lock")}
    with ZipFile(area / "project-sources.zip") as kit:
        if sorted(kit.namelist()) != sorted([*expected, "LICENSE"]):
            raise ValueError("The project archive has different compiler sources")
        for name, pin in expected.items():
            with kit.open(name) as src:
                if hashlib.file_digest(src, "sha256").hexdigest() != pin:
                    raise ValueError("The compiled project source differs: " + name)
        license_text = git_file(head, "LICENSE")
        if kit.read("LICENSE") not in (license_text, license_text.replace(b"\n", b"\r\n")):
            raise ValueError("The project license differs from the compiler revision")


def verify_imports(image, observed, pe):
    actual = set(pe(image, 0x8664))
    lines = [line.strip() for line in observed.read_text(encoding="ascii").splitlines()]
    names = [PureWindowsPath(line.removeprefix("Dump of file ")).name for line in lines if line.startswith("Dump of file ")]
    start, end = lines.index("Image has the following dependencies:"), lines.index("Summary")
    reported = {line for line in lines[start + 1:end] if line}
    if (names != [image.name] or "File Type: EXECUTABLE IMAGE" not in lines or reported != actual
            or "kernel32.dll" not in {name.lower() for name in actual}):
        raise ValueError("The dumpbin witness differs from the original PE dependencies: " + image.name)


def verify_outputs(area, record, index):
    verify_files(area / "selection", index)
    graph = TARGET + ".json"
    if read(area / graph) != {"features": read(area / "selection" / graph)["resolution"]["features"]}:
        raise ValueError("Compiler features differ from the source-selected Windows graph")
    manifest = PureWindowsPath(record["programs"]["native-gui-assessment"]["manifest"])
    project = manifest.parents[3]
    with (area / "build.log").open("rb") as stream:
        if verify_programs(stream, project, project.parent / "build") != record["programs"]:
            raise ValueError("The two original Windows Cargo program records differ")
    with TemporaryDirectory(prefix="ifw-dual-units-") as replay:
        work = Path(replay)
        for name in ("build.log", graph):
            shutil.copyfile(area / name, work / name)
        if (compiler_units(work, TARGET) != record["compiler"]
                or (work / "compiler-units.json").read_bytes() != (area / "compiler-units.json").read_bytes()):
            raise ValueError("The archived native Cargo units do not reproduce from the original compiler stream")
    verify_project(area, record["revision"])
    pe = runpy.run_path(str(QA / "windows-imports/formats.py"))["pe_imports"]
    if record["images"].keys() != BINARIES.keys():
        raise ValueError("Both ordinary x64 executables are required")
    for name in BINARIES:
        relative = "bin/" + name + ".exe"
        exe = area / relative
        imports = area / "imports" / (name + ".txt")
        if record["images"][name] != dict(path=relative, sha256=digest(exe), machine=0x8664, importsSha256=digest(imports)):
            raise ValueError("The original executable or its compiler dependence report differs: " + name)
        verify_imports(exe, imports, pe)
    if len({item["sha256"] for item in record["images"].values()}) != len(BINARIES):
        raise ValueError("The two ordinary targets have identical executables")


def unpack(archive, expected, head, area):
    if not re.fullmatch(r"[0-9a-f]{40}", head) or not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("Supply the full compiler revision and the original Actions SHA-256")
    with archive.open("rb") as original:
        if hashlib.file_digest(original, "sha256").hexdigest() != expected:
            raise ValueError("The compiler ZIP differs from the supplied Actions digest")
        index = checked_index(json.loads(git_file(head, INDEX)))
        with ZipFile(original) as kit:
            record = json.loads(kit.read("compiler.json"))
            outputs = {"build.log", "compiler-units.json", "project-sources.zip", TARGET + ".json",
                       *("selection/" + name for name in index["selection"]),
                       *("bin/" + name + ".exe" for name in BINARIES), *("imports/" + name + ".txt" for name in BINARIES)}
            if (record["format"] != FORMAT or record["passed"] is not True or record["revision"] != head
                    or any(record[key] != index[key] for key in ("target", "selection", "selectionReceiptSha256", "selectionSource"))
                    or not all(re.fullmatch(r"[1-9][0-9]*", record.get(key) or "") for key in ("run", "attempt"))
                    or set(record["outputs"]) != outputs or sorted(kit.namelist()) != sorted([*outputs, "compiler.json"])
                    or sum(member.file_size for member in kit.infolist()) > 512 * 1024**2):
                raise ValueError("Unexpected ordinary Windows compiler receipt, source selection or archive members")
            toolchain = json.loads(git_file(head, "rust/toolchain-inputs.json"))
            for row in ("host: " + TARGET, "commit-hash: " + toolchain["commit"], "release: " + toolchain["version"]):
                if row not in record["rustc"]:
                    raise ValueError("Wrong native Rust toolchain in compiler receipt")
            area.mkdir(parents=True)
            for name in sorted(outputs | {"compiler.json"}):
                member = area / name
                member.parent.mkdir(parents=True, exist_ok=True)
                with kit.open(name) as src, member.open("xb") as dst:
                    shutil.copyfileobj(src, dst)
                if name in outputs and digest(member) != record["outputs"][name]:
                    raise ValueError("Changed original compiler output: " + name)
    verify_outputs(area, record, index)
    return dict(head=head, target=TARGET, archiveSha256=expected, compilerSha256=digest(area / "compiler.json"),
                run=record["run"], attempt=record["attempt"], compiler=record["compiler"], images=record["images"],
                selectionSource=index["selectionSource"], selectionReceiptSha256=index["selectionReceiptSha256"],
                painterSourceSha256=index["selection"]["cpu-source.zip"])


def run_smoke(archive, expected, head, output):
    verify_host()
    if (os.getenv("GITHUB_ACTIONS") or os.getenv("RUNNER_ENVIRONMENT") or platform.node().lower() != "ifw-qa25"
            or ctypes.windll.shell32.IsUserAnAdmin()):
        raise ValueError("Use the non-elevated local Windows x64 test VM")
    user = subprocess.check_output([Path(os.environ["SystemRoot"]) / "System32/whoami.exe"], text=True).strip()
    if user.casefold() != r"ifw-qa25\ifw-test":
        raise ValueError("The smoke test requires the dedicated standard QA account")
    output.mkdir(parents=True)
    observer = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    result = dict(passed=False, host=platform.node(), user=user, observerRevision=observer)
    try:
        with TemporaryDirectory(prefix="ifw-ordinary-smoke-") as scratch:
            tmp = Path(scratch)
            area = tmp / "inputs"
            result["inputs"] = unpack(archive, expected, head, area)
            fixture = tmp / "synthetic-root"
            fixture.mkdir()
            (fixture / "sample.txt").write_bytes(b"combined fixture\n")
            env = {k: v for k, v in os.environ.items() if k.upper() in
                   {"SYSTEMROOT", "WINDIR", "COMSPEC", "PROCESSOR_ARCHITECTURE"}}
            env["PATH"] = str(Path(os.environ["SystemRoot"]) / "System32")
            env.update({name: scratch for name in ("HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "TEMP", "TMP")})
            sqlite = read(QA / "storage/inputs.json")["sqlite"]
            subject = [str(area / "bin/ifw-combined-assessment.exe"), str(fixture)]
            result["native"] = exercise(TARGET, [], subject, fixture, env, output, sqlite)
        result["passed"] = True
    finally:
        result["outputs"] = {p.name: digest(p) for p in sorted(output.iterdir()) if p.is_file()}
        write(output / "result.json", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--stage", action="store_true", help="verify and extract original compiler files without running either PE")
    args = parser.parse_args()
    if args.stage:
        print(json.dumps(unpack(args.archive, args.archive_sha256, args.head, args.output.resolve())))
    else:
        run_smoke(args.archive, args.archive_sha256, args.head, args.output.resolve())

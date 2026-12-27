"""Read the two ordinary native Windows executables from an original Cargo JSON stream."""
import json
from pathlib import PureWindowsPath
from urllib.parse import unquote, urlsplit

from source_index import ARCHIVES, TARGET

BINARIES = {"ifw-combined-assessment": "combined-profile", "native-gui-assessment": "gui"}


def verify_programs(stream, project, build, native_target=TARGET):
    """Return source, manifest and executable per program. Accept UTF-8 lines as bytes or text."""
    if native_target not in ARCHIVES:
        raise ValueError("Unexpected native Windows target")
    project, build = PureWindowsPath(project), PureWindowsPath(build)
    if (not project.is_absolute() or project.name != "project" or build != project.parent / "build"
            or ".." in project.parts):
        raise ValueError("Expected adjacent absolute Windows project and build directories")
    programs = {}
    finished = False
    for line in stream:
        if isinstance(line, bytes):
            if not line.startswith(b"{"):
                continue
        elif not line.startswith("{"):
            continue
        row = json.loads(line)
        if finished:
            raise ValueError("Unexpected Cargo output after completion")
        if row["reason"] == "build-finished":
            if row["success"] is not True:
                raise ValueError("The native Cargo compiler failed")
            finished = True
        if row["reason"] != "compiler-artifact" or row["target"]["kind"] != ["bin"]:
            continue
        target = row["target"]
        name = target["name"]
        if name not in BINARIES or name in programs:
            raise ValueError("Unexpected executable in the native Cargo stream: " + name)
        crate = project / "tools/rust-qa" / BINARIES[name]
        manifest = PureWindowsPath(row["manifest_path"])
        source = PureWindowsPath(target["src_path"])
        exe = build / native_target / "release" / (name + ".exe")
        url = urlsplit(row["package_id"])
        if (url.scheme != "path+file" or url.netloc or url.query or url.fragment != name + "@0.0.0"
                or PureWindowsPath(unquote(url.path).removeprefix("/")) != crate
                or manifest != crate / "Cargo.toml" or source != crate / "src/main.rs" or target["crate_types"] != ["bin"]
                or row["profile"]["test"] is not False or row["fresh"] is not False
                or PureWindowsPath(row["executable"] or "") != exe
                or sum(PureWindowsPath(f) == exe for f in row["filenames"]) != 1):
            raise ValueError("Unexpected package, source or native binary output: " + name)
        programs[name] = {"manifest": str(manifest), "source": str(source), "executable": str(exe)}
    if not finished or programs.keys() != BINARIES.keys():
        raise ValueError("The native compiler did not finish both requested programs")
    return programs

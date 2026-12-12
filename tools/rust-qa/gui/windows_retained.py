"""Reconstruct the ordinary x64 window lifetime from the reviewed eframe and winit sources."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
QA = HERE.parent
INPUT = HERE / "windows-retained"
WARM = QA / "windows-warm-window"
LIBRARIES = {name: Path("artifacts/retained") / name for name in ("eframe", "winit")}
APP_FILES = ("main.rs", "native_window.rs", "graphics.rs", "loop_wake.rs")
CARGO_PATCHES = "".join(f'\n[patch.crates-io.{name}]\npath = "{directory.as_posix()}"\n'
                        for name, directory in LIBRARIES.items())


def apply_window(gui, inputs=INPUT):
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(gui.parent)}
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"):
        env.pop(key, None)
    subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.eol=lf", "apply", "--no-index", "--whitespace=error", "-"],
                   input=(inputs / "window.patch").read_bytes(), cwd=gui, env=env, check=True)
    shutil.copyfile(inputs / "loop_wake.rs", gui / "src/loop_wake.rs")


def prepare(gui, canonical, original, members):
    # Keep the original qualified lock projection and the source/notice bundle before adding the CPU renderer.
    yaml_lock = canonical.parent / "yaml/Cargo.lock"
    shutil.copyfile(yaml_lock, gui.parent / "yaml/Cargo.lock")
    original.prepare(gui, canonical)
    if original.STANZA != CARGO_PATCHES.encode():
        raise ValueError("The ordinary x64 window libraries differ from the reviewed retained projection")
    bundle = gui.parents[3] / "eframe-source.zip"
    original.source_bundle(gui, bundle, canonical)
    members["eframe-source.zip"] = bundle.read_bytes()
    for name in ("window.patch", "loop_wake.rs"):
        members["window/" + name] = (INPUT / name).read_bytes()
    apply_window(gui)
    for name in APP_FILES:
        members["compiled/src/" + name] = (gui / "src" / name).read_bytes()


def verify_app(bundle, root):
    """Apply the exact first-party delta to the checkout and compare it with the actual compiler files."""
    editor = root / "tools/rust-qa/gui"
    inputs = editor / "windows-retained"
    for name in ("window.patch", "loop_wake.rs"):
        if bundle.read("window/" + name) != (inputs / name).read_bytes():
            raise ValueError("The recorded ordinary window-lifetime input differs from the checkout")
    if {n for n in bundle.namelist() if n.startswith("compiled/src/")} != {"compiled/src/" + name for name in APP_FILES}:
        raise ValueError("The ordinary x64 compiler root inventory differs")
    with TemporaryDirectory(prefix="ifww-") as d:
        gui = Path(d)
        (gui / "src").mkdir()
        for name in APP_FILES[:-1]:
            shutil.copyfile(editor / "src" / name, gui / "src" / name)
        apply_window(gui, inputs)
        for name in APP_FILES:
            if (gui / "src" / name).read_bytes() != bundle.read("compiled/src/" + name):
                raise ValueError("The ordinary x64 window lifetime differs from its compiler input: " + name)


def library_receipt(archive, policy):
    """Bind the original registry archives, license texts and published-to-compiled patches."""
    raw = archive.read("eframe-source.zip")
    if sha256(raw).hexdigest() != policy["retainedSourceSha256"]:
        raise ValueError("The retained window original source and notice bundle differs")
    result = {}
    with ZipFile(BytesIO(raw)) as bundle:
        for name, metadata, patch in (("eframe", "pins.json", "eframe-hidden-input.patch"),
                                     ("winit", "winit-pins.json", "winit-retained-visibility.patch")):
            pins = json.loads(bundle.read(metadata))
            source = bundle.read(pins["crate"] + ".crate")
            if sha256(source).hexdigest() != pins["archiveSha256"] or sha256(bundle.read(patch)).hexdigest() != pins["patchSha256"]:
                raise ValueError("The bundled original or qualified library patch differs: " + name)
            result[name] = {"crate": pins["crate"], "archiveSha256": pins["archiveSha256"],
                            "upstreamRevision": pins["upstreamRevision"], "patchSha256": pins["patchSha256"],
                            "license": pins["license"], "compilerTree": pins["compilerTree"]}
        for name, notice in json.loads(bundle.read("pins.json"))["notices"].items():
            if sha256(bundle.read("notices/" + name)).hexdigest() != notice["sha256"]:
                raise ValueError("Retained attribution differs: " + name)
        if sha256(bundle.read("notices/winit/LICENSE")).hexdigest() != json.loads(bundle.read("winit-pins.json"))["licenseSha256"]:
            raise ValueError("The original winit notice differs")
    return result

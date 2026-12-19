"""Reproduce the ordinary Windows ARM64 retained DX12 editor from its reviewed sources."""
from hashlib import sha256
from io import BytesIO
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from gui import source_profile, windows_retained
from gui.compiler_inputs import project_sources
from gui.windows_painter_audit import canonical, parse_tree

HERE = Path(__file__).resolve().parent
TARGET = "aarch64-pc-windows-msvc"
PROFILE = "ordinary-arm64-dx12"
ARCHIVE = "arm64-source.zip"
OUTPUTS = (*windows_retained.APP_FILES, "arm64_present.rs")
DRIVERS = ("build-gui-probe.py", "gui/compiler_inputs.py", "gui/windows_arm64.py", "gui/windows_build.py",
           "gui/windows_retained.py", "windows-warm-window/eframe_source.py")
POLICY = Path("tools/rust-qa/gui/windows-arm64/profile.json")


def first_party(project):
    return [*project_sources(project, "windows"), *sorted((project / "tools/rust-qa/gui/tests").glob("*.rs"))]


def apply_present(gui, inputs):
    env = {**os.environ, "GIT_CEILING_DIRECTORIES": str(gui.parent)}
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE"):
        env.pop(key, None)
    subprocess.run(["git", "-c", "core.autocrlf=false", "-c", "core.eol=lf", "apply", "--no-index",
                    "--whitespace=error", "-"], cwd=gui, env=env, input=(inputs / "present.patch").read_bytes(), check=True)
    shutil.copyfile(inputs / "present.rs", gui / "src/arm64_present.rs")


def resolution(gui, env):
    cmd = ["cargo", "tree", "--frozen", "--target", TARGET, "--manifest-path", str(gui / "Cargo.toml"),
           "--edges", "normal,build", "--prefix", "depth", "--format", "{p}|{f}"]
    return parse_tree(subprocess.check_output(cmd, cwd=gui, env=env, encoding="utf-8").splitlines())


def stage(project, directory, env):
    from gui.startup import vendor
    sys.path.insert(0, str(windows_retained.WARM))
    import eframe_source

    root = source_profile.ROOT
    gui = project / HERE.relative_to(root)
    sources = {}
    for path in first_party(root):
        relative = path.relative_to(root)
        destination = project / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, destination)
        sources[relative.as_posix()] = source_profile.sha(destination)
    shutil.copytree(source_profile.SOURCES, gui / "artifacts/text")
    config = project / ".cargo"
    config.mkdir()
    vendor.configure_cargo_home(config, directory)
    members = {"canonical-sha256.json": canonical(sources),
               **{"drivers/" + p: (HERE.parent / p).read_bytes() for p in DRIVERS}}
    windows_retained.prepare(gui, HERE, eframe_source, members)
    for name in ("present.rs", "present.patch"):
        members["arm64/" + name] = (HERE / "windows-arm64" / name).read_bytes()
    apply_present(gui, HERE / "windows-arm64")
    for name in OUTPUTS:
        members["compiled/src/" + name] = (gui / "src" / name).read_bytes()
    graph = resolution(gui, env)
    if graph != resolution(HERE, env):
        raise ValueError("The ordinary ARM64 projection changed a Cargo feature set or dependency edge")
    members["resolution.json"] = canonical(graph)
    eframe_source.write_archive(project.parent / ARCHIVE, members)
    verify(root, project.parent / ARCHIVE, project=project)
    return gui


def verify(root, archive, *, project=None):
    """Replay the ordinary application projection and authenticate the original libraries and their notices."""
    editor = root / "tools/rust-qa/gui"
    policy = json.loads((root / POLICY).read_bytes())
    with ZipFile(archive) as bundle:
        originals = {path.relative_to(root).as_posix(): source_profile.sha(path) for path in first_party(root)}
        files = {"eframe-source.zip", "resolution.json", "canonical-sha256.json",
                 *("compiled/src/" + name for name in OUTPUTS)}
        for name in DRIVERS:
            files.add("drivers/" + name)
            if bundle.read("drivers/" + name) != (editor.parent / name).read_bytes():
                raise ValueError("Changed ordinary ARM64 compiler driver: " + name)
        for prefix, directory, names in (("arm64/", "windows-arm64", ("present.rs", "present.patch")),
                                         ("window/", "windows-retained", ("window.patch", "loop_wake.rs"))):
            for name in names:
                files.add(prefix + name)
                if bundle.read(prefix + name) != (editor / directory / name).read_bytes():
                    raise ValueError("Changed ordinary ARM64 compiler input: " + name)
        if (sorted(bundle.namelist()) != sorted(files) or bundle.read("canonical-sha256.json") != canonical(originals)
                or sha256(bundle.read("resolution.json")).hexdigest() != policy["resolutionSha256"]):
            raise ValueError("Unexpected original ARM64 application sources, features or edges")
        libraries = windows_retained.library_receipt(bundle, policy)
        with TemporaryDirectory(prefix="ifwa-") as temp:
            trial = Path(temp)
            (trial / "src").mkdir()
            for name in ("main.rs", "native_window.rs", "graphics.rs"):
                shutil.copyfile(editor / "src" / name, trial / "src" / name)
            windows_retained.apply_window(trial, editor / "windows-retained")
            apply_present(trial, editor / "windows-arm64")
            for name in OUTPUTS:
                if (trial / "src" / name).read_bytes() != bundle.read("compiled/src/" + name):
                    raise ValueError("Changed retained ARM64 compiler root: " + name)
        with ZipFile(BytesIO(bundle.read("eframe-source.zip"))) as original:
            compiled = {}
            for name in ("Cargo.toml", "Cargo.lock"):
                if (editor / name).read_bytes() != original.read("canonical/" + name):
                    raise ValueError("Different canonical Windows ARM64 compiler manifest or lock")
                compiled[name] = sha256(original.read("retained/" + name)).hexdigest()
        if project is not None:
            gui = project / editor.relative_to(root)
            for relative, digest in originals.items():
                file = project / relative
                if file.parent == gui / "src" and file.name in OUTPUTS:
                    continue
                if source_profile.sha(file) != (compiled[file.name] if file.parent == gui else digest):
                    raise ValueError("Changed staged ARM64 source: " + relative)
            for name in OUTPUTS:
                if (gui / "src" / name).read_bytes() != bundle.read("compiled/src/" + name):
                    raise ValueError("Changed staged ARM64 application: " + name)
            trees = {**{windows_retained.LIBRARIES[n]: row["compilerTree"] for n, row in libraries.items()},
                     **{Path("artifacts/text") / n: row for n, row in source_profile.profile()["trees"].items()}}
            if any(source_profile.tree_info(gui / path) != tree for path, tree in trees.items()):
                raise ValueError("Changed staged ARM64 compiler library")
    return {"sourceArchiveSha256": source_profile.sha(archive), "resolutionSha256": policy["resolutionSha256"],
            "compilerManifestSha256": compiled["Cargo.toml"], "compilerLockSha256": compiled["Cargo.lock"]}

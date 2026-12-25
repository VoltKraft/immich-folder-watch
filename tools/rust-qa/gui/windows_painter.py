"""Project the ordinary Windows x64 editor onto the source-reviewed WARP presenter."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tomllib
from zipfile import ZipFile

from gui import source_profile, windows_retained
from gui.compiler_inputs import project_sources

ROOT = source_profile.ROOT
TARGET = "x86_64-pc-windows-msvc"
SPIKE = source_profile.HERE.parent / "windows-cpu-paint"
PAINTER_LIBRARIES = {"egui-wgpu": Path("artifacts/gdi/egui-wgpu"),
             **{name: Path("artifacts/cpu") / name for name in ("hdrshot-egui-backend", "constify", "strength_reduce")}}
LIBRARIES = {**PAINTER_LIBRARIES, **windows_retained.LIBRARIES}
LIBRARY_MANIFEST = ("\n[target.'cfg(all(target_os = \"windows\", target_arch = \"x86_64\"))'.dependencies.cpu_painter]\n"
                    'package = "hdrshot-egui-backend"\nversion = "=0.2.0"\npath = "../../cpu/hdrshot-egui-backend"\n')
PATCHES = "".join(f'\n[patch.crates-io.{name}]\npath = "{LIBRARIES[name].as_posix()}"\n'
                  for name in ("egui-wgpu", "constify", "strength_reduce"))


def application_files(root):
    gui = root / "tools/rust-qa/gui"
    return [*project_sources(root, "windows"), *sorted((gui / "tests").glob("*.rs"))]


def stage_renderer(directory, renderer, package, members):
    """Use only the projected archive from this compiler's private directory source."""
    import kit_sources

    prefix = "egui-wgpu-" + renderer["version"]
    if prefix != kit_sources.EGUI or renderer["checksum"] != kit_sources.PINS[prefix]:
        raise ValueError("Unexpected upstream x64 renderer identity")
    archive = directory.parents[1] / "cache" / directory.name / (prefix + ".crate")
    if archive.is_symlink() or not archive.is_file():
        raise ValueError("Missing projected x64 renderer archive")
    raw = archive.read_bytes()
    if kit_sources.sha(raw) != kit_sources.DERIVED[prefix]:
        raise ValueError("Expected the projected x64 renderer archive")
    files = kit_sources.files(prefix, raw)
    package.mkdir(parents=True)
    for name, data in files.items():
        path = package / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    members["archives/" + archive.name] = raw


def stage(project, directory, *, fetch=False, env=None):
    """Build an ordinary editor in an independent project; all Cargo updates use its offline directory."""
    from gui.startup import vendor
    sys.path.insert(0, str(SPIKE))
    import cpu_build as measured

    canonical = source_profile.HERE
    gui = project / "tools/rust-qa/gui"
    for path in application_files(ROOT):
        dest = project / path.relative_to(ROOT)
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dest)
    shutil.copytree(source_profile.SOURCES, gui / "artifacts/text")
    for name, expected in source_profile.profile()["trees"].items():
        if source_profile.tree_info(gui / "artifacts/text" / name) != expected:
            raise ValueError(f"The staged GUI text source differs for {name}")
    config = project / ".cargo"
    config.mkdir()
    vendor.configure_cargo_home(config, directory)
    upstream = measured.upstream.prepare(measured.CACHE, fetch=fetch)
    manifest, lock = gui / "Cargo.toml", gui / "Cargo.lock"
    members = {"upstream-receipt.json": upstream.receipt.read_bytes()}
    windows_retained.prepare(gui, canonical, measured.warm.eframe_source, members)
    original_lock = tomllib.loads(lock.read_text(encoding="utf-8"))
    renderer, = [row for row in original_lock["package"] if row["name"] == "egui-wgpu"]
    package = gui / LIBRARIES["egui-wgpu"]
    stage_renderer(directory, renderer, package, members)
    pins = json.loads((SPIKE / "renderer-inputs.json").read_bytes())
    _, patch = measured.gdi.apply_renderer(gui, project, package, members, pins, SPIKE / "cpu-paint.patch")
    members["cpu-paint.patch"] = patch
    if PAINTER_LIBRARIES != {"egui-wgpu": measured.gdi.PRESENTER, **measured.LOCAL}:
        raise ValueError("The ordinary painter and measured renderer have different compiler paths")
    for name, source in upstream.sources.items():
        destination = gui / LIBRARIES[name]
        shutil.copytree(source, destination)
        pin = measured.PINS[name]
        filename = f"{name}-{pin['version']}.crate"
        members["archives/" + filename] = measured.upstream.checked(measured.CACHE / "archives" / filename,
                                                                    pin["sha256"], pin["bytes"])
    for path in upstream.notices.iterdir():
        members["notices/cpu/" + path.name] = path.read_bytes()
    eframe = json.loads(measured.warm.eframe_source.PINS.read_bytes())
    for key, notice in eframe["notices"].items():
        if key.startswith("eframe/"):
            members["notices/egui-wgpu/" + Path(key).name] = measured.prepare.checked(ROOT / notice["path"], notice["sha256"])
    members["notices/first-party/LICENSE"] = (ROOT / "LICENSE").read_bytes().replace(b"\r\n", b"\n")
    with (package / "Cargo.toml").open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(LIBRARY_MANIFEST)
    with manifest.open("a", encoding="utf-8", newline="\n") as handle:
        handle.write(PATCHES)
    cargo_env = {**(os.environ if env is None else env), "CARGO_HOME": str(config), "CARGO_NET_OFFLINE": "true"}
    subprocess.run(["cargo", "update", "--offline", "-p", "egui-wgpu@" + renderer["version"]],
                   cwd=gui, env=cargo_env, check=True)
    measured.check_lock(original_lock, tomllib.loads(lock.read_text(encoding="utf-8")))
    for path in LIBRARIES.values():
        for file in (gui / path).rglob("*"):
            if file.is_file():
                members["compiled/" + file.relative_to(gui).as_posix()] = file.read_bytes()
    members.update({"compiled/Cargo.toml": manifest.read_bytes(), "compiled/Cargo.lock": lock.read_bytes()})
    for path in application_files(ROOT):
        relative = path.relative_to(ROOT)
        members["canonical/" + relative.as_posix()] = path.read_bytes()
        projected = path.parent == canonical / "src" and path.name in windows_retained.APP_FILES
        if not projected and (path.parent != canonical or path.name not in ("Cargo.toml", "Cargo.lock")):
            if (project / relative).read_bytes() != members["canonical/" + relative.as_posix()]:
                raise ValueError(f"The staged editor source differs from the canonical input {relative}")
    for path in [Path(__file__), Path(windows_retained.__file__), SPIKE / "renderer-inputs.json", SPIKE / "upstream.json"]:
        members["tools/" + path.relative_to(source_profile.HERE.parent).as_posix()] = path.read_bytes()
    measured.warm.eframe_source.write_archive(project.parent / "cpu-source.zip", members)
    return gui


def receipt(folder):
    with ZipFile(folder / "cpu-source.zip") as bundle:
        compiled = {name: hashlib.sha256(bundle.read("compiled/" + name)).hexdigest() for name in ("Cargo.toml", "Cargo.lock")}
    return {"windowLifetime": "retained", "sourceArchiveSha256": source_profile.sha(folder / "cpu-source.zip"),
            "graphSha256": source_profile.sha(folder / "cpu-graph.json"),
            "compilerManifestSha256": compiled["Cargo.toml"], "compilerLockSha256": compiled["Cargo.lock"]}


def verify_application(root, archive):
    """Check the archive against this checkout, including all native integration-test roots."""
    with ZipFile(archive) as bundle:
        expected = {"canonical/" + f.relative_to(root).as_posix(): f for f in application_files(root)}
        if {name for name in bundle.namelist() if name.startswith("canonical/")} != set(expected):
            raise ValueError("Different canonical editor source inventory in the painter archive")
        for name, file in expected.items():
            if bundle.read(name) != file.read_bytes():
                raise ValueError(f"Different canonical editor compiler input {name}")
        gui = root / "tools/rust-qa/gui"
        windows_retained.verify_app(bundle, root)
        if bundle.read("compiled/Cargo.toml") != (gui / "Cargo.toml").read_bytes() + (windows_retained.CARGO_PATCHES + PATCHES).encode():
            raise ValueError("Different manifest projection for the ordinary Windows x64 editor")
        markers = {
            **{"tools/gui/" + name: gui / name for name in ("windows_painter.py", "windows_retained.py")},
            **{"tools/windows-cpu-paint/" + name: root / "tools/rust-qa/windows-cpu-paint" / name
               for name in ("renderer-inputs.json", "upstream.json")},
        }
        if any(bundle.read(name) != path.read_bytes() for name, path in markers.items()):
            raise ValueError("Different source reconstruction inputs for the ordinary x64 painter")
        if bundle.read("notices/first-party/LICENSE") != (root / "LICENSE").read_bytes().replace(b"\r\n", b"\n"):
            raise ValueError("The first-party presenter license differs")


def verify_stage(project, archive):
    """Bind the final compiler files to the immutable copies attested before the build."""
    gui = project / "tools/rust-qa/gui"
    with ZipFile(archive) as bundle:
        for name in ("Cargo.toml", "Cargo.lock"):
            if (gui / name).read_bytes() != bundle.read("compiled/" + name):
                raise ValueError("Cargo changed the staged painter manifest or lock")
        for name in windows_retained.APP_FILES:
            if (gui / "src" / name).read_bytes() != bundle.read("compiled/src/" + name):
                raise ValueError("The staged ordinary editor source changed during compilation: " + name)
        for path in application_files(ROOT):
            if path.parent == source_profile.HERE / "src" and path.name in windows_retained.APP_FILES:
                continue
            relative = path.relative_to(ROOT)
            if path not in (source_profile.HERE / "Cargo.toml", source_profile.HERE / "Cargo.lock"):
                if (project / relative).read_bytes() != bundle.read("canonical/" + relative.as_posix()):
                    raise ValueError(f"The compiler's staged first-party source changed: {relative}")
        for directory in LIBRARIES.values():
            prefix = "compiled/" + directory.as_posix() + "/"
            files = {name.removeprefix(prefix): hashlib.sha256(bundle.read(name)).hexdigest()
                     for name in bundle.namelist() if name.startswith(prefix)}
            actual = {f.relative_to(gui / directory).as_posix(): source_profile.sha(f)
                      for f in (gui / directory).rglob("*") if f.is_file()}
            if actual != files:
                raise ValueError(f"The staged painter library changed during compilation: {directory}")
        for name, expected in source_profile.profile()["trees"].items():
            if source_profile.tree_info(gui / "artifacts/text" / name) != expected:
                raise ValueError(f"The staged text source changed during compilation: {name}")

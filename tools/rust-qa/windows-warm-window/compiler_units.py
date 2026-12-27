"""Authenticate a reconstructed library from the Cargo stream and its actual build outputs."""
import hashlib
import json
from pathlib import Path


VARIANT_INPUTS = (
    "candidate.patch", "presentation.patch", "dispatch.patch", "retained-hidden-input.patch",
    "eframe-hidden-input.patch", "eframe-source.json", "eframe_source.py", "loop_wake.rs",
    "language-profile.json", "winit-retained-visibility.patch", "winit-source.json", "compiler_units.py",
    "windows_present.rs", "dwm_transitions.rs", "ui_trace.rs", "win32_clock.rs", "build.py",
)


def language_profile():
    return json.loads(Path(__file__).with_name("language-profile.json").read_bytes())


def language_build(canonical_lock, canonical_manifest):
    matches = [build for build in language_profile()["builds"]
               if build["retained"]["canonicalLockSha256"] == canonical_lock]
    if not matches:
        return None
    for build in matches:
        if build["retained"]["canonicalManifestSha256"] == canonical_manifest:
            return build
    raise ValueError("Changed source input: canonical Cargo.toml")


def retained_pins(base, canonical_lock, canonical_manifest):
    """Select the reviewed manifest/lock pair without changing the legacy source receipt."""
    if canonical_lock == base["canonicalLockSha256"] and canonical_manifest == base["canonicalManifestSha256"]:
        return base
    build = language_build(canonical_lock, canonical_manifest)
    if build is None:
        raise ValueError("Unreviewed canonical GUI lock for Windows reconstruction")
    return {**base, **build["retained"]}


def compiled_library(messages, gui, build, package, features):
    name = package.name
    crate = name.replace("-", "_")
    manifest = package / "Cargo.toml"
    crate_root = package / "src/lib.rs"
    finished = {"reason": "build-finished", "success": True}
    units = [item for item in messages if item.get("reason") == "compiler-artifact"
             and item["target"]["name"] == crate and item["target"]["kind"] == ["lib"]]
    if (len(units) != 1 or not messages or messages[-1] != finished
            or sum(item["reason"] == "build-finished" for item in messages) != 1
            or Path(units[0]["manifest_path"]).resolve() != (gui / manifest).resolve()
            or Path(units[0]["target"]["src_path"]).resolve() != (gui / crate_root).resolve()
            or sorted(units[0]["features"]) != sorted(features)):
        raise ValueError(f"The release compiler did not build the selected retained {name} source and features")
    build = build.resolve()
    files = [Path(filename).resolve() for filename in units[0]["filenames"]]
    libraries = [f for f in files if f.suffix == ".rlib" and (f.stem == "lib" + crate or f.stem.startswith("lib" + crate + "-"))]
    if len(libraries) != 1 or len(set(files)) != len(files) or any(not f.is_relative_to(build) or not f.is_file() for f in files):
        raise ValueError(f"Missing or ambiguous retained {name} compiler outputs")
    outputs = {}
    for path in files:
        with path.open("rb") as stream:
            outputs[path.relative_to(build).as_posix()] = hashlib.file_digest(stream, "sha256").hexdigest()
    return {"manifest": manifest.as_posix(), "crateRoot": crate_root.as_posix(), "features": sorted(features), "outputs": outputs}

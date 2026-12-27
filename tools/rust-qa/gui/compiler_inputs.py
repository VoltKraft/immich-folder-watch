"""Verify native Cargo compiler units against the audited GUI package and feature choices."""
import json
from pathlib import PurePosixPath
import tomllib
from urllib.parse import unquote


def linux_project_sources(project):
    return project_sources(project, "linux")


def project_sources(project, target_os):
    """List the first-party inputs of the ordinary binary for this target OS."""
    qa = project / "tools/rust-qa"
    gui = qa / "gui"
    lifecycle = project / "rust/crates/desktop-lifecycle"
    paths = [gui / "Cargo.toml", gui / "Cargo.lock", *sorted((gui / "src").glob("*.rs")),
             gui / "src/tray-icon.argb", project / "rust/Cargo.toml", lifecycle / "Cargo.toml",
             lifecycle / "src/lib.rs"]
    legacy = gui / "src/linux_legacy.rs"
    product_socket = "rust/apps/immich-folder-watch/src/linux_legacy.rs"
    if target_os == "linux" and legacy.is_file() and product_socket in legacy.read_text(encoding="utf-8"):
        paths.append(project / product_socket)
    manifest = tomllib.loads((gui / "Cargo.toml").read_text(encoding="utf-8"))
    specific = manifest["target"][f'cfg(target_os = "{target_os}")']["dependencies"]
    selected = [deps["ifw-yaml-assessment"] for deps in (manifest["dependencies"], specific)
                if "ifw-yaml-assessment" in deps]
    if selected:
        if selected != [{"path": "../yaml"}]:
            raise ValueError("Expected the sibling reviewed YAML library for the GUI")
        yaml = qa / "yaml"
        paths.extend([yaml / "Cargo.toml", *sorted((yaml / "src").rglob("*.rs"))])
    return paths


def verify_gui_units(log, expected, *, project=PurePosixPath("/project"), vendor=PurePosixPath("/vendor"),
                     executable=PurePosixPath("/build/release/native-gui-assessment"), extra_local=None):
    units = [json.loads(line) for line in log.read_bytes().splitlines()]
    native_path = type(project)
    features = {}
    local = {"native-gui-assessment": "tools/rust-qa/gui", "ifw-yaml-assessment": "tools/rust-qa/yaml",
             "desktop-lifecycle": "rust/crates/desktop-lifecycle",
             **{name: "tools/rust-qa/gui/artifacts/text/" + name for name in ("egui", "epaint", "unicode-bidi")}}
    if extra_local:
        local.update(extra_local)
    linked_local = set()
    for item in units:
        if item["reason"] != "compiler-artifact":
            continue
        source, identity = item["package_id"].rsplit("#", 1)
        name, version = (identity.split("@", 1) if "@" in identity else
                         (PurePosixPath(unquote(source)).name, identity))
        manifest = native_path(item["manifest_path"])
        if name in local:
            directory = project / local[name]
            correct = source.startswith("path+file:")
        else:
            directory = vendor / (name + "-" + version)
            correct = source == "registry+https://github.com/rust-lang/crates.io-index"
        if not correct or manifest != directory / "Cargo.toml":
            raise ValueError(f"Unexpected compiler source for {name} {version}")
        if extra_local and name in extra_local:
            crate = {"egui-wgpu": "egui_wgpu", "hdrshot-egui-backend": "egui_software_backend",
                     "constify": "constify", "strength_reduce": "strength_reduce", "eframe": "eframe", "winit": "winit"}[name]
            kind = "proc-macro" if name == "constify" else "lib"
            target = item["target"]
            source_file = directory / "src/lib.rs"
            if name == "winit" and target["kind"] == ["custom-build"]:
                crate, kind, source_file = "build-script-build", "custom-build", directory / "build.rs"
            if target["name"] != crate or target["kind"] != [kind] or native_path(target["src_path"]) != source_file:
                raise ValueError(f"Unexpected painter compiler target for {name}")
            if kind != "custom-build":
                linked_local.add(name)
        if name == "ifw-yaml-assessment" and (item["target"]["kind"] != ["lib"]
                or native_path(item["target"]["src_path"]) != directory / "src/lib.rs"):
            raise ValueError("The GUI must link the audited YAML library entry point")
        features.setdefault(name + " v" + version, set()).add(tuple(sorted(item["features"])))
    app = [i for i in units if i.get("executable") and native_path(i["executable"]) == executable]
    expected_local = {package.split()[0] for package in expected}.intersection(extra_local or ())
    if (not units or units[-1] != {"reason": "build-finished", "success": True} or len(app) != 1
            or linked_local != expected_local
            or {k: sorted(v) for k, v in features.items()} != {k: sorted(map(tuple, v)) for k, v in expected.items()}
            or native_path(app[0]["target"]["src_path"]) != project / "tools/rust-qa/gui/src/main.rs"):
        raise ValueError("The linked native application and its dependency graph differ from the qualified inputs")
    return sum(item["reason"] == "compiler-artifact" for item in units)

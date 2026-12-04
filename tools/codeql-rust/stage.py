"""Stage the independently reviewed product compiler inputs for offline Rust extraction."""
import argparse
import errno
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib

ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / "tools/rust-qa"
sys.path.insert(0, str(QA))
from gui import source_profile
from gui.startup import vendor


def prepare_gui(fetch):
    registry = Path(os.environ.get("CARGO_HOME", ROOT / "artifacts/rust/cargo-home")) / "registry"
    gui = QA / "gui"
    approved = source_profile.prepare(fetch=fetch, registry=registry)
    locked = vendor.locked(gui)
    if not vendor.locked(ROOT / "rust/desktop").items() <= locked.items():
        raise ValueError("Desktop lock differs from the reviewed GUI registry")
    expected = vendor.GUI_LOCK_RECEIPTS[source_profile.sha(gui / "Cargo.lock")]
    cache = ROOT / "artifacts/rust/gui-registry" / expected
    if fetch and not cache.exists():
        cache.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache.parent) as scratch:
            fresh = Path(scratch) / "reviewed"
            registries = [registry, *(home / "registry" for home in vendor.local_caches())]
            vendor.prepare(fresh, registries, True, selected=locked, receipt_sha=expected)
            try:
                fresh.rename(cache)
            except OSError as error:
                if error.errno not in (errno.ENOTEMPTY, errno.EEXIST) or not cache.is_dir():
                    raise
    directory = vendor.compiler_directory(registry, gui)
    return directory, approved, expected


def configure_workspace(source):
    path = source / "rust/.cargo/config.toml"
    original = (ROOT / "rust/.cargo/config.toml").read_bytes()
    if path.read_bytes() != original:
        raise ValueError("Staged workspace Cargo configuration differs from the selected checkout")
    text = original.decode()
    inputs = tomllib.loads(text)
    # Both third-party sources have already been authenticated by workspace_sources.py.
    for field, relative in (("directory", inputs["source"]["reviewed-workspace"]["directory"]),
                            ("path", inputs["patch"]["crates-io"]["hyper-util"]["path"])):
        absolute = (ROOT / "rust" / relative).resolve(strict=True)
        if absolute.is_relative_to(source.resolve()):
            raise ValueError("Keep third-party compiler sources outside the first-party extraction")
        location = field + " = " + json.dumps(relative)
        if text.count(location) != 1:
            raise ValueError("Cannot relocate reviewed compiler source: " + relative)
        text = text.replace(location, field + " = " + json.dumps(absolute.as_posix()))
    # Cargo merges ancestor config tables. Inheriting the worker's hyper-util override in
    # the desktop would add an unused patch to its lock and invalidate frozen resolution.
    text, header, patch = text.partition("\n[patch.crates-io]\n")
    if not header or set(tomllib.loads(patch)) != {"hyper-util"}:
        raise ValueError("Unexpected workspace-only Cargo patch")
    workspace = source / "rust/Cargo.toml"
    if workspace.read_bytes() != (ROOT / "rust/Cargo.toml").read_bytes():
        raise ValueError("Staged workspace manifest differs from the checkout")
    with workspace.open("a", encoding="utf-8", newline="\n") as file:
        file.write(header + patch)
    # The shared parser and product workspace use the filtered storage and transport sources.
    for output in (path, source / ".cargo/config.toml"):
        output.parent.mkdir(exist_ok=True)
        output.write_text(text, encoding="utf-8", newline="\n")


def configure_desktop(source, gui_registry, approved):
    desktop = source / "rust/desktop"
    manifest = desktop / "Cargo.toml"
    if manifest.read_bytes() != (ROOT / "rust/desktop/Cargo.toml").read_bytes():
        raise ValueError("Staged desktop manifest differs from the selected checkout")
    original = manifest.read_text(encoding="utf-8")
    gui = QA / "gui"
    patches = tomllib.loads(original)["patch"]["crates-io"]
    if set(patches) != {"egui", "epaint"}:
        raise ValueError("Unexpected first-party desktop source overrides")
    for name, item in patches.items():
        expected = source_profile.SOURCES / name
        if (ROOT / "rust/desktop" / item["path"]).resolve(strict=True) != expected or expected.is_relative_to(source):
            raise ValueError("Unexpected desktop text engine source")
        old = 'path = ' + json.dumps(item["path"])
        if original.count(old) != 1:
            raise ValueError("Ambiguous desktop source override")
        original = original.replace(old, 'path = ' + json.dumps(str(expected)))
    manifest.write_text(original, encoding="utf-8", newline="\n")

    # The ordinary desktop and product worker intentionally have different directory
    # sources. Even equal registry checksums may have different audited source filters.
    if gui_registry.resolve(strict=True).is_relative_to(source):
        raise ValueError("Keep the GUI registry outside the first-party extraction")
    for package in (desktop, source / "rust/desktop-tray"):
        config = package / ".cargo/config.toml"
        config.parent.mkdir()
        config.write_text('[source.crates-io]\nreplace-with = "reviewed-gui"\n'
                          '[source.reviewed-gui]\ndirectory = ' + json.dumps(str(gui_registry)) + '\n',
                          encoding="utf-8", newline="\n")
    fonts = source / "tools/rust-qa/gui/artifacts/fonts"
    fonts.mkdir(parents=True)
    for name, asset in approved["fonts"].items():
        target = fonts / name
        shutil.copyfile(gui / "artifacts/fonts" / name, target)
        if source_profile.sha(target) != asset["sha256"]:
            raise ValueError("Staged GUI font differs from the review")


def verify_metadata(source, target, directory):
    desktop = source / "rust/desktop"
    lock_sha = source_profile.sha(desktop / "Cargo.lock")
    if lock_sha != source_profile.sha(ROOT / "rust/desktop/Cargo.lock"):
        raise ValueError("The desktop lock differs from the reviewed checkout")
    data = subprocess.check_output(["cargo", "metadata", "--frozen", "--format-version", "1",
                                    "--filter-platform", target], cwd=desktop)
    report = json.loads(data)
    packages = report["packages"]
    local = {"immich-folder-watch-desktop": desktop, "desktop-lifecycle": source / "rust/crates/desktop-lifecycle",
             "desktop-tray": source / "rust/desktop-tray"}
    if target == "x86_64-unknown-linux-gnu":
        local["safe-fs"] = source / "rust/crates/safe-fs"
    local.update({name: source_profile.SOURCES / name for name in ("egui", "epaint", "unicode-bidi")})
    resolved = set()
    for item in packages:
        manifest_dir = Path(item["manifest_path"]).resolve(strict=True).parent
        if item["source"] is None:
            name = item["name"]
            if name in resolved or local.get(name) != manifest_dir:
                raise ValueError("The desktop resolved different local compiler sources")
            resolved.add(name)
        elif manifest_dir != directory / (item["name"] + "-" + item["version"]):
            raise ValueError("The desktop resolved a dependency outside its reviewed registry package")
    if resolved != local.keys():
        raise ValueError("The desktop is missing reviewed local compiler sources")
    root = next(node for node in report["resolve"]["nodes"] if node["id"] == report["resolve"]["root"])
    dependencies = sorted(dep["name"] for dep in root["deps"])
    platform_deps = {"windows"} if target.endswith("-windows-msvc") else {"zbus", "safe_fs", "blocking"}
    if not {"desktop_lifecycle", "desktop_tray", "eframe", "serde_json", *platform_deps} <= set(dependencies):
        raise ValueError("Incomplete native desktop dependency metadata")
    return {"packages": len(packages), "desktopLockSha256": lock_sha, "directDependencies": dependencies}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("target", choices=("x86_64-unknown-linux-gnu", "x86_64-pc-windows-msvc"))
    parser.add_argument("--fetch", action="store_true", help="acquire missing checksum-pinned original inputs")
    args = parser.parse_args()
    directory, approved, receipt = prepare_gui(args.fetch)
    source = args.source.resolve(strict=True)
    configure_workspace(source)
    configure_desktop(source, directory, approved)
    report = verify_metadata(source, args.target, directory)
    print(json.dumps({"target": args.target, "registrySha256": receipt, "textTrees": approved["trees"],
                      "fontSha256": {name: asset["sha256"] for name, asset in approved["fonts"].items()},
                      **report}, indent=2))

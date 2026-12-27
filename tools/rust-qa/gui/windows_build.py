"""Bind the ordinary Windows compiler and local test kit to the reviewed Cargo directory."""
import json
from pathlib import Path, PureWindowsPath
import shutil
import subprocess

from gui import source_profile
from gui.compiler_inputs import project_sources, verify_gui_units
from gui.startup import vendor


def prepare(private, env, manifest):
    # The acquisition Cargo home holds the original archives. No compiler uses its unpacked registry.
    registry = Path(env["CARGO_HOME"]) / "registry"
    lock = source_profile.sha(manifest.with_name("Cargo.lock"))
    directory = vendor.prepare(private / "r", [registry], False, selected=vendor.locked(manifest.parent),
                               receipt_sha=vendor.GUI_LOCK_RECEIPTS[lock])
    home = private / "h"
    home.mkdir()
    vendor.configure_cargo_home(home, directory)
    return directory, {**env, "CARGO_HOME": str(home), "CARGO_TARGET_DIR": str(private / "t"), "CARGO_NET_OFFLINE": "true"}


def compiler_units(stream, graph, project, directory, executable, *, painter=None, retained=False):
    if (not project.is_absolute() or not directory.is_absolute() or directory.parts[-4:] != ("r", "registry", "src", "reviewed")
            or executable != directory.parents[3] / "t/release/native-gui-assessment.exe"):
        raise ValueError("Unexpected Windows compiler directory or release image")
    packages = json.loads(graph)["packages"]
    features = {p["name"] + " v" + p["version"]: p["featureSets"] for p in packages}
    local = None
    if retained:
        from gui import windows_retained
        if painter is not None or project != directory.parents[3] / "project":
            raise ValueError("Unexpected staged Windows ARM64 editor inputs")
        local = {name: "tools/rust-qa/gui/" + p.as_posix() for name, p in windows_retained.LIBRARIES.items()}
    if painter is not None:
        from gui import windows_painter
        if project != directory.parents[3] / "project":
            raise ValueError("Unexpected staged Windows x64 editor project")
        features = painter
        local = {name: "tools/rust-qa/gui/" + path.as_posix() for name, path in windows_painter.LIBRARIES.items()}
    return verify_gui_units(stream, features, project=project, vendor=directory, executable=executable, extra_local=local)


def release_sources(project):
    lock = project / "tools/rust-qa/gui/Cargo.lock"
    return {p.relative_to(project).as_posix(): source_profile.sha(p)
            for p in project_sources(project, "windows") if p != lock}


def release_compiler_files(sources, *, painter=False, retained=False):
    if "tools/rust-qa/yaml/Cargo.toml" in sources:
        return ("compiler.jsonl", "registry-sources.json", *(("cpu-graph.json", "cpu-source.zip") if painter else ()),
                *(("arm64-source.zip",) if retained else ()))
    return ()


def verify_painter_inputs(project, receipt, folder, *, comparison=False):
    """Read the actual x64 renderer and retained-window compiler sources before accepting their units."""
    if receipt.get("rendererProfile") == "comparison-wgpu":
        if not comparison or "painter" in receipt:
            raise ValueError("The explicit WGPU control cannot stand in for the ordinary x64 editor")
        return None
    if "painter" in receipt:
        from gui import windows_painter
        from gui.windows_painter_audit import verify_graph
        if receipt.get("rendererProfile") != "ordinary-x64-warp" or receipt["painter"] != windows_painter.receipt(folder):
            raise ValueError("The Windows x64 compiled painter lock, graph or source archive differs")
        windows_painter.verify_application(project, folder / "cpu-source.zip")
        return verify_graph(folder / "graph.json", folder / "cpu-source.zip", folder / "cpu-graph.json")
    revision = receipt.get("source", receipt.get("revision"))
    if not revision or not isinstance(revision, str) or len(revision) != 40:
        raise ValueError("Missing x64 GUI compiler revision")
    tree = subprocess.check_output(["git", "ls-tree", revision, "--", "tools/rust-qa/gui/windows_painter.py"],
                                   cwd=project)
    if tree or receipt.get("rendererProfile") is not None:
        raise ValueError("The selected revision requires the ordinary x64 painter evidence")
    return None


def verify_arm64_inputs(project, receipt, folder, *, comparison=False):
    from gui import windows_arm64
    profile = receipt.get("rendererProfile")
    if profile == windows_arm64.PROFILE:
        if ("painter" in receipt or receipt.get("windowLifetime") != "retained"
                or receipt.get("retained") != windows_arm64.verify(project, folder / windows_arm64.ARCHIVE)):
            raise ValueError("The ARM64 editor differs from the ordinary retained DX12 compiler evidence")
        return True
    if profile == "comparison-wgpu" and comparison and not {"painter", "retained", "windowLifetime"}.intersection(receipt):
        return False
    revision = receipt.get("source", receipt.get("revision"))
    if (profile is not None or {"painter", "retained", "windowLifetime"}.intersection(receipt)
            or not isinstance(revision, str) or len(revision) != 40
            or subprocess.check_output(["git", "ls-tree", revision, "--", "tools/rust-qa/gui/windows_arm64.py"], cwd=project)):
        raise ValueError("The selected revision requires the ordinary ARM64 DX12 evidence")
    return False


def verify_release_sources(project, receipt, folder, target, sources, *, comparison=False):
    policy = json.loads((project / "rust/audit/gui-profile.json").read_bytes())
    graph = folder / "graph.json"
    lock = source_profile.sha(project / "tools/rust-qa/gui/Cargo.lock")
    if (receipt["compilerSources"] != sources or receipt["target"] != target
            or not (lock == receipt["lockSha256"] == policy["lockSha256"])
            or not (source_profile.sha(graph) == receipt["graphSha256"] == policy["targetReportSha256"][target])):
        raise ValueError("The Windows GUI compiler inputs, lock or native graph differ from the checkout")
    painter = (verify_painter_inputs(project, receipt, folder, comparison=comparison)
               if target == "x86_64-pc-windows-msvc" else None)
    retained = (target == "aarch64-pc-windows-msvc" and verify_arm64_inputs(project, receipt, folder, comparison=comparison))
    if release_compiler_files(sources):
        stream = folder / "compiler.jsonl"
        registry = folder / "registry-sources.json"
        if (not stream.is_file() or not registry.is_file()
                or receipt.get("compilerStreamSha256") != source_profile.sha(stream)
                or not (source_profile.sha(registry) == receipt.get("registryReceiptSha256") == vendor.GUI_LOCK_RECEIPTS[lock])):
            raise ValueError("The original Windows compiler stream or reviewed registry receipt differs")
        units = compiler_units(stream, graph.read_bytes(), PureWindowsPath(receipt["compilerProject"]),
                               PureWindowsPath(receipt["compilerDirectory"]), PureWindowsPath(receipt["compilerExecutable"]),
                               painter=painter, retained=retained)
        if receipt["compilerUnits"] != units:
            raise ValueError("The Windows release compiler unit count differs from its original stream")


def release_evidence(output, project, directory, executable, lock, *, painter=None, retained=False):
    stream = output / "compiler.jsonl"
    units = compiler_units(stream, (output / "graph.json").read_bytes(), project, directory, executable, painter=painter, retained=retained)
    inventory = output / "registry-sources.json"
    shutil.copyfile(directory.parents[2] / inventory.name, inventory)
    digest = source_profile.sha(inventory)
    if digest != vendor.GUI_LOCK_RECEIPTS[lock]:
        raise ValueError("The Windows GUI registry receipt differs from the reviewed compiler source")
    return {"compilerStreamSha256": source_profile.sha(stream), "compilerUnits": units, "registryReceiptSha256": digest,
            "compilerProject": str(project), "compilerDirectory": str(directory), "compilerExecutable": str(executable)}

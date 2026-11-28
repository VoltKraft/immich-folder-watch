"""Bind the ordinary Windows compiler and local test kit to the reviewed Cargo directory."""
import json
from pathlib import Path
import shutil

from gui import source_profile
from gui.compiler_inputs import verify_gui_units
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


def compiler_units(stream, graph, project, directory, executable):
    if (not project.is_absolute() or not directory.is_absolute() or directory.parts[-4:] != ("r", "registry", "src", "reviewed")
            or executable != directory.parents[3] / "t/release/native-gui-assessment.exe"):
        raise ValueError("Unexpected Windows compiler directory or release image")
    packages = json.loads(graph)["packages"]
    features = {p["name"] + " v" + p["version"]: p["featureSets"] for p in packages}
    return verify_gui_units(stream, features, project=project, vendor=directory, executable=executable)


def release_evidence(output, project, directory, executable, lock):
    stream = output / "compiler.jsonl"
    units = compiler_units(stream, (output / "graph.json").read_bytes(), project, directory, executable)
    inventory = output / "registry-sources.json"
    shutil.copyfile(directory.parents[2] / inventory.name, inventory)
    digest = source_profile.sha(inventory)
    if digest != vendor.GUI_LOCK_RECEIPTS[lock]:
        raise ValueError("The Windows GUI registry receipt differs from the reviewed compiler source")
    return {"compilerStreamSha256": source_profile.sha(stream), "compilerUnits": units, "registryReceiptSha256": digest,
            "compilerProject": str(project), "compilerDirectory": str(directory), "compilerExecutable": str(executable)}

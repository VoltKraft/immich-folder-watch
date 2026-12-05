"""Authenticate the ordinary Windows x64 editor independently from its inventory worker."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
QA, ROOT = HERE.parent, HERE.parents[2]
# Embedded Python can omit the script directory. On ordinary Python its storage.py
# would shadow the QA storage namespace while importing the compiler verifier.
original_path = sys.path.copy()
try:
    sys.path[:] = [str(QA), str(QA / "windows-launcher"), *[p for p in original_path if Path(p).resolve() != HERE]]
    import local_tray
    from gui import source_profile, windows_build
finally:
    sys.path[:] = original_path

TARGET = local_tray.TARGET
sha = local_tray.file_sha


def desktop_image(archive, expected, head, destination):
    if sha(archive) != expected:
        raise ValueError("The ordinary desktop ZIP differs from its supplied Actions digest")
    destination.mkdir()
    with ZipFile(archive) as kit:
        build = json.loads(kit.read("build.json"))
        if build["source"] != head or build["target"] != TARGET or not build.get("painter"):
            raise ValueError("Expected the ordinary integrated Windows x64 compiler at the selected revision")
        sources = windows_build.release_sources(ROOT)
        names = ["build.json", "graph.json", local_tray.GUI,
                 *windows_build.release_compiler_files(sources, painter=True)]
        if (sorted(kit.namelist()) != sorted(names) or any(Path(n).name != n for n in names)
                or sum(row.file_size for row in kit.infolist()) > 512 * 1024**2):
            raise ValueError("Unexpected members in the ordinary desktop compiler ZIP")
        for name in names:
            with kit.open(name) as src, (destination / name).open("xb") as dst:
                shutil.copyfileobj(src, dst)
    windows_build.verify_release_sources(ROOT, build, destination, TARGET, sources)
    image = destination / local_tray.GUI
    approved = source_profile.profile()
    if (sha(image) != build["binarySha256"] or build["sourceTrees"] != approved["trees"]
            or build["fallbackFonts"] != approved["fonts"] or build["textNotices"] != approved["noticeFiles"]
            or build["sourceProfileSha256"] != sha(source_profile.REVIEW)
            or build["sourceReconstructionSha256"] != sha(Path(source_profile.__file__))):
        raise ValueError("The ordinary GUI image, audited text resources or reconstruction differs")
    return image, build


def canonical_pair(archive, digest, head, directory):
    receipt, _ = local_tray.stage(archive, digest, directory)
    if receipt["revision"] != head:
        raise ValueError("The original tray compiler did not build the requested revision")
    folder = directory / "canonical"
    folder.mkdir()
    gui = folder / local_tray.GUI
    worker = directory / local_tray.WORKER
    key = "canonical/" + gui.name
    with ZipFile(archive) as kit, kit.open(key) as src, gui.open("xb") as dst:
        shutil.copyfileobj(src, dst)
    images = {"gui": local_tray.file_sha(gui), "worker": local_tray.file_sha(worker)}
    if images != {"gui": receipt["files"][key], "worker": receipt["inventory"]["worker"]}:
        raise ValueError("Unexpected canonical GUI or inventory worker after staging")
    return gui, worker, images, receipt


def select_pair(archive, digest, head, directory, desktop=None, desktop_digest=None, *, archived_scan_observer=False):
    """Return the ordinary GUI, inventory worker and receipts of their original compiler(s)."""
    if not re.fullmatch(r"[0-9a-f]{40}", head) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Expected the full compiler revision and the Actions SHA-256 of its tray ZIP")
    if (desktop is None) != (desktop_digest is None) or (
            desktop_digest is not None and not re.fullmatch(r"[0-9a-f]{64}", desktop_digest)):
        raise ValueError("Supply the ordinary desktop ZIP and its original Actions SHA-256 together")
    if desktop is None:
        painter = subprocess.check_output(["git", "ls-tree", head, "--", "tools/rust-qa/gui/windows_painter.py"], cwd=ROOT)
        if painter:
            raise ValueError("This compiler revision requires the ordinary desktop ZIP in addition to the tray ZIP")
        gui, worker, images, tray = canonical_pair(archive, digest, head, directory)
        with ZipFile(archive) as kit:
            control = json.loads(kit.read("canonical/build.json"))
        if ("rendererProfile" in control or "painter" in control or images["gui"] == tray["files"][local_tray.GUI]):
            raise ValueError("The historical ordinary window cannot use a renderer comparison control")
        return gui, worker, images, {"compilerReceipt": tray["files"]["canonical/build.json"],
                                     "compilerRun": tray["run"], "compilerAttempt": tray["attempt"]}

    selection = {"scan_observer_revision": head} if archived_scan_observer else {}
    tray, _ = local_tray.stage(archive, digest, directory, **selection)
    if tray["revision"] != head:
        raise ValueError("The inventory worker and ordinary editor need the same compiler revision")
    gui, build = desktop_image(desktop, desktop_digest, head, directory / "ordinary")
    worker = directory / local_tray.WORKER
    images = {"gui": sha(gui), "worker": sha(worker)}
    if (images["worker"] != tray["inventory"]["worker"] or images["gui"] != build["binarySha256"]
            or images["gui"] in (tray["files"]["canonical/" + local_tray.GUI], tray["files"][local_tray.GUI])):
        raise ValueError("Expected the ordinary desktop PE and the inventory worker from the verified tray ZIP")
    receipt = {
        "compilerReceipt": sha(gui.parent / "build.json"), "desktopArchiveSha256": desktop_digest,
        "trayArchiveSha256": digest, "workerCompilerRun": tray["run"], "workerCompilerAttempt": tray["attempt"],
    }
    # desktop_image independently verified the compiler's archived painter sources and units.
    painter = build["painter"]
    if "windowLifetime" in painter:
        if painter["windowLifetime"] != "retained":
            raise ValueError("Unknown ordinary CPU painter window lifetime in the compiler receipt")
        receipt["windowLifetime"] = painter["windowLifetime"]
    return gui, worker, images, receipt

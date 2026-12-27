"""Stage the authenticated inputs for both portable x64 builds, without fetching."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tomllib

import kit_base64
import kit_fixtures
import zbus_removal

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools/rust-qa"))
import kit_sources
sys.path.insert(0, str(ROOT / "tools/rust-qa/prototype"))
from package import NOTICES
from portable_notices import INVENTORY, INVENTORY_SHA

LOCKS = ("rust/Cargo.lock", "rust/desktop/Cargo.lock", "tools/rust-qa/gui/Cargo.lock", "tools/rust-qa/yaml/Cargo.lock")
CRATES_IO = "registry+https://github.com/rust-lang/crates.io-index"
ARTIFACTS = Path("artifacts/rust")
CARGO_HOME = ARTIFACTS / "assessment-cache"
REGISTRY = CARGO_HOME / "registry/cache/reviewed"
GUI = ARTIFACTS / "gui-source-inputs"
REALTIME = ARTIFACTS / "realtime-sources"
NOTICE_DIR = ARTIFACTS / "combined-profile/qualified-notices-7517e3b/first"
INVENTORY_PATH = INVENTORY.relative_to(ROOT)
CURRENT = ARTIFACTS / "combined-profile/runs/candidate/inventory.json"
TARGET = "x86_64-unknown-linux-gnu"


def git_blob(revision, name):
    return subprocess.check_output(["git", "cat-file", "blob", revision + ":" + name], cwd=ROOT)


def pin(pins, filename, digest):
    if (not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.+\-]*", filename)
            or not re.fullmatch(r"[0-9a-f]{64}", digest)):
        raise ValueError(f"Invalid source filename or digest: {filename}")
    if pins.setdefault(filename, digest) != digest:
        raise ValueError(f"Conflicting source pins for {filename}")


def registry_pins(revision):
    archives, locks = {}, {}
    for path in LOCKS:
        raw = git_blob(revision, path)
        locks[path] = hashlib.sha256(raw).hexdigest()
        for row in tomllib.loads(raw.decode("utf-8"))["package"]:
            source = row.get("source")
            if source is None and "checksum" not in row:
                continue
            if source != CRATES_IO or "checksum" not in row:
                raise ValueError(f"Unsupported Cargo source for {row['name']} in {path}")
            pin(archives, row["name"] + "-" + row["version"] + ".crate", row["checksum"])
    if zbus_removal.reduced(locks):
        for name in archives:
            zbus_removal.check_path(name)
        if archives.get(zbus_removal.ATSPI + ".crate") != zbus_removal.ATSPI_CRATE:
            raise ValueError("Missing original AT-SPI archive")
    elif zbus_removal.ATSPI + ".crate" in archives and "zbus-lockstep-0.5.2.crate" not in archives:
        raise ValueError("Review updated desktop and GUI source pins")
    return archives, locks


def gui_pins(revision, review):
    originals = {}
    for category in ("originals", "fonts"):
        for filename, record in review[category].items():
            pin(originals, filename, record["sha256"])
    desktop = tomllib.loads(git_blob(revision, "rust/desktop/Cargo.lock").decode("utf-8"))
    for name, digest in review["baseCrates"].items():
        version, = (p["version"] for p in desktop["package"] if p["name"] == name and "source" not in p)
        pin(originals, name + "-" + version + ".crate", digest)
    return originals


def put(root, relative, digest, candidates, files):
    source = next((p for p in candidates if p.is_file()), None)
    if source is None:
        raise FileNotFoundError(f"Missing original {relative.name}, SHA-256 {digest}")
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    observed = hashlib.sha256()
    with source.open("rb") as incoming, target.open("xb") as out:
        while block := incoming.read(1024 * 1024):
            observed.update(block)
            out.write(block)
    if observed.hexdigest() != digest:
        raise ValueError(f"Original checksum differs for {relative.name} in {source.parent}")
    files[relative.as_posix()] = {"bytes": target.stat().st_size, "sha256": digest}


def stage_review(revision, root, files, source):
    """Retain only the authenticated inventory and target features needed for offline notices."""
    review = json.loads(git_blob(revision, "tools/rust-qa/combined-profile/review.json"))
    if source.name != "inventory.json":
        raise ValueError("Expected the regenerated inventory.json")
    target = TARGET + ".json"
    inventory = json.loads(source.read_bytes())
    features = json.loads((source.parent / target).read_bytes())["features"]
    for path, data, pin_sha in [
            (CURRENT, inventory, review["inventorySha256"]),
            (CURRENT.parent / target, features, review["targets"][TARGET]["normalBuildFeatureSetsSha256"])]:
        raw = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
        if hashlib.sha256(raw).hexdigest() != pin_sha:
            raise ValueError("Unreviewed source inventory or feature set")
        if path != CURRENT:
            raw = b'{"features":' + raw + b'}'
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_bytes(raw)
        files[path.as_posix()] = {"bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest()}


def projected_archives(revision, archives):
    # The lock checksums intentionally identify upstream crates in every generation.
    marker = "tools/rust-qa/kit-sources.json"
    if not subprocess.check_output(["git", "ls-tree", revision, "--", marker], cwd=ROOT):
        return {}
    if (git_blob(revision, marker) != kit_sources.REVIEW.read_bytes()
            or any(archives.get(key + ".crate") != digest for key, digest in kit_sources.PINS.items())):
        raise ValueError("Source kit review and selected Cargo inputs disagree")
    result = {key + ".crate": digest for key, digest in kit_sources.DERIVED.items()}
    if subprocess.check_output(["git", "ls-tree", "--name-only", revision, "--", kit_base64.MARKER], cwd=ROOT):
        if archives.get(kit_base64.FILE) != kit_base64.ORIGINAL:
            raise ValueError("Different base64 lock for the source kit")
        result[kit_base64.FILE] = kit_base64.FILTERED
    if subprocess.check_output(["git", "ls-tree", "--name-only", revision, "--", kit_fixtures.MARKER], cwd=ROOT):
        if kit_base64.FILE not in result or any(archives.get(k) != v for k, v in kit_fixtures.ORIGINALS.items()):
            raise ValueError("Different fixture crate locks or missing base64 projection for the source kit")
        result.update(kit_fixtures.REDUCED)
    return result


def registry_file(root, name, digest, locations, files, projections):
    relative = REGISTRY / name
    prefix = name.removesuffix(".crate")
    paths = (d / name for d in locations if (d / name).is_file())
    if name not in projections:
        # A newer GUI cache may coexist with a retained historical original.
        derived = kit_base64.FILTERED if name == kit_base64.FILE else kit_fixtures.REDUCED.get(
            name, kit_sources.DERIVED.get(prefix))
        originals = (p for p in paths if not derived or kit_sources.sha(p.read_bytes()) != derived)
        put(root, relative, digest, originals, files)
        return
    path = next(paths, None)
    if path is None:
        raise FileNotFoundError(f"Missing reviewed source {name}")
    if name == kit_base64.FILE:
        data = kit_base64.archive(path, digest)
    elif name in kit_fixtures.ORIGINALS:
        if digest != kit_fixtures.ORIGINALS[name] or path.is_symlink():
            raise ValueError(f"Unexpected fixture crate input {name}")
        data = kit_fixtures.archive(name, path.read_bytes())
    else:
        if digest != kit_sources.PINS[prefix]:
            raise ValueError(f"Unexpected projected archive {name}")
        data = kit_sources.archive(prefix, path.read_bytes())
    if kit_sources.sha(data) != projections[name]:
        raise ValueError(f"Unexpected projected archive {name}")
    target = root / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as out:
        out.write(data)
    files[relative.as_posix()] = {"bytes": len(data), "sha256": projections[name]}


def stage(revision: str, dest: Path, *, historical_notices=True, inventory=None):
    """Populate an existing empty directory. Bytes and pins are checked before publishing artifacts/."""
    if not re.fullmatch(r"[a-f0-9]{40}", revision):
        raise ValueError("Expected the complete Git commit for the source inputs")
    if dest.is_symlink() or not dest.is_dir() or any(dest.iterdir()):
        raise ValueError("Source input destination must be an existing, empty directory")
    archives, locks = registry_pins(revision)
    projections = projected_archives(revision, archives)
    text_profile = git_blob(revision, "rust/audit/gui-text-inputs.json")
    text = gui_pins(revision, json.loads(text_profile))
    http = json.loads(git_blob(revision, "tools/rust-qa/realtime/inputs.json"))
    hyper, = (row for row in http["packages"] if row["name"] == "hyper-util")
    private = {}
    pin(private, "hyper-util-" + hyper["version"] + ".crate", hyper["archiveSha256"])
    registry_dirs = [ROOT / ARTIFACTS / "combined-profile/ordinary-ubuntu-supply-01/registry/cache/reviewed",
                     *sorted((ROOT / CARGO_HOME / "registry/cache").glob("*")),
                     *sorted((ROOT / ARTIFACTS / "gui-registry").glob("*/registry/cache/reviewed")),
                     *sorted((ROOT / ARTIFACTS / "cargo-home/registry/cache").glob("*"))]
    files = {}
    with tempfile.TemporaryDirectory(dir=dest) as scratch:
        root = Path(scratch)
        for name, digest in sorted(archives.items()):
            registry_file(root, name, digest, registry_dirs, files, projections)
        for name, digest in sorted(text.items()):
            put(root, GUI / name, digest, [ROOT / GUI / name], files)
        for name, digest in private.items():
            put(root, REALTIME / name, digest, [ROOT / REALTIME / name, *(d / name for d in registry_dirs)], files)
        notices = {}
        notice_inventory = None
        if historical_notices and zbus_removal.reduced(locks):
            stage_review(revision, root, files, inventory or ROOT / CURRENT)
            notice_inventory = CURRENT.as_posix()
        elif historical_notices:
            notice_inventory = INVENTORY_PATH.as_posix()
            put(root, INVENTORY_PATH, INVENTORY_SHA, [ROOT / INVENTORY_PATH], files)
            for platform, digest in sorted(NOTICES.items()):
                path = NOTICE_DIR / (platform + ".zip")
                put(root, path, digest, [ROOT / path], files)
                notices[platform] = path.as_posix()
        (root / "artifacts").rename(dest / "artifacts")
    return {"revision": revision, "locks": locks, "cargoHome": CARGO_HOME.as_posix(), "registry": REGISTRY.as_posix(),
            **({"projectedArchives": projections} if projections else {}),
            "registryArchives": len(archives), "guiOriginals": GUI.as_posix(), "guiInputCount": len(text),
            "guiReviewSha256": hashlib.sha256(text_profile).hexdigest(),
            "hyperUtilArchive": (REALTIME / next(iter(private))).as_posix(),
            "noticeInventory": notice_inventory,
            "notices": notices, "files": files}

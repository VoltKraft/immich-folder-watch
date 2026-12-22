"""Prepare private Cargo directory sources from the existing, versioned spike inputs."""
from concurrent.futures import ThreadPoolExecutor
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tarfile
from tempfile import TemporaryDirectory
import time
import tomllib
import urllib.error
import urllib.request

HERE = Path(__file__).resolve().parent
QA = HERE.parent
ROOT = QA.parents[1]
SCOPE = ROOT / "artifacts/rust/combined-profile"
FIRST_PARTY = ("desktop-lifecycle", "desktop-platform-log", "ifw-immich", "ifw-legacy", "safe-fs")
SPIKES = ("gui", "linux-services", "portal-dialog", "windows-services", "storage", "yaml", "realtime",
          "performance/worker")
sys.path.insert(0, str(QA))
from gui import source_profile
from realtime import hyper_util_source
import kit_sources
import workspace_http
from storage.evidence import sha256
accesskit_source = importlib.import_module("gui.flatpak-accessibility.accesskit_source")
atspi_source = importlib.import_module("gui.flatpak-accessibility.atspi_source")
spec = importlib.util.spec_from_file_location("rw02_yaml_prepare", QA / "yaml/prepare.py")
yaml_prepare = importlib.util.module_from_spec(spec)
spec.loader.exec_module(yaml_prepare)
HYPER_KEY = ("hyper-util", "0.1.21")
HYPER_ROOT = hyper_util_source.SOURCE


def decoder_inputs():
    return {(p["name"], p["version"]): p for p in workspace_http.decoder_packages(workspace_http.DECODERS.read_bytes())}


def hyper_tree(receipt):
    return {"originalSha256": receipt["archiveSha256"], "compilerTreeSha256": receipt["treeSha256"],
            "files": receipt["fileCount"], "transformations": [
                {"path": path, **change} for path, change in sorted(receipt["changes"].items())]}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def write(path, value):
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def locked(directory):
    rows = tomllib.loads((directory / "Cargo.lock").read_text(encoding="utf-8"))["package"]
    result = {}
    for row in rows:
        if "source" in row:
            if row["source"] != "registry+https://github.com/rust-lang/crates.io-index" or not row.get("checksum"):
                raise ValueError(f"Unknown lock source for {row['name']}")
            result[row["name"], row["version"]] = row["checksum"]
    return result


def catalog(*, standalone=False):
    result = {}
    decoders = decoder_inputs()
    for name in SPIKES:
        for key, checksum in locked(QA / name).items():
            # The benchmark implements its own HTTP client. Shared decoder
            # dependencies such as flate2 still enter through the GUI lock.
            if name == "realtime" and key in decoders and not standalone:
                continue
            if result.setdefault(key, checksum) != checksum:
                raise ValueError(f"Conflicting input hashes for {key}")
    return result


def public_archive(name, archive, expected):
    url = f"https://static.crates.io/crates/{name}/{archive.name}"
    for attempt in range(3):
        try:
            with urllib.request.urlopen(url, timeout=90) as source, archive.open("wb") as target:
                while block := source.read(512 * 1024):
                    if target.tell() + len(block) > 64 * 1024 * 1024:
                        raise ValueError(f"Oversize public archive {archive.name}")
                    target.write(block)
            break
        except (TimeoutError, urllib.error.URLError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
    if sha256(archive) != expected:
        raise ValueError(f"Wrong published bytes for {archive.name}")


def ensure_archive(name, version, checksum, locations, cache, fetch):
    """Reuse a checked archive or acquire it directly without resolving the upstream index."""
    prefix = f"{name}-{version}"
    filename = prefix + ".crate"
    kit_sources.require(re.fullmatch(r"[a-zA-Z0-9_.+-]+", filename), "Invalid Cargo archive name")
    accepted = {checksum, yaml_prepare.fixture_checksum(prefix, checksum)}
    kit_sources.require(yaml_prepare.matches_archive(prefix, checksum, checksum),
                        f"Different upstream lock: {filename}")
    if prefix == yaml_prepare.BASE64_NAME:
        accepted.add(yaml_prepare.BASE64_FILTERED)
    if prefix in kit_sources.PINS:
        kit_sources.require(checksum == kit_sources.PINS[prefix], f"Different upstream lock: {filename}")
        accepted.add(kit_sources.DERIVED[prefix])
    existing = next((d / filename for d in locations if (d / filename).is_file()), None)
    if existing is not None:
        kit_sources.require(not existing.is_symlink() and sha256(existing) in accepted,
                            f"Changed original archive: {filename}")
        return False
    if not fetch:
        raise FileNotFoundError(f"Missing original archive: {filename}")
    with TemporaryDirectory(dir=cache) as directory:
        staged = Path(directory) / filename
        public_archive(name, staged, checksum)
        if prefix in kit_sources.PINS:
            staged.write_bytes(kit_sources.archive(prefix, staged.read_bytes()))
        elif prefix in yaml_prepare.FIXTURES:
            staged.write_bytes(yaml_prepare.fixture_archive(prefix, checksum, staged.read_bytes()))
        try:
            os.link(staged, cache / filename)
        except FileExistsError:
            winner = cache / filename
            kit_sources.require(winner.is_file() and not winner.is_symlink() and sha256(winner) in accepted,
                                f"Conflicting archive: {filename}")
    return True


def prepare(work, homes, fetch, *, stock=False):
    approved_text = source_profile.validate()
    supplements = read(ROOT / "rust/audit/gui-inputs.json")["files"]
    for item in supplements:
        if sha256(ROOT / "rust" / item["path"]) != item["sha256"]:
            raise ValueError(f"Changed GUI notice or font: {item['path']}")
    allowed = catalog(standalone=True)
    hyper = next(p for p in read(QA / "realtime/inputs.json")["packages"] if (p["name"], p["version"]) == HYPER_KEY)
    if hyper["archiveSha256"] != hyper_util_source.ARCHIVE_SHA:
        raise ValueError("The realtime archive review differs from its source reconstruction")
    allowed[HYPER_KEY] = hyper["archiveSha256"]
    vendor, inputs = prepare_registry(work, [home / "registry" for home in homes], fetch, allowed, stock=stock)
    comparison_only = allowed.keys() - (catalog().keys() | {HYPER_KEY})
    for key in comparison_only:
        # Keep the sources available for the independent Cargo resolution,
        # but do not describe them as benchmark compiler inputs.
        if inputs.pop("-".join(key)) != decoder_inputs()[key]["compilerTree"]:
            raise ValueError(f"Unreviewed standalone HTTP decoder source {key}")
    return vendor, inputs, approved_text


def prepare_registry(work, registries, fetch, allowed, *, jobs=4, stock=False):
    """Authenticate and filter the selected original crates using the combined compiler rules."""
    yaml = {(row["name"], row["version"]): row for row in read(QA / "yaml/inputs.json")["packages"]}
    cache = work / "registry/cache/reviewed"
    vendor = work / "registry/src/reviewed"
    cache.mkdir(parents=True)
    vendor.mkdir(parents=True)
    locations = sorted({location for registry in registries for location in (registry / "cache").glob("*")
                        if location.is_dir()})
    locations.append(HYPER_ROOT.parent)
    historical = ("zbus-lockstep", "0.5.2") in allowed

    def one(item):
        (name, version), checksum = item
        prefix = f"{name}-{version}"
        archive = cache / (prefix + ".crate")
        # A current GUI cache can also be present during historical replay.
        # Only the historical locks use the unreduced crates.
        candidates = (directory / archive.name for directory in locations)
        fixture = prefix in yaml_prepare.FIXTURES
        projected_sha = yaml_prepare.fixture_checksum(prefix, checksum) if fixture else kit_sources.DERIVED.get(prefix)
        original = next((p for p in candidates if p.is_file() and not (
            historical and projected_sha and sha256(p) == projected_sha)), None)
        reduced = prefix in kit_sources.PINS and not historical
        if original is None and not fetch:
            raise FileNotFoundError(f"Missing {archive.name} in the private Cargo caches")
        if reduced or (fixture and not historical):
            if reduced and checksum != kit_sources.PINS[prefix]:
                raise ValueError(f"Different reduced source lock for {prefix}")
            # Never write an upstream copy into the outgoing registry cache.
            if original is None:
                with TemporaryDirectory(dir=work) as temporary:
                    download = Path(temporary) / archive.name
                    public_archive(name, download, checksum)
                    raw = download.read_bytes()
            else:
                if fixture and original.is_symlink():
                    raise ValueError(f"Linked source archive: {archive.name}")
                raw = original.read_bytes()
            archive.write_bytes(kit_sources.archive(prefix, raw) if reduced
                                else yaml_prepare.fixture_archive(prefix, checksum, raw))
        elif original is not None:
            if prefix == yaml_prepare.BASE64_NAME and original.is_symlink():
                raise ValueError(f"Linked source archive: {archive.name}")
            shutil.copyfile(original, archive)
        else:
            public_archive(name, archive, checksum)
        if (name, version) == HYPER_KEY:
            receipt = hyper_util_source.reconstruct(archive, HYPER_ROOT)
            # Keep the authenticated original available to the standalone notice generator.
            hyper_util_source.original(work)
            return prefix, hyper_tree(receipt)
        corrected_adapter = (name, version) == accesskit_source.KEY and not stock
        # Stock only controls the AccessKit comparison. Preserve pre-backport
        # AT-SPI bytes when rebuilding a historical lock containing its macros.
        backport = (name, version) == atspi_source.KEY and not historical
        if reduced:
            files, changes = kit_sources.files(prefix, archive.read_bytes()), kit_sources.changes(prefix)
        elif backport:
            files, changes = atspi_source.registry_files(archive, checksum)
        elif corrected_adapter:
            files, changes = accesskit_source.registry_files(archive, checksum)
        else:
            files, changes = yaml_prepare.source_files(archive, prefix, checksum, historical=historical)
        hashes = {path: yaml_prepare.digest(data) for path, data in files.items()}
        filtered = yaml_prepare.digest(yaml_prepare.canonical(hashes))
        review = yaml.get((name, version))
        if changes and not (review or corrected_adapter or backport or reduced):
            raise ValueError(f"Unreviewed transformed input {prefix}")
        reviewed = filtered
        if review and reduced:
            original = kit_sources.baseline_hashes(prefix, hashes)
            reviewed = yaml_prepare.digest(yaml_prepare.canonical(original))
        if review and (checksum != review["archive_sha256"] or reviewed != review["filtered_tree_sha256"]
                       or ([] if reduced else changes) != review["source_filter"]):
            raise ValueError(f"Compiler source differs from the YAML review: {prefix}")
        dest = vendor / prefix
        # Preserve executable bits on archived build tools as cargo vendor does.
        with tarfile.open(archive) as contents:
            executable = {member.name[len(prefix) + 1:] for member in contents
                          if member.isfile() and member.mode & 0o111}
        for relative, data in files.items():
            path = dest / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("xb") as stream:
                stream.write(data)
            if relative in executable:
                path.chmod(0o755)
        write(dest / ".cargo-checksum.json", {"files": hashes, "package": checksum})
        return prefix, {"originalSha256": checksum, "compilerTreeSha256": filtered, "files": len(files),
                        "transformations": changes}

    with ThreadPoolExecutor(max_workers=jobs) as workers:
        inputs = dict(workers.map(one, sorted(allowed.items())))
    return vendor, inputs


def source_config(vendor):
    # JSON string literals form valid TOML basic strings, including escaped Windows paths.
    return ["--config", 'source.crates-io.replace-with="combined-review"',
            "--config", "source.combined-review.directory=" + json.dumps(str(vendor))]


def local_caches():
    area = ROOT / "artifacts/rust"
    return [area / name for name in ("assessment-cache", "cargo-home", "realtime-assessment/cargo-home",
                                     "storage-assessment/cargo-home", "realtime-cargo", "storage-cargo-home",
                                     "yaml-assessment/private-cache")] + sorted((area / "gui-registry").glob("*"))

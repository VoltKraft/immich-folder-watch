"""Backport AT-SPI c1c855f27e52c71b0649b63469c6b4be6b28f804 to the published 0.13.0 archive.

The normalized Cargo.toml is the compiler input. Keep Cargo.toml.orig, XML,
the upstream MIT and Apache notices and the crate's own tests unchanged.
See docs/rust/zbus-lockstep-resolution.md for provenance and scope.
"""

import json
from pathlib import Path

REVIEW = Path(__file__).with_name("atspi-review.json")
KEY = ("atspi-common", "0.13.0")
ARCHIVE_SHA256 = "20c5617155740c98003016429ad13fe43ce7a77b007479350a9f8bf95a29f63d"
ORIGINAL_TREE = "de4b8b3f2ca1406f1dcdd1400e8a5944bca83b63d09e337d5cb8b6811eddf0d2"
COMPILER_TREE = "85f12248805563357ddc009719749a8581cd629e4016ddd2d6fa7241da5df419"
VALIDATORS = {
    "src/cache.rs": ("AddAccessible",),
    "src/events/event_body.rs": ("PropertyChange",),
    "src/events/registry.rs": ("EventListenerRegistered",),
    "src/object_ref.rs": ("Available", "Available"),
}


def registry_files(archive, checksum):
    """Keep the validators available to upstream tests only, preserving desktop accessibility."""
    from sources import yaml_prepare

    review = json.loads(REVIEW.read_bytes())
    if (checksum != ARCHIVE_SHA256 or review["archiveSha256"] != checksum
            or review["crate"] != "-".join(KEY)):
        raise ValueError("Unexpected atspi-common registry checksum")
    files, filters = yaml_prepare.source_files(archive, "-".join(KEY), checksum)

    def fingerprints():
        hashes = {path: yaml_prepare.digest(data) for path, data in files.items()}
        return hashes, yaml_prepare.digest(yaml_prepare.canonical(hashes))

    original, tree = fingerprints()
    if (filters or tree != ORIGINAL_TREE or review["originalTree"] != dict(files=len(original), sha256=tree)
            or json.loads(files[".cargo_vcs_info.json"]) != review["sourceRevision"]
            or review["notices"] != {n: v for n, v in original.items() if n.startswith("LICENSE")}):
        raise ValueError("Unexpected atspi-common source tree")
    for package in (b"zbus-lockstep", b"zbus-lockstep-macros"):
        header = b"[dependencies." + package + b"]"
        files["Cargo.toml"] = files["Cargo.toml"].replace(header, b"[dev-" + header[1:])
    for name, signals in VALIDATORS.items():
        data = files[name].replace(b"use zbus_lockstep_macros::validate;\n", b"")
        for signal in signals:
            attribute = f'validate(signal: "{signal}")'.encode()
            data = data.replace(b"#[" + attribute + b"]",
                                b"#[cfg_attr(test, zbus_lockstep_macros::" + attribute + b")]", 1)
        files[name] = data
    compiled, tree = fingerprints()
    if tree != COMPILER_TREE or review["compilerTree"] != dict(files=len(compiled), sha256=tree):
        raise ValueError("The reconstructed atspi-common tree differs from the review")
    changes = [dict(path=path, before=original[path], after=compiled[path])
               for path in sorted(files) if original[path] != compiled[path]]
    if changes != [dict(path=n, **change) for n, change in sorted(review["files"].items())]:
        raise ValueError("The atspi-common backport differs from the five reviewed changes")
    return files, changes

"""Reconstruct the three shipping YAML text tables from exact UnicodeData.txt releases."""
import argparse
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
sys.path.insert(0, str(ROOT / "tools/rust-qa/legacy"))
from casing_profiles import LICENSE_SHA256, PROFILES, derive, require_notice

TABLES = ROOT / "rust/crates/ifw-persistence/src/config_yaml/profiles"
MANAGED_UPPER = ROOT / "tools/rust-qa/legacy-invariant/managed-invariant-10.0.12.tsv"
MANAGED_UPPER_SHA256 = "51e3c6f44c782e8e99c355b504f32900da56c9e4a500da83a15a2f807b95b6e4"
UCD16_SHA256 = "ff58e5823bd095166564a006e47d111130813dcf8bf234ef79fa51a870edb48f"
PINS = ROOT / "rust/audit/yaml-text-profiles.json"


def checked(path, expected):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"Unexpected SHA-256 for {path}")
    return raw


def read_upper(raw):
    header, *rows = raw.decode("ascii").splitlines()
    if header != "IFW-INVARIANT-UPPERCASE-V1":
        raise ValueError("Unsupported uppercase table")
    return {int(source, 16): int(target, 16) for source, target in (row.split("\t") for row in rows)}


@dataclass
class UnicodeFields:
    lower: dict[int, int]
    upper: dict[int, int]
    whitespace: set[int]


def unicode_fields(raw):
    # Char.IsWhiteSpace adds these six controls to the three separator categories.
    fields = UnicodeFields({}, {}, {9, 10, 11, 12, 13, 0x85})
    for line in raw.decode("utf-8").splitlines():
        record = line.split(";")
        if len(record) != 15:
            raise ValueError("Expected 15 UnicodeData fields")
        cp = int(record[0], 16)
        if record[2] in {"Zs", "Zl", "Zp"}:
            fields.whitespace.add(cp)
        # Invariant lowercasing preserves capital I with dot above.
        if record[13] and cp != 0x0130:
            fields.lower[cp] = int(record[13], 16)
        if record[12]:
            fields.upper[cp] = int(record[12], 16)
    return fields


def managed_upper(fields):
    # The qualified managed CoreLib excludes dotless i and long s.
    upper = fields.upper.copy()
    if upper.pop(0x0131) != 0x0049 or upper.pop(0x017F) != 0x0053:
        raise ValueError("Unexpected invariant uppercase exceptions")
    if upper != read_upper(checked(MANAGED_UPPER, MANAGED_UPPER_SHA256)):
        raise ValueError("Unicode 16 uppercase data differs from the qualified managed CoreLib")
    return upper


def ordinal_pairs(upper):
    # The captured ordinal comparer records the least scalar in each equality class.
    least = {}
    for source, target in upper.items():
        least[target] = min(source, target, least.get(target, target))
    return [(cp, least[upper.get(cp, cp)]) for cp in sorted(upper.keys() | upper.values())
            if cp != least[upper.get(cp, cp)]]


def serialize(fields, upper):
    data = {"format":"ifw-rw02-yaml-casing-v1", "scalars":1_112_064, "contextBatches":272,
            "lower":sorted(fields.lower.items()), "ordinal":ordinal_pairs(upper),
            "whitespace":sorted(fields.whitespace)}
    return (json.dumps(data, separators=(",", ":")) + "\n").encode("ascii")


def generate(ucd_paths):
    require_notice()
    pins = json.loads(PINS.read_bytes())
    if pins["unicodeNoticeSha256"] != LICENSE_SHA256:
        raise ValueError("The embedded Unicode notice pin differs from the original")
    checked(TABLES / "Unicode-LICENSE.txt", LICENSE_SHA256)
    managed_fields = unicode_fields(checked(ucd_paths["16.0.0"], UCD16_SHA256))
    managed = managed_upper(managed_fields)
    tables = {"managed-10.0.12": serialize(managed_fields, managed)}
    for profile in PROFILES:
        raw = checked(ucd_paths[profile.version], profile.source_sha256)
        # In ICU mode the BMP comparer preserves long s; supplementary ordinal
        # comparisons use the measured CoreLib table rather than the host ICU.
        full_upper = read_upper(derive(profile, raw))
        bmp = {k:v for k,v in full_upper.items() if k <= 0xFFFF and k != 0x017F}
        bmp.update({k:v for k,v in managed.items() if k > 0xFFFF})
        tables["icu-" + profile.version] = serialize(unicode_fields(raw), bmp)
    if set(tables) != set(pins["profileSha256"]):
        raise ValueError("Unexpected set of qualified profiles")
    for name, raw in tables.items():
        if sha256(raw).hexdigest() != pins["profileSha256"][name]:
            raise ValueError(f"Derived {name} differs from the qualified table")
    return tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for v in ("15.1.0","16.0.0","17.0.0"):
        parser.add_argument("--ucd-" + v, dest=v, type=Path, required=True, metavar="UnicodeData.txt")
    parser.add_argument("--write", action="store_true", help="replace the three generated files after verifying their digests")
    options = parser.parse_args()
    tables = generate(vars(options))
    for name, raw in tables.items():
        target = TABLES / (name + ".json")
        if options.write:
            target.write_bytes(raw)
        elif target.read_bytes() != raw:
            raise ValueError(f"Checked-in bytes differ for {name}")
        print(f"{name} {sha256(raw).hexdigest()}")


if __name__ == "__main__":
    main()

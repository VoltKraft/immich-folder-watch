"""Locate complete reviewed font files in the two original Linux release images."""
import argparse
import json
from pathlib import Path
import re
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import sbom

ELF_HEADER = struct.Struct("<16sHHIQQQIHHHHHH")
PROGRAM_HEADER = struct.Struct("<IIQQQQQQ")
MACHINES = {"x86_64-unknown-linux-gnu": 62, "aarch64-unknown-linux-gnu": 183}
PROGRAMS = ("ifw-combined-assessment", "native-gui-assessment")


def load_segments(image, target):
    sbom.require(len(image) >= ELF_HEADER.size and target in MACHINES, "Truncated ELF or unsupported Linux target")
    ident, kind, machine, version, _, phoff, _, _, ehsize, entsize, count, _, _, _ = ELF_HEADER.unpack_from(image)
    sbom.require(ident[:7] == b"\x7fELF\x02\x01\x01" and ident[7] in (0, 3) and ident[8] == 0
                 and kind in (2, 3) and machine == MACHINES[target] and version == 1, "Unexpected ELF format or architecture")
    sbom.require(ehsize == ELF_HEADER.size and entsize == PROGRAM_HEADER.size and 0 < count < 65535
                 and ehsize <= phoff <= len(image) - count * entsize, "Invalid ELF program header table")
    segments = []
    previous_end = 0
    for index in range(count):
        kind, flags, offset, address, _, size, memory, align = PROGRAM_HEADER.unpack_from(image, phoff + index * entsize)
        if kind != 1:  # PT_LOAD
            continue
        sbom.require(size <= memory and previous_end <= address and address + memory <= 1 << 64
                     and (not size or offset <= len(image) - size)
                     and (align in (0, 1) or align & (align - 1) == 0 and address % align == offset % align),
                     "Invalid ELF load segment")
        previous_end = address + memory
        if size:
            segments.append({"index": index, "offset": offset, "bytes": size, "flags": flags})
    sbom.require(any(s["flags"] & 4 and not s["flags"] & 2 for s in segments), "Missing file-backed read-only ELF load segment")
    return segments


def occurrences(image, font, segments):
    sbom.require(font, "Empty font input")
    hits = {}
    writable = [(s["offset"], s["offset"] + s["bytes"]) for s in segments if s["flags"] & 2]
    for segment in segments:
        if not segment["flags"] & 4 or segment["flags"] & 2:
            continue
        start = segment["offset"]
        end = start + segment["bytes"]
        while (at := image.find(font, start, end)) != -1:
            if not any(left < at + len(font) and at < right for left, right in writable):
                hits.setdefault(at, []).append(segment["index"])
            start = at + 1
    return [{"fileOffset": at, "loadSegments": hits[at]} for at in sorted(hits)]


def originals(revision, inventory, base_fonts):
    review = json.loads(sbom.blob(revision, sbom.PROFILE + "/review.json"))
    sbom.require(sbom.sha(sbom.canonical(inventory).encode()) == review["inventorySha256"], "Unreviewed original font inventory")
    text = json.loads(sbom.blob(revision, "rust/audit/gui-text-inputs.json"))["fonts"]
    fonts, rights = {}, {}
    for entry in sbom.fonts(revision, inventory):
        name = entry["packageFileName"]
        if name in text:
            raw = (sbom.ROOT / "tools/rust-qa/gui/artifacts/fonts" / name).read_bytes()
        else:
            raw = sbom.blob(revision, "rust/assets/fonts/" + name)
        digest = entry["checksums"][0]["checksumValue"]
        sbom.require(sbom.sha(raw) == digest, "Changed original font " + name)
        notice = "rust/assets/fonts/" + text.get(name, {}).get("notice", "OFL-1.1.txt")
        notice_hash = inventory["originalNoticeFiles"][notice]
        sbom.require(sbom.sha(sbom.blob(revision, notice)) == notice_hash, "Changed original font notice " + notice)
        fonts[name] = raw
        rights[name] = {"sha256": digest, "bytes": len(raw), "source": entry["downloadLocation"],
                        "license": entry["licenseConcluded"], "notice": notice, "noticeSha256": notice_hash}
    sbom.require(base_fonts == {name: row["sha256"] for name, row in rights.items() if name not in text},
                 "The native compiler receipt identifies different base fonts")
    return fonts, rights


def verify(directory, expected, inventory_path):
    raw = (directory / "native.json").read_bytes()
    sbom.require(sbom.sha(raw) == sbom.require_hash(expected), "Different original dual-build receipt")
    receipt = json.loads(raw)
    revision, target = receipt["revision"], receipt["target"]
    sbom.require(receipt["passed"] is True and re.fullmatch(r"[0-9a-f]{40}", revision) and target in MACHINES
                 and set(receipt["images"]) == set(receipt["programs"]) == set(PROGRAMS), "Unexpected ordinary Linux build")
    fonts, rights = originals(revision, json.loads(inventory_path.read_bytes()), receipt["fonts"])
    images = {}
    for name in PROGRAMS:
        program = receipt["programs"][name]
        image = (directory / "bin" / name).read_bytes()
        digest = sbom.sha(image)
        sbom.require(program["executable"] == f"/build/{target}/release/{name}" and digest == receipt["images"][name]["sha256"],
                     "Wrong original native image " + name)
        segments = load_segments(image, target)
        images[name] = {"sha256": digest, "loadSegments": segments,
                        "matches": {font: occurrences(image, data, segments) for font, data in fonts.items()}}
    return {"revision": revision, "target": target, "nativeReceiptSha256": expected, "fonts": rights, "images": images}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="original native.json and bin/ from the two-program Linux build")
    parser.add_argument("--native-sha256", required=True)
    parser.add_argument("--inventory", type=Path, required=True, help="original combined-profile inventory.json")
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, args.native_sha256, args.inventory), indent=2, sort_keys=True))

"""Read the five original font files from both ordinary Windows compiler images."""
import argparse
import json
from pathlib import Path, PureWindowsPath
import re
import struct
import sys

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
from cargo_witness import BINARIES, verify_programs
from elf_fonts import originals, sbom
from source_index import ARM64, TARGET, digest

MACHINES = {ARM64: 0xaa64, TARGET: 0x8664}
SECTION = struct.Struct("<8sIIII12xI")


def sections(image, machine):
    require = sbom.require
    require(len(image) >= 64 and image[:2] == b"MZ", "Expected a complete DOS header")
    pe, = struct.unpack_from("<I", image, 60)
    require(64 <= pe <= len(image) - 24 and image[pe:pe+4] == b"PE\0\0", "Invalid PE header")
    arch, count, opt_size, flags = struct.unpack_from("<HH12xHH", image, pe + 4)
    opt = pe + 24
    table = opt + opt_size
    require(arch == machine and flags & 2 and not flags & 0x2000 and 1 <= count <= 96
            and opt_size >= 112 and table + count * SECTION.size <= len(image)
            and image[opt:opt+2] == b"\x0b\x02", "Expected an executable PE32+ for the selected architecture")
    section_align, file_align = struct.unpack_from("<II", image, opt + 32)
    require(512 <= file_align <= 65536 and file_align & (file_align - 1) == 0
            and section_align >= max(4096, file_align) and section_align & (section_align - 1) == 0,
            "Invalid section alignment for the native MSVC image")
    image_size, headers = struct.unpack_from("<II", image, opt + 56)
    require(table + count * SECTION.size <= headers <= len(image) and headers <= image_size
            and headers % file_align == 0 and image_size % section_align == 0,
            "Invalid PE header size")
    mapped = []
    file_ranges = []
    previous_end = headers
    for i in range(count):
        name, virtual_size, rva, raw_size, raw, flags = SECTION.unpack_from(image, table + i * SECTION.size)
        require(previous_end <= rva and rva % section_align == 0 and rva + virtual_size <= image_size,
                "Unaligned, overlapping or out-of-range virtual section")
        previous_end = rva + virtual_size
        if not raw_size:
            continue
        require(headers <= raw <= len(image) - raw_size and raw % file_align == 0 and raw_size % file_align == 0,
                "Section unaligned or outside original PE file")
        file_ranges.append((raw, raw + raw_size))
        if flags & 0x40000000 and not flags & (0x80000000 | 0x02000000):
            mapped.append(dict(name=name.rstrip(b"\0").decode("ascii"), rva=rva, offset=raw,
                               length=min(virtual_size, raw_size)))
    file_ranges.sort()
    require(all(left[1] <= right[0] for left, right in zip(file_ranges, file_ranges[1:])),
            "Overlapping PE section data")
    return mapped


def locate(image, machine, fonts):
    mapped = sections(image, machine)
    matches = {}
    for name, raw in fonts.items():
        sbom.require(raw, "Empty font " + name)
        pos = image.find(raw)
        sbom.require(pos >= 0 and image.find(raw, pos + 1) == -1, "Expected one complete copy of " + name)
        found = [s for s in mapped if s["offset"] <= pos and pos + len(raw) <= s["offset"] + s["length"]]
        sbom.require(len(found) == 1, "Font outside a read-only mapped section: " + name)
        section, = found
        matches[name] = dict(fileOffset=pos, rva=section["rva"] + pos - section["offset"], section=section["name"])
    return matches


def verify(directory, expected, inventory):
    receipt = (directory / "compiler.json").read_bytes()
    sbom.require(sbom.sha(receipt) == sbom.require_hash(expected), "Different original Windows compiler receipt")
    record = json.loads(receipt)
    target, rev = record["target"], record["revision"]
    sbom.require(record["passed"] is True and record["format"] == "ifw-ordinary-windows-compiler-v1"
                 and target in MACHINES and re.fullmatch(r"[0-9a-f]{40}", rev)
                 and record["images"].keys() == record["programs"].keys() == BINARIES.keys(), "Wrong native dual build")
    log = directory / "build.log"
    sbom.require(digest(log) == record["outputs"]["build.log"], "Changed original Cargo output")
    project = PureWindowsPath(record["programs"]["native-gui-assessment"]["manifest"]).parents[3]
    with log.open("rb") as stream:
        sbom.require(verify_programs(stream, project, project.parent / "build", target) == record["programs"],
                     "Changed program records")
    pins = json.loads(sbom.blob(rev, "rust/audit/gui-inputs.json"))["files"]
    base = {Path(p["path"]).name: p["sha256"] for p in pins if p["path"].endswith((".ttf", ".otf"))}
    fonts, rights = originals(rev, json.loads(inventory.read_bytes()), base)
    images = {}
    for name, entry in record["images"].items():
        path = "bin/" + name + ".exe"
        image = (directory / path).read_bytes()
        sha = sbom.sha(image)
        sbom.require(entry["path"] == path and sha == entry["sha256"] == record["outputs"][path]
                     and entry["machine"] == MACHINES[target], "Wrong original PE for " + name)
        images[name] = {"sha256": sha, "matches": locate(image, MACHINES[target], fonts)}
    sbom.require(len({image["sha256"] for image in images.values()}) == len(BINARIES),
                 "Expected distinct executable bytes for the GUI and combined program")
    return dict(revision=rev, target=target, compilerSha256=expected, fonts=rights, images=images)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="original compiler.json, build.log and bin directory")
    parser.add_argument("--compiler-sha256", required=True)
    parser.add_argument("--inventory", type=Path, required=True, help="reviewed combined-profile inventory.json")
    args = parser.parse_args()
    print(json.dumps(verify(args.directory, args.compiler_sha256, args.inventory), indent=2, sort_keys=True))

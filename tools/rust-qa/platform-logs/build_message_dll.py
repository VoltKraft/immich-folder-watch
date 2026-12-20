"""Compile the MSI's resource-only Event Log message table without loading the DLL."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import tempfile


ROOT = Path(__file__).resolve().parents[3]
SOURCE = "tools/rust-qa/platform-logs/Messages.mc"
SOURCE_SHA256 = "98e6addd39ecf7b92874f11df2950f0b398a43f6ec919a7cc41502ce0a256d5e"
DLL = "ImmichFolderWatchMessages.dll"
TARGET = "x86_64-pc-windows-msvc"
TARGETS = {TARGET: ("x64", 0x8664, "AMD64"), "aarch64-pc-windows-msvc": ("arm64", 0xAA64, "ARM64")}


def describe(data):
    return {"size": len(data), "sha256": hashlib.sha256(data).hexdigest()}


def inspect(image, target=TARGET):
    """Read the resource directory and the actual message entry in the linked image."""
    def fields(fmt, offset):
        return struct.unpack_from("<" + fmt, image, offset)

    pe, = fields("I", 60)
    machine, sections, timestamp = fields("HHI", pe + 4)
    opt_size, flags = fields("HH", pe + 20)
    opt = pe + 24
    entry, = fields("I", opt + 16)
    if (image[:2] != b"MZ" or image[pe:pe + 4] != b"PE\0\0" or machine != TARGETS[target][1]
            or sections != 1 or timestamp or not flags & 0x2000 or fields("H", opt) != (0x20b,)
            or entry or fields("I", opt + 4) != (0,) or fields("II", opt + 120) != (0, 0)
            or fields("II", opt + 216) != (0, 0)):
        raise ValueError("Expected a target DLL without code, entry point, imports or timestamp")
    section = opt + opt_size
    section_rva, raw_size, raw = fields("III", section + 12)
    resource_rva, resource_size = fields("II", opt + 128)
    if (image[section:section + 8].rstrip(b"\0") != b".rsrc" or section_rva != resource_rva
            or fields("I", section + 36)[0] & 0x20000020 or not 0 < resource_size <= raw_size
            or raw + raw_size > len(image)):
        raise ValueError("Expected a single non-executable resource section")
    directory = raw
    for level, identifier in enumerate((11, 1, 0x409)):  # RT_MESSAGETABLE, name, English (US)
        if fields("HH", directory + 12) != (0, 1):
            raise ValueError("Expected exactly one resource at each directory level")
        name, pointer = fields("II", directory + 16)
        if name != identifier or bool(pointer & 0x80000000) != (level < 2):
            raise ValueError("Unexpected type, name or language of message table")
        directory = raw + (pointer & 0x7fffffff)
    rva, size = fields("II", directory)
    start = raw + rva - section_rva
    if not raw <= start < start + size <= raw + resource_size:
        raise ValueError("Message table points outside the resource directory")
    blocks, low, high, offset = fields("IIII", start)
    if (blocks, low, high) != (1, 1, 1) or not 16 <= offset <= size - 4:
        raise ValueError("Expected a single message with event ID 1")
    length, encoding = fields("HH", start + offset)
    if encoding not in (0, 1) or length < 4 or offset + length > size:
        raise ValueError("Invalid message entry")
    value = image[start + offset + 4:start + offset + length]
    template = value.decode("utf-16-le" if encoding else "ascii").rstrip("\0")
    if template not in ("%1", "%1%0", "%1%0\r\n", "%1%0\n"):
        raise ValueError(f"Unexpected message template: {template!r}")
    return {"machine": TARGETS[target][2], "entryPoint": entry, "imports": [], "timestamp": timestamp,
            "languageId": 0x409, "messageId": low, "template": template}


RESOURCE = {"size": 100, "sha256": "4c9356f19b52c4997535fce2692dc689711856f24ba3ca73b8bab986b67b70f2"}
IMAGES = {"x64": "1570b4fb61b2e627c206789240e999ca5ec71793af364b0447265e36aae0eb54",
          "arm64": "6e9ef97d7e2f595d319e0e607472ef5a3d805e401c6a3dd5523f1e10b349f82e"}


def resource(source):
    """Serialize this project's one pinned message, not a general .mc grammar."""
    if describe(source)["sha256"] != SOURCE_SHA256:
        raise ValueError("Unexpected original message source")

    def record(kind, name, language, data):
        # 32-byte resource header with ordinal type and name.
        return struct.pack("<IIHHHHIHHII", len(data), 32, 0xffff, kind, 0xffff, name,
                           0, 0, language, 0, 0) + data

    # RT_MESSAGETABLE, one block for event 1 followed by an aligned Unicode entry.
    text = (source.decode("ascii").splitlines()[-2] + "\r\n\0\0").encode("utf-16-le")
    table = struct.pack("<4I2H", 1, 1, 1, 16, 4 + len(text), 1) + text
    data = record(0, 0, 0, b"") + record(11, 1, 0x409, table)
    if describe(data) != RESOURCE:
        raise ValueError("Unexpected message resource")
    return data


def command(target):
    return ["rust-lld.exe", "-flavor", "link", "/nologo", "/dll", "/noentry", "/nodefaultlib",
            "/machine:" + TARGETS[target][0], "/timestamp:0", "/manifest:no", "/out:" + DLL, "Messages.res"]


def build(revision, output, target=TARGET):
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if os.name != "nt" or revision != head:
        raise ValueError("Expected the requested Git revision on native Windows")
    source = subprocess.check_output(["git", "show", f"{head}:{SOURCE}"], cwd=ROOT)
    data = resource(source)
    output.mkdir(parents=True, exist_ok=False)
    sysroot = ROOT / "artifacts/rust/toolchain"
    pin = json.loads((ROOT / "rust/toolchain-inputs.json").read_bytes())
    rustc = subprocess.check_output([sysroot / "bin/rustc.exe", "-vV"], text=True).splitlines()
    if "commit-hash: " + pin["commit"] not in rustc or "host: " + target not in rustc:
        raise ValueError("Expected the pinned native Rust distribution")
    linker = sysroot / "lib/rustlib" / target / "bin/rust-lld.exe"
    linker = linker.resolve(strict=True)
    invocation = command(target)
    with tempfile.TemporaryDirectory() as work:
        stage = Path(work)
        (stage / "Messages.res").write_bytes(data)
        subprocess.run([str(linker), *invocation[1:]], cwd=stage, check=True)
        binary = (stage / DLL).read_bytes()
        if describe(binary)["sha256"] != IMAGES[TARGETS[target][0]]:
            raise ValueError("Different message DLL")
        report = {"revision": revision, "target": target,
                  "source": {"path": SOURCE, **describe(source)}, "resource": describe(data),
                  "tools": {"rust-lld.exe": {"path": str(linker), **describe(linker.read_bytes())}},
                  "commands": [invocation], "rustc": rustc,
                  "rustDistributionSha256": pin["targets"][target]["rust"]["sha256"],
                  "dll": {"name": DLL, **describe(binary), **inspect(binary, target)}}
    (output / DLL).write_bytes(binary)
    (output / "compiler.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--target", choices=TARGETS, default=TARGET)
    arguments = parser.parse_args()
    build(arguments.revision, arguments.output, arguments.target)

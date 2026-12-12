"""Compile the MSI's resource-only Event Log message table without loading the DLL."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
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


def build(revision, output, target=TARGET):
    arch = TARGETS[target][0]
    head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    if os.name != "nt" or revision != head:
        raise ValueError("Expected the requested Git revision on native Windows")
    source = subprocess.check_output(["git", "show", f"{head}:{SOURCE}"], cwd=ROOT)
    if describe(source)["sha256"] != SOURCE_SHA256:
        raise ValueError("Unexpected original message source")
    output.mkdir(parents=True, exist_ok=False)
    sysroot = ROOT / "artifacts/rust/toolchain"
    pin = json.loads((ROOT / "rust/toolchain-inputs.json").read_bytes())
    rustc = subprocess.check_output([sysroot / "bin/rustc.exe", "-vV"], text=True).splitlines()
    if "commit-hash: " + pin["commit"] not in rustc or "host: " + target not in rustc:
        raise ValueError("Expected the pinned native Rust distribution")
    linker = sysroot / "lib/rustlib" / target / "bin/rust-lld.exe"
    commands = [
        ["mc.exe", "-a", "-h", ".", "-r", ".", "Messages.mc"],
        ["rc.exe", "/nologo", "/fo", "Messages.res", "Messages.rc"],
        ["rust-lld.exe", "-flavor", "link", "/nologo", "/dll", "/noentry", "/nodefaultlib", "/machine:" + arch,
         "/timestamp:0", "/manifest:no", "/out:" + DLL, "Messages.res"],
    ]
    tools = {}
    with tempfile.TemporaryDirectory() as work:
        stage = Path(work)
        original = source.replace(b"\n", b"\r\n")
        (stage / "Messages.mc").write_bytes(original)
        for name, *arguments in commands:
            if name == linker.name:
                path = linker.resolve(strict=True)
            else:
                path = Path(shutil.which(name) or "").resolve(strict=True)
                if path.parent.name.lower() != arch:
                    raise ValueError(f"Expected the {arch} Windows SDK tool for {name}")
            tools[name] = {"path": str(path), **describe(path.read_bytes())}
            subprocess.run([str(path), *arguments], cwd=stage, check=True)
        binary = (stage / DLL).read_bytes()
        report = {"revision": revision, "target": target,
                  "source": {"path": SOURCE, **describe(source), "compilerInput": describe(original)},
                  "tools": tools, "commands": commands, "rustc": rustc,
                  "rustDistributionSha256": pin["targets"][target]["rust"]["sha256"],
                  "windowsSdkVersion": os.environ["WindowsSDKVersion"].strip("\\"),
                  "vcToolsVersion": os.environ["VCToolsVersion"],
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

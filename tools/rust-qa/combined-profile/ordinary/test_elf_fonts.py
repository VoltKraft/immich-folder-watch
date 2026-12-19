"""Exercise ELF file/segment boundaries and the original two-program receipt."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import elf_fonts as fonts

X64, ARM = fonts.MACHINES
DATA = 1024


def elf(target, payload, headers):
    ident = b"\x7fELF\x02\x01\x01" + bytes(9)
    image = bytearray(DATA)
    fonts.ELF_HEADER.pack_into(image, 0, ident, 3, fonts.MACHINES[target], 1, 0, 64, 0, 0, 64, 56, len(headers), 0, 0, 0)
    for index, header in enumerate(headers):
        fonts.PROGRAM_HEADER.pack_into(image, 64 + 56 * index, *header)
    return bytes(image) + payload


def load(index, offset, size, flags=4, *, memory=None):
    return (1, flags, DATA + offset, 0x10000 + index * 0x1000, 0, size, size if memory is None else memory, 1)


class ElfFontsTests(unittest.TestCase):
    def test_counts_complete_file_backed_fonts_on_both_machines(self):
        # First two copies are in R and RX segments. Two later copies cross a segment
        # boundary and the end of file-backed bytes. The last three are writable or unmapped.
        needle = b"font"
        payload = needle * 7
        headers = [load(0, 0, 4), load(1, 4, 4, flags=5), load(2, 8, 2), load(3, 10, 2),
                   load(4, 12, 2, memory=4), load(5, 16, 4, flags=6),
                   (4, 4, DATA + 20, 0, 0, 4, 4, 1)]  # PT_NOTE
        for target in (X64, ARM):
            with self.subTest(target=target):
                image = elf(target, payload, headers)
                segments = fonts.load_segments(image, target)
                self.assertEqual(fonts.occurrences(image, needle, segments), [
                    {"fileOffset": DATA, "loadSegments": [0]}, {"fileOffset": DATA + 4, "loadSegments": [1]}])
                self.assertEqual(fonts.occurrences(image, b"absent", segments), [])

    def test_deduplicates_read_only_file_aliases_and_excludes_writable_aliases(self):
        headers = [load(0, 0, 8), load(1, 0, 8, flags=5), load(2, 6, 1, flags=6)]
        image = elf(X64, b"fontfont", headers)
        self.assertEqual(fonts.occurrences(image, b"font", fonts.load_segments(image, X64)),
                         [{"fileOffset": DATA, "loadSegments": [0, 1]}])

    def test_rejects_wrong_machine_format_and_out_of_bounds_segments(self):
        good = elf(X64, b"font", [load(0, 0, 4)])
        for bad in (good[:48], good[:72], good[:4] + b"\x01" + good[5:], good[:5] + b"\x02" + good[6:],
                    good[:16] + b"\x01\x00" + good[18:], good[:32] + bytes([255]) * 8 + good[40:],
                    good[:54] + (55).to_bytes(2, "little") + good[56:], good[:56] + b"\xff\xff" + good[58:],
                    elf(X64, b"font", [load(0, 0, 5)]), elf(X64, b"font", [load(0, 0, 4, memory=3)]),
                    elf(X64, b"font", [load(0, 0, 4, flags=6)]),
                    elf(X64, b"font", [(1, 4, DATA, (1 << 64) - 1, 0, 4, 4, 1)]),
                    elf(X64, b"font", [(1, 4, DATA, 1, 0, 4, 4, 4096)]),
                    elf(X64, b"font", [load(0, 0, 4), load(0, 1, 2, flags=6)])):
            with self.subTest(header=bad[:128]), self.assertRaises(ValueError):
                fonts.load_segments(bad, X64)
        with self.assertRaises(ValueError):
            fonts.load_segments(good, ARM)

    def test_rejects_a_swapped_executable_and_a_different_original_receipt(self):
        image = elf(X64, b"font", [load(0, 0, 4)])
        with TemporaryDirectory() as tmp, patch.object(fonts, "originals", return_value=({"face": b"font"}, {})):
            root = Path(tmp)
            (root / "bin").mkdir()
            inventory = root / "inventory.json"
            inventory.write_text("{}")
            receipt = {"passed": True, "revision": "a" * 40, "target": X64, "fonts": {}, "programs": {}, "images": {}}
            for index, name in enumerate(fonts.PROGRAMS):
                binary = image + bytes([index])
                receipt["images"][name] = {"sha256": fonts.sbom.sha(binary)}
                receipt["programs"][name] = {"executable": f"/build/{X64}/release/{name}"}
                (root / "bin" / name).write_bytes(binary)
            raw = json.dumps(receipt).encode()
            (root / "native.json").write_bytes(raw)
            digest = fonts.sbom.sha(raw)
            report = fonts.verify(root, digest, inventory)
            self.assertEqual(set(report["images"]), set(fonts.PROGRAMS))
            with self.assertRaisesRegex(ValueError, "dual-build receipt"):
                fonts.verify(root, "b" * 64, inventory)
            first, second = (root / "bin" / name for name in fonts.PROGRAMS)
            second.write_bytes(first.read_bytes())
            with self.assertRaisesRegex(ValueError, "Wrong original native image"):
                fonts.verify(root, digest, inventory)

    def test_font_source_notice_inventory_and_native_base_pin_must_agree(self):
        raw, notice = b"reviewed font", b"original license"
        digest = fonts.sbom.sha(raw)
        name, prefix = "Test.ttf", "rust/assets/fonts/"
        license_path = prefix + "OFL-1.1.txt"
        inventory = {"originalNoticeFiles": {license_path: fonts.sbom.sha(notice)}}
        review = {"inventorySha256": fonts.sbom.sha(fonts.sbom.canonical(inventory).encode())}
        blobs = {fonts.sbom.PROFILE + "/review.json": json.dumps(review).encode(),
                 "rust/audit/gui-text-inputs.json": b'{"fonts":{}}', prefix + name: raw, license_path: notice}
        entry = dict(packageFileName=name, checksums=[{"checksumValue": digest}],
                     downloadLocation="test", licenseConcluded="OFL-1.1")
        with patch.object(fonts.sbom, "blob", side_effect=lambda _revision, path: blobs[path]), \
                patch.object(fonts.sbom, "fonts", return_value=[entry]):
            pins = {name: digest}
            self.assertEqual(fonts.originals("rev", inventory, pins)[0], {name: raw})
            for path in (prefix + name, license_path):
                with self.subTest(path=path), patch.dict(blobs, {path: b"changed"}), self.assertRaisesRegex(ValueError, "Changed original"):
                    fonts.originals("rev", inventory, pins)
            with self.assertRaisesRegex(ValueError, "base fonts"):
                fonts.originals("rev", inventory, {})
            with self.assertRaisesRegex(ValueError, "inventory"):
                fonts.originals("rev", {}, pins)

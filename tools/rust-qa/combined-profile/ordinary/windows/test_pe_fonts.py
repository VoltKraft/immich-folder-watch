"""Check that Windows font evidence comes from loaded bytes of the original image."""
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pe_fonts
from test_compiler import BUILD, PROJECT, artifact

X64, ARM = pe_fonts.MACHINES[pe_fonts.TARGET], pe_fonts.MACHINES[pe_fonts.ARM64]
FACE = b"synthetic font face"


def example(machine=X64, flags=0x40000040, virtual_size=32):
    raw = bytearray(1024)
    raw[:2] = b"MZ"
    struct.pack_into("<I", raw, 60, 128)
    raw[128:132] = b"PE\0\0"
    struct.pack_into("<HH12xHH", raw, 132, machine, 1, 240, 0x22)
    struct.pack_into("<H", raw, 152, 0x20b)
    struct.pack_into("<II", raw, 152 + 32, 4096, 512)
    struct.pack_into("<II", raw, 152 + 56, 8192, 512)
    pe_fonts.SECTION.pack_into(raw, 392, b".rdata", virtual_size, 4096, 512, 512, flags)
    raw[520:520 + len(FACE)] = FACE
    return raw


class PeFontTests(unittest.TestCase):
    def test_original_bytes_have_one_file_offset_and_loaded_address_per_architecture(self):
        for machine in (X64, ARM):
            with self.subTest(machine=machine):
                self.assertEqual(pe_fonts.locate(example(machine), machine, {"face": FACE}),
                                 {"face": {"fileOffset": 520, "rva": 4104, "section": ".rdata"}})

    def test_excludes_writable_discardable_padding_and_file_overlay(self):
        overlay = example()
        overlay[520] = 0
        overlay.extend(FACE)
        for image in (example(flags=0xc0000040), example(flags=0x42000040), example(virtual_size=16), overlay):
            with self.subTest(image=image[392:432]), self.assertRaisesRegex(ValueError, "read-only mapped"):
                pe_fonts.locate(image, X64, {"face": FACE})

    def test_changed_or_duplicate_font_cannot_certify_the_image(self):
        for image, face in ((example(), FACE + b"changed"), (example() + FACE, FACE)):
            with self.subTest(face=face), self.assertRaisesRegex(ValueError, "one complete copy"):
                pe_fonts.locate(image, X64, {"face": face})

    def test_rejects_architecture_mismatch_and_malformed_section_table(self):
        with self.assertRaisesRegex(ValueError, "architecture"):
            pe_fonts.sections(example(ARM), X64)
        with self.assertRaisesRegex(ValueError, "outside original PE"):
            pe_fonts.sections(example()[:-10], X64)
        overlap = example()
        struct.pack_into("<H", overlap, 134, 2)
        struct.pack_into("<I", overlap, 152 + 56, 12288)
        pe_fonts.SECTION.pack_into(overlap, 432, b".data", 32, 8192, 512, 512, 0xc0000040)
        with self.assertRaisesRegex(ValueError, "Overlapping PE section data"):
            pe_fonts.sections(overlap, X64)
        pe_fonts.SECTION.pack_into(overlap, 432, b".data", 32, 4500, 512, 1024, 0xc0000040)
        with self.assertRaisesRegex(ValueError, "Unaligned"):
            pe_fonts.sections(overlap + bytes(512), X64)

    def test_distinct_native_programs_are_bound_to_their_compiler_receipt(self):
        rows = [artifact(name) for name in pe_fonts.BINARIES] + [{"reason": "build-finished", "success": True}]
        lines = [json.dumps(row) for row in rows]
        with TemporaryDirectory() as tmp, patch.object(pe_fonts.sbom, "blob", return_value=b'{"files":[]}'), \
                patch.object(pe_fonts, "originals", return_value=({"face": FACE}, {})):
            area = Path(tmp)
            (area / "bin").mkdir()
            (area / "build.log").write_text("\n".join(lines))
            (area / "inventory.json").write_text("{}")
            record = dict(format="ifw-ordinary-windows-compiler-v1", passed=True, target=pe_fonts.TARGET,
                          revision="f" * 40, programs=pe_fonts.verify_programs(lines, PROJECT, BUILD),
                          outputs={"build.log": pe_fonts.digest(area / "build.log")}, images={})
            for distinguish in (True, False):
                for i, name in enumerate(pe_fonts.BINARIES):
                    path = "bin/" + name + ".exe"
                    (area / path).write_bytes(example() + bytes([i if distinguish else 0]))
                    sha = pe_fonts.digest(area / path)
                    record["images"][name] = dict(path=path, sha256=sha, machine=X64)
                    record["outputs"][path] = sha
                receipt = area / "compiler.json"
                receipt.write_text(json.dumps(record))
                args = (area, pe_fonts.digest(receipt), area / "inventory.json")
                if distinguish:
                    self.assertEqual(set(pe_fonts.verify(*args)["images"]), set(pe_fonts.BINARIES))
                else:
                    with self.assertRaisesRegex(ValueError, "distinct"):
                        pe_fonts.verify(*args)
            with self.assertRaisesRegex(ValueError, "receipt"):
                pe_fonts.verify(area, "0" * 64, area / "inventory.json")


if __name__ == "__main__":
    unittest.main()

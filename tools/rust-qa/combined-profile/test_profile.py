"""Checks for incomplete compiler evidence and collateral changes in the relink control."""
from pathlib import Path
import json
import tempfile
import unittest

import relink
from run import source_witness
from sources import HERE, ROOT, sha256, write
from units import compiler_units
import unix_adapter


class ProfileControls(unittest.TestCase):
    def test_fixture_filter_is_part_of_build_evidence(self):
        helper = "tools/rust-qa/prototype/offline/windows/fixture_archives.py"
        self.assertEqual(source_witness()[helper], sha256(ROOT / helper))

    def test_backport_rejects_missing_edits_or_changed_license(self):
        review = json.loads(unix_adapter.atspi_source.REVIEW.read_bytes())
        tree = dict(originalSha256=review["archiveSha256"], files=review["compilerTree"]["files"],
                    compilerTreeSha256=review["compilerTree"]["sha256"],
                    transformations=[dict(path=k, **v) for k, v in sorted(review["files"].items())])
        record = unix_adapter.atspi_correction(tree, review["notices"])
        self.assertEqual(len(record["inputs"]), 2)
        for key in ("originalSha256", "compilerTreeSha256", "files", "transformations"):
            with self.subTest(field=key), self.assertRaisesRegex(ValueError, "AT-SPI"):
                unix_adapter.atspi_correction({**tree, key: None}, review["notices"])
        with self.assertRaisesRegex(ValueError, "AT-SPI"):
            unix_adapter.atspi_correction(tree, {"LICENSE-MIT.txt": "changed"})

    def test_native_library_needs_both_modified_adapter_inputs(self):
        source = unix_adapter.SOURCE
        modules = ["src/atspi/bus.rs", "src/context.rs"]
        library = Path("/build/synthetic/libaccesskit_unix.rlib")
        prefix = f"{library}: {source}/src/lib.rs "
        paths = [str(source / name) for name in modules]
        unix_adapter.check_depfile(prefix + " ".join(paths), library, modules)
        for path in paths:
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, "both corrected"):
                unix_adapter.check_depfile(prefix + path, library, modules)

    def test_unrelated_lock_edge_aborts_relink(self):
        original = (HERE / "Cargo.lock").read_text(encoding="utf-8")
        source = ('name = "wayland-protocols-plasma"\nversion = "0.3.12"\n'
                  'source = "registry+https://github.com/rust-lang/crates.io-index"\n'
                  'checksum = "2b6d8cf1eb2c1c31ed1f5643c88a6e53538129d4af80030c8cabd1f9fa884d91"\n')
        self.assertEqual(original.count(source), 1)
        edited = original.replace(source, 'name = "wayland-protocols-plasma"\nversion = "0.3.12"\n')
        with tempfile.TemporaryDirectory() as raw:
            path = Path(raw) / "Cargo.lock"
            path.write_text(edited, encoding="utf-8")
            relink.verify_lock(path)
            changed = edited.replace(' "windows-sys 0.61.2",', ' "windows-sys 0.52.0",', 1)
            self.assertNotEqual(changed, edited)
            path.write_text(changed, encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Unexpected relink source change"):
                relink.verify_lock(path)

    def test_compiler_success_cannot_replace_missing_units(self):
        target = "x86_64-unknown-linux-gnu"
        with tempfile.TemporaryDirectory() as raw:
            area = Path(raw)
            write(area / (target + ".json"), {"features": {"synthetic v1.0.0": [["checked"]]}})
            (area / "build.log").write_text(json.dumps({"reason": "build-finished", "success": True}) + "\n")
            with self.assertRaisesRegex(ValueError, "Actual native compiler"):
                compiler_units(area, target)


if __name__ == "__main__":
    unittest.main()

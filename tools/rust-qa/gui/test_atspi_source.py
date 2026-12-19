"""Guard the desktop lock projection and replay the AT-SPI backport from local inputs."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import tomllib
import unittest

QA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QA))
from gui.startup import vendor
from sources import atspi_source, locked, prepare_registry, read, sha256, write

REGISTRIES = vendor.ROOT / "artifacts/rust/gui-registry"
CURRENT = REGISTRIES / vendor.CORRECTED_RECEIPT_SHA256 / "registry"
HISTORICAL = REGISTRIES / vendor.PRE_LOCKSTEP_RECEIPT_SHA256 / "registry"
CRATE = "-".join(atspi_source.KEY)
ORIGINAL = CURRENT / "cache/reviewed" / (CRATE + ".crate")
VALIDATORS = {"zbus-lockstep", "zbus-lockstep-macros"}


class AtspiTests(unittest.TestCase):
    def test_all_desktop_locks_keep_accessibility_without_xml_validators(self):
        for directory in (vendor.ROOT / "rust/desktop", QA / "gui", QA / "desktop-consumer", QA / "combined-profile"):
            with self.subTest(directory=directory):
                packages = locked(directory)
                self.assertEqual(packages[atspi_source.KEY], atspi_source.ARCHIVE_SHA256)
                names = {name for name, version in packages}
                self.assertTrue({"accesskit_unix", "atspi", "atspi-proxies", "zbus"} <= names)
                self.assertFalse(names & (VALIDATORS | {"zbus_xml"}))
        self.assertEqual(vendor.GUI_LOCK_RECEIPTS[sha256(QA / "gui/Cargo.lock")], vendor.CORRECTED_RECEIPT_SHA256)

    @unittest.skipUnless(ORIGINAL.is_file(), "prepare the corrected GUI directory source first")
    def test_only_dev_dependencies_and_five_test_attributes_change(self):
        selected = {atspi_source.KEY: atspi_source.ARCHIVE_SHA256}
        review = read(atspi_source.REVIEW)
        with TemporaryDirectory() as raw:
            root = Path(raw)
            for stock in (False, True):
                with self.subTest(stock=stock):
                    directory, catalog = prepare_registry(root / str(stock), [CURRENT], False, selected, stock=stock)
                    vendor.verify_sources(directory, selected, catalog)
                    self.assertEqual(catalog[CRATE]["compilerTreeSha256"], atspi_source.COMPILER_TREE)
                    self.assertEqual(catalog[CRATE]["transformations"],
                                     [dict(path=n, **change) for n, change in sorted(review["files"].items())])
                    crate = directory / CRATE
                    manifest = tomllib.loads((crate / "Cargo.toml").read_text(encoding="utf-8"))
                    self.assertFalse(VALIDATORS.intersection(manifest["dependencies"]))
                    self.assertTrue(VALIDATORS.issubset(manifest["dev-dependencies"]))
                    self.assertEqual(sum(p.read_bytes().count(b"#[cfg_attr(test, zbus_lockstep_macros::validate(")
                                         for p in crate.rglob("*.rs")), 5)
                    for name, digest in review["notices"].items():
                        self.assertEqual(sha256(crate / name), digest)
                    # A rewritten Cargo file manifest cannot authorize another source change.
                    source = crate / "src/cache.rs"
                    source.write_bytes(source.read_bytes() + b"\n")
                    record = read(crate / ".cargo-checksum.json")
                    record["files"]["src/cache.rs"] = sha256(source)
                    write(crate / ".cargo-checksum.json", record)
                    with self.assertRaisesRegex(ValueError, "compiler tree differs"):
                        vendor.verify_sources(directory, selected, catalog)
            invalid = root / "changed.crate"
            invalid.write_bytes(ORIGINAL.read_bytes() + b"\n")
            with self.assertRaisesRegex(ValueError, "archive checksum mismatch"):
                atspi_source.registry_files(invalid, atspi_source.ARCHIVE_SHA256)

    @unittest.skipUnless(HISTORICAL.is_dir(), "historical GUI registry unavailable")
    def test_historical_registry_keeps_original_runtime_dependencies(self):
        selected = {key: value for key, value in vendor.historical_startup_inputs().items()
                    if key == atspi_source.KEY or key[0] in VALIDATORS}
        self.assertEqual(len(selected), 3)
        with TemporaryDirectory() as raw:
            directory, catalog = prepare_registry(Path(raw), [HISTORICAL], False, selected)
            vendor.verify_sources(directory, selected, catalog)
            self.assertEqual(catalog[CRATE]["compilerTreeSha256"], atspi_source.ORIGINAL_TREE)
            self.assertEqual(catalog[CRATE]["transformations"], [])
            manifest = tomllib.loads((directory / CRATE / "Cargo.toml").read_text(encoding="utf-8"))
            self.assertTrue(VALIDATORS.issubset(manifest["dependencies"]))


if __name__ == "__main__":
    unittest.main()

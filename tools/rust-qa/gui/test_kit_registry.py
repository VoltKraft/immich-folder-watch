"""Verify current compiler projections independently of the original 385-crate comparison."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

QA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QA))
from gui.startup import vendor
from sources import kit_sources, prepare_registry, read, sha256

REGISTRIES = vendor.ROOT / "artifacts/rust/gui-registry"
CURRENT = REGISTRIES / vendor.CORRECTED_RECEIPT_SHA256 / "registry"
HISTORICAL = REGISTRIES / vendor.PRE_LOCKSTEP_RECEIPT_SHA256 / "registry"
PACKAGES = {tuple(key.rsplit("-", 1)): digest for key, digest in kit_sources.PINS.items()}


class KitRegistryTests(unittest.TestCase):
    def test_gui_acquisition_uses_the_projected_lock_without_registry_resolution(self):
        selected = vendor.locked(QA / "gui")
        self.assertNotIn(("zbus-lockstep", "0.5.2"), selected)
        requested = {}

        def acquire(name, output, digest):
            requested[output.name] = (name, digest)
            output.touch()

        with (TemporaryDirectory() as work, patch("sources.public_archive", side_effect=acquire),
              patch("sources.kit_sources.archive", return_value=b"projection"),
              patch("subprocess.run", side_effect=AssertionError("unexpected registry resolution"))):
            registry = Path(work)
            vendor.acquire_gui_archives(registry)
            self.assertEqual(requested, {f"{name}-{version}.crate": (name, digest)
                                        for (name, version), digest in selected.items()})
            cache = registry / "cache/ifw-gui"
            for key in PACKAGES:
                self.assertEqual((cache / ("-".join(key) + ".crate")).read_bytes(), b"projection")
            with self.assertRaisesRegex(ValueError, "Changed original archive"):
                vendor.acquire_gui_archives(registry)

    def test_unreviewed_gui_lock_never_acquires_archives(self):
        with (TemporaryDirectory() as work, patch.object(vendor, "sha256", return_value="unknown"),
              patch("sources.public_archive") as download):
            with self.assertRaisesRegex(ValueError, "GUI lock"):
                vendor.acquire_gui_archives(Path(work))
            download.assert_not_called()

    def test_require_the_reviewed_upstream_lock(self):
        self.assertLessEqual(PACKAGES.items(), vendor.selected_inputs().items())
        changed = {key: kit_sources.DERIVED["-".join(key)] for key in PACKAGES}
        with TemporaryDirectory() as work, patch("sources.public_archive") as download:
            with self.assertRaisesRegex(ValueError, "reduced source lock"):
                prepare_registry(Path(work), [], True, changed)
            download.assert_not_called()

    @unittest.skipUnless(CURRENT.is_dir(), "prepare the current GUI registry")
    def test_only_derived_cache_is_accepted_for_current_trees(self):
        with TemporaryDirectory() as work:
            root = Path(work)
            directory, catalog = prepare_registry(root, [CURRENT], False, PACKAGES)
            vendor.verify_sources(directory, PACKAGES, catalog)
            for key, digest in kit_sources.PINS.items():
                with self.subTest(key=key):
                    archive = root / "registry/cache/reviewed" / (key + ".crate")
                    self.assertEqual(sha256(archive), kit_sources.DERIVED[key])
                    self.assertEqual(read(directory / key / ".cargo-checksum.json")["package"], digest)
                    self.assertEqual(catalog[key]["transformations"], kit_sources.changes(key))
                    raw = archive.read_bytes()
                    archive.write_bytes(raw + b"\n")
                    with self.assertRaisesRegex(ValueError, "reviewed archive"):
                        vendor.verify_sources(directory, PACKAGES, catalog)
                    archive.write_bytes(raw)
            catalog[kit_sources.NAME]["transformations"].clear()
            with self.assertRaisesRegex(ValueError, "projected compiler receipt"):
                vendor.verify_sources(directory, PACKAGES, catalog)

    @unittest.skipUnless(HISTORICAL.is_dir(), "historical GUI registry unavailable")
    def test_producer_download_and_original_replay_have_distinct_caches(self):
        def acquire(name, output, digest):
            self.assertFalse(output.is_relative_to(root / "registry"))
            original = HISTORICAL / "cache/reviewed" / output.name
            self.assertEqual(sha256(original), digest)
            output.write_bytes(original.read_bytes())

        with TemporaryDirectory() as work:
            root = Path(work)
            with patch("sources.public_archive", side_effect=acquire):
                directory, catalog = prepare_registry(root, [], True, PACKAGES)
            vendor.verify_sources(directory, PACKAGES, catalog)
            for key in PACKAGES:
                filename = "-".join(key) + ".crate"
                cache = root / "registry/cache/reviewed" / filename
                self.assertEqual(sha256(cache), kit_sources.DERIVED["-".join(key)])
            # A historical lock must still select original archives when
            # both the current cache and the old registry are present.
            selected = dict(PACKAGES)
            validator = ("zbus-lockstep", "0.5.2")
            selected[validator] = vendor.historical_startup_inputs()[validator]
            directory, catalog = prepare_registry(root / "old", [root / "registry", HISTORICAL], False, selected)
            vendor.verify_sources(directory, selected, catalog)
            self.assertTrue(all(not row["transformations"] for row in catalog.values()))


if __name__ == "__main__":
    unittest.main()

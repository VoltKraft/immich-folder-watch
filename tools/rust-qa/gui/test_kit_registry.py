"""Verify current compiler projections independently of the original 385-crate comparison."""
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

QA = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(QA))
from gui.startup import vendor
from sources import kit_sources, prepare_registry, read, sha256, yaml_prepare

REGISTRIES = vendor.ROOT / "artifacts/rust/gui-registry"
CURRENT = REGISTRIES / vendor.CORRECTED_RECEIPT_SHA256 / "registry"
PRE_FIXTURES = REGISTRIES / "5beb13199662f9f654c636124bbb149feac3a723ef7c0e2d035f479f2e55de02" / "registry"
INPUTS = CURRENT if CURRENT.is_dir() else PRE_FIXTURES
HISTORICAL = REGISTRIES / vendor.PRE_LOCKSTEP_RECEIPT_SHA256 / "registry"
PACKAGES = {tuple(key.rsplit("-", 1)): digest for key, digest in kit_sources.PINS.items()}
BASE64 = INPUTS / "cache/reviewed" / (yaml_prepare.BASE64_NAME + ".crate")


class KitRegistryTests(unittest.TestCase):
    def test_base64_filtered_digest_never_replaces_the_lock(self):
        prefix = yaml_prepare.BASE64_NAME
        key = tuple(prefix.rsplit("-", 1))
        with TemporaryDirectory() as work, patch("sources.public_archive") as download:
            cache = Path(work)
            path = cache / (prefix + ".crate")
            path.write_bytes(b"synthetic filtered input")
            with patch.object(yaml_prepare, "BASE64_FILTERED", sha256(path)):
                self.assertFalse(vendor.ensure_archive(*key, yaml_prepare.BASE64_ORIGINAL, [cache], cache, True))
                with self.assertRaisesRegex(ValueError, "upstream lock"):
                    vendor.ensure_archive(*key, sha256(path), [cache], cache, True)
                path.write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "Changed original archive"):
                    vendor.ensure_archive(*key, yaml_prepare.BASE64_ORIGINAL, [cache], cache, True)
            download.assert_not_called()

    @unittest.skipUnless(BASE64.is_file(), "prepare the original base64 crate")
    def test_base64_replay_preserves_the_compiler_and_notice_evidence(self):
        import graphs
        import notices

        prefix = yaml_prepare.BASE64_NAME
        key = tuple(prefix.rsplit("-", 1))
        lock = yaml_prepare.BASE64_ORIGINAL
        selected = {key: lock}
        checksums = {(*key, graphs.REGISTRY): lock}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            files, changes = yaml_prepare.source_files(BASE64, prefix, lock)
            self.assertEqual(len(changes), 2)
            filtered = root / "input/cache/reviewed"
            filtered.mkdir(parents=True)
            (filtered / BASE64.name).write_bytes(kit_sources._pack(prefix, files))
            self.assertEqual(sha256(filtered / BASE64.name), yaml_prepare.BASE64_FILTERED)
            runs = []
            for label, registry in (("original", INPUTS), ("filtered", root / "input")):
                work = root / label
                directory, catalog = prepare_registry(work, [registry], False, selected)
                vendor.verify_sources(directory, selected, catalog)
                tree = directory / prefix
                package = dict(name=key[0], version=key[1], source=graphs.REGISTRY, manifest_path=tree / "Cargo.toml")
                record = graphs.audit.archive_inputs(package, checksums, False)
                cache = work / "registry/cache/reviewed"
                texts = notices.crate_members(prefix, lock, record["notices"], [cache])
                self.assertEqual(len(texts), 2)
                self.assertEqual(record["archiveSha256"], lock)
                self.assertEqual(catalog[prefix]["transformations"], changes)
                runs.append((catalog, record, texts, read(tree / ".cargo-checksum.json")))
            self.assertEqual(*runs)
            with patch.dict(catalog[prefix], transformations=[]), self.assertRaisesRegex(ValueError, "receipt"):
                vendor.verify_sources(directory, selected, catalog)
            (cache / BASE64.name).write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "reviewed archive"):
                vendor.verify_sources(directory, selected, catalog)
            with self.assertRaisesRegex(ValueError, "Cargo.lock"):
                graphs.audit.archive_inputs(package, checksums, False)
            with self.assertRaisesRegex(ValueError, "archive mismatch"):
                notices.crate_members(prefix, lock, record["notices"], [cache])

    @unittest.skipUnless(PRE_FIXTURES.is_dir(), "original GUI archives unavailable")
    def test_both_fixture_inputs_reproduce_the_same_gui_record_without_the_six_binaries(self):
        import graphs
        import notices

        before = read(PRE_FIXTURES.parent / "registry-sources.json")
        selected = {tuple(key.rsplit("-", 1)): before[key]["originalSha256"] for key in yaml_prepare.FIXTURES}
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            registry = PRE_FIXTURES
            for mode in ("original", "filtered"):
                directory, catalog = prepare_registry(root / mode, [registry], False, selected)
                vendor.verify_sources(directory, selected, catalog)
                vendor.write(root / "catalog.json", before | catalog)
                self.assertEqual(sha256(root / "catalog.json"), vendor.CORRECTED_RECEIPT_SHA256)
                registry = directory.parents[1]
                cache = registry / "cache/reviewed"
                for key, checksum in selected.items():
                    prefix = "-".join(key)
                    archive = cache / (prefix + ".crate")
                    self.assertEqual(sha256(archive), yaml_prepare.fixture_checksum(prefix, checksum))
                    tree = directory / prefix
                    record = read(tree / ".cargo-checksum.json")
                    self.assertEqual(record["package"], checksum)
                    omitted = yaml_prepare.fixture_reader()["REMOVALS"][prefix]
                    self.assertTrue(record["files"].keys().isdisjoint(omitted))
                    package = dict(name=key[0], version=key[1], source=graphs.REGISTRY, manifest_path=tree / "Cargo.toml")
                    locks = {(*key, graphs.REGISTRY): checksum}
                    audit = graphs.audit.archive_inputs(package, locks, True)
                    self.assertEqual(audit, graphs.audit.archive_inputs(package, locks, False))
                    self.assertEqual(audit["archiveSha256"], checksum)
                    original = notices.crate_members(prefix, checksum, audit["notices"], [PRE_FIXTURES / "cache/reviewed"])
                    self.assertTrue(original)
                    self.assertEqual(notices.crate_members(prefix, checksum, audit["notices"], [cache]), original)
            archive.write_bytes((PRE_FIXTURES / "cache/reviewed" / archive.name).read_bytes())
            with self.assertRaisesRegex(ValueError, "fixture archive"):
                vendor.verify_sources(directory, selected, catalog)

    @unittest.skipUnless(HISTORICAL.is_dir(), "historical GUI registry unavailable")
    def test_historical_registry_skips_the_reduced_cache_and_reproduces_its_own_catalog(self):
        reviewed = read(HISTORICAL.parent / "registry-sources.json")
        selected = {tuple(key.rsplit("-", 1)): reviewed[key]["originalSha256"] for key in yaml_prepare.FIXTURES}
        with TemporaryDirectory() as work:
            root = Path(work)
            prepare_registry(root / "current", [HISTORICAL], False, selected)
            selected["zbus-lockstep", "0.5.2"] = reviewed["zbus-lockstep-0.5.2"]["originalSha256"]
            mixed = [root / "current/registry", HISTORICAL]
            directory, catalog = prepare_registry(root / "old", mixed, False, selected)
            vendor.verify_sources(directory, selected, catalog)
            self.assertEqual(catalog, {key: reviewed[key] for key in catalog})
            with self.assertRaisesRegex(FileNotFoundError, "Missing (libloading|wit-bindgen)"):
                prepare_registry(root / "incomplete", mixed[:1], False, selected)

    def test_gui_acquisition_uses_the_projected_lock_without_registry_resolution(self):
        selected = vendor.locked(QA / "gui")
        self.assertNotIn(("zbus-lockstep", "0.5.2"), selected)
        requested = {}

        def acquire(name, output, digest):
            requested[output.name] = (name, digest)
            output.touch()

        with (TemporaryDirectory() as work, patch("sources.public_archive", side_effect=acquire),
              patch("sources.kit_sources.archive", return_value=b"projection"),
              patch.object(yaml_prepare, "fixture_archive", return_value=b"filtered"),
              patch("subprocess.run", side_effect=AssertionError("unexpected registry resolution"))):
            registry = Path(work)
            vendor.acquire_gui_archives(registry)
            self.assertEqual(requested, {f"{name}-{version}.crate": (name, digest)
                                        for (name, version), digest in selected.items()})
            cache = registry / "cache/ifw-gui"
            for key in PACKAGES:
                self.assertEqual((cache / ("-".join(key) + ".crate")).read_bytes(), b"projection")
            for prefix in yaml_prepare.FIXTURES:
                self.assertEqual((cache / (prefix + ".crate")).read_bytes(), b"filtered")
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

    @unittest.skipUnless(INPUTS.is_dir(), "prepare the current GUI registry")
    def test_only_derived_cache_is_accepted_for_current_trees(self):
        with TemporaryDirectory() as work:
            root = Path(work)
            directory, catalog = prepare_registry(root, [INPUTS], False, PACKAGES)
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

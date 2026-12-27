"""Check the ordinary worker's source projection without an installed Cargo registry."""
import hashlib
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[2]
QA = ROOT / "tools/rust-qa"
sys.path.insert(0, str(QA))
try:
    import kit_sources as kit
    import workspace_sources as worker
finally:
    sys.path.pop(0)


def reviews():
    storage = json.loads(worker.STORAGE.read_bytes())
    persistence = worker.union_packages(storage, json.loads(worker.YAML.read_bytes()))
    packages = worker.http.package_reviews(persistence, json.loads(worker.http.REALTIME.read_bytes()),
                                            json.loads(worker.http.REVIEW.read_bytes()))
    return storage, packages


class WorkerSources(unittest.TestCase):
    def test_worker_lock_and_receipt_track_the_reduction(self):
        storage, packages = reviews()
        worker.workspace_inputs(ROOT / "rust", packages, storage["sqlite"]["flags"])
        projected = {p["name"] + "-" + p["version"]: p["archive_sha256"] for p in packages
                     if p["name"] + "-" + p["version"] in kit.PINS}
        self.assertEqual(projected, {name: kit.PINS[name] for name in (kit.NAME, kit.MEMCHR)})
        self.assertEqual(worker.DIRECTORY.parent.name, worker.MANIFEST_SHA256)
        self.assertTrue({QA / "kit_sources.py", kit.REVIEW, kit.REPLACEMENT, kit.KEYSYM_SOURCE} <= set(worker.http.sources()))

    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.cache = self.root / "registry/cache/private"
        self.cache.mkdir(parents=True)
        self.archive = self.cache / (kit.NAME + ".crate")
        self.vendor = self.root / "vendor"
        self.pin = next(row for row in reviews()[1] if row["name"] == "libc")

    def test_changed_archive_and_wrong_upstream_identity_fail_before_extraction(self):
        self.archive.write_bytes(b"unreviewed")
        with self.assertRaisesRegex(ValueError, "Unexpected source"):
            worker.http.prepare([self.pin], self.root, self.vendor, False)
        with self.assertRaisesRegex(ValueError, "upstream archive identity"):
            wrong = dict(self.pin, archive_sha256=kit.DERIVED[kit.NAME])
            worker.http.prepare([wrong], self.root, self.root / "second", False)
        self.assertFalse(any(self.vendor.iterdir()))

    def test_kit_input_preserves_upstream_cargo_checksum_and_rejects_reintroduced_files(self):
        files = {"Cargo.toml": b'[package]\nname="libc"\nversion="0.2.191"\nlicense="MIT OR Apache-2.0"\n',
                 "src/lib.rs": b"// isolated fixture\n"}
        self.archive.write_bytes(kit._pack(kit.NAME, files))
        derived = worker.sha256(self.archive)
        hashes = {name: hashlib.sha256(data).hexdigest() for name, data in files.items()}
        changes = [{"action": "omit", "path": "src/unix/nto/mod.rs", "original_sha256": "a" * 64}]
        pin = dict(self.pin, notices=[])
        with patch.dict(kit.DERIVED, {kit.NAME: derived}), patch.dict(kit.CHANGES, {kit.NAME: changes}), \
                patch.dict(kit.TREES, {kit.NAME: worker.http.fingerprint(hashes)}):
            manifest = worker.http.prepare([pin], self.root, self.vendor, False)
            row, = manifest["packages"]
            self.assertEqual(row["kit_archive_sha256"], derived)
            self.assertEqual(row["changes"], changes)
            folder = self.vendor / kit.NAME
            checksums = json.loads((folder / ".cargo-checksum.json").read_bytes())
            self.assertEqual(checksums, {"package": kit.PINS[kit.NAME], "files": hashes})
            path = self.root / "source-manifest.json"
            worker.http.yaml_source.write_json(path, manifest)
            with patch.object(worker, "MANIFEST_SHA256", worker.sha256(path)):
                worker.read_vendor(self.root, [pin])
                unwanted = folder / changes[0]["path"]
                unwanted.parent.mkdir(parents=True)
                unwanted.write_bytes(b"unexpected")
                with self.assertRaisesRegex(ValueError, "Changed filtered product files"):
                    worker.read_vendor(self.root, [pin])
            row["changes"] = []
            worker.http.yaml_source.write_json(path, manifest)
            with patch.object(worker, "MANIFEST_SHA256", worker.sha256(path)):
                with self.assertRaisesRegex(ValueError, "Changed projected workspace input"):
                    worker.read_vendor(self.root, [pin])


if __name__ == "__main__":
    unittest.main()

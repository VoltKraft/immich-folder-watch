"""Negative controls for the filtered corresponding-source recipe."""

import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import restore
import run

from prepare import PROMOTION, bundle, digest, file_digest, source_files


class SourceFilterTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        self.archive = self.root / "source.crate"

    def test_project_license_accompanies_first_party_sources(self):
        output = self.root / "assessment"
        run.record_sources(output, run.ROOT / "rust/tests/fixtures/legacy/windows")
        original = run.ROOT / "LICENSE"
        self.assertEqual((output / "first-party-sources/LICENSE").read_bytes(), original.read_bytes())
        index = json.loads((output / "first-party-source-hashes.json").read_bytes())
        self.assertEqual(index["LICENSE"], file_digest(original))

    def test_worker_restore_keeps_gui_archives_out_of_the_yaml_cache(self):
        args = ["--vendor", str(self.root / "vendor"), "--archive", str(self.archive)]
        with patch.object(restore, "ROOT", self.root), patch.object(restore, "restore") as run:
            restore.main(args)
            cache = self.root / "artifacts/rust/yaml-assessment/private-cache"
            self.assertEqual(run.call_args.args[0], cache.resolve())
            restore.main([*args, "--offline"])
            self.assertEqual(run.call_args.args[0], cache.resolve())
            self.assertTrue(run.call_args.args[-1])
            restore.main([*args, "--offline", "--cargo-home", str(self.root / "custom")])
            self.assertEqual(run.call_args.args[0], (self.root / "custom").resolve())

    def package(self, entries):
        with tarfile.open(self.archive, "w:gz") as archive:
            for name, content in entries:
                member = tarfile.TarInfo(name)
                member.size = len(content)
                archive.addfile(member, io.BytesIO(content))
        return file_digest(self.archive)

    def test_filter_is_exact_and_keeps_code_and_notices(self):
        code = b"pub fn synthetic() {}\n"
        notice = b"Synthetic test notice\n"
        entries = [("base64-0.23.1/README.md", b"Before\n" + PROMOTION + b"After\n"),
                   ("base64-0.23.1/icon_CLion.svg", b"Synthetic non-image placeholder"),
                   ("base64-0.23.1/src/lib.rs", code), ("base64-0.23.1/LICENSE-MIT", notice)]
        checksum = self.package(entries)
        first, changes = source_files(self.archive, "base64-0.23.1", checksum)
        self.assertEqual(first, source_files(self.archive, "base64-0.23.1", checksum)[0])
        self.assertEqual(first["src/lib.rs"], code)
        self.assertEqual(first["LICENSE-MIT"], notice)
        self.assertEqual(first["README.md"], b"Before\nAfter\n")
        self.assertNotIn("icon_CLion.svg", first)
        self.assertEqual(len(changes), 2)
        with self.assertRaisesRegex(ValueError, "checksum"):
            source_files(self.archive, "base64-0.23.1", "0" * 64)
        checksum = self.package([(name, content.replace(PROMOTION, b"changed promotion")) for name, content in entries])
        with self.assertRaisesRegex(ValueError, "expected exact"):
            source_files(self.archive, "base64-0.23.1", checksum)

    def test_unsafe_duplicate_and_link_members_are_rejected(self):
        for name in ("pkg/../outside", "C:/outside", "pkg/a\\outside"):
            checksum = self.package([(name, b"x")])
            with self.assertRaisesRegex(ValueError, "unsafe"):
                source_files(self.archive, "pkg", checksum)
        checksum = self.package([("pkg/file", b"x"), ("pkg/file", b"y")])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            source_files(self.archive, "pkg", checksum)
        with tarfile.open(self.archive, "w:gz") as archive:
            member = tarfile.TarInfo("pkg/link")
            member.type = tarfile.SYMTYPE
            member.linkname = "../outside"
            archive.addfile(member)
        with self.assertRaisesRegex(ValueError, "links"):
            source_files(self.archive, "pkg", file_digest(self.archive))

    def test_filtered_bundle_is_byte_reproducible(self):
        source = self.root / "vendor"
        source.mkdir()
        (source / "LICENSE").write_bytes(b"Synthetic notice\n")
        first, second = self.root / "first.tar", self.root / "second.tar"
        bundle(source, {"test": digest(b"synthetic")}, first)
        bundle(source, {"test": digest(b"synthetic")}, second)
        self.assertEqual(first.read_bytes(), second.read_bytes())
        with tarfile.open(first, "r:") as archive:
            self.assertEqual(archive.getnames(), ["source-filter.json", "vendor/LICENSE"])
            self.assertEqual(archive.extractfile("vendor/LICENSE").read(), b"Synthetic notice\n")


if __name__ == "__main__":
    unittest.main()

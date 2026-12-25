"""Negative controls for the filtered corresponding-source recipe."""

import io
import json
from pathlib import Path
import tarfile
import tempfile
import unittest
from unittest.mock import patch

import prepare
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

    def test_fixture_filter_authenticates_the_archive_and_keeps_historical_files_separate(self):
        reader = prepare.fixture_reader()
        for prefix in prepare.FIXTURES:
            filename = prefix + ".crate"
            omitted = reader["REMOVALS"][prefix]
            binaries = {name: b"inert " + name.encode() for name in omitted}
            sources = {"LICENSE": b"test license", "src/lib.rs": b"// test"}
            original = self.package([(prefix + "/" + k, v) for k, v in (sources | binaries).items()])
            with (self.subTest(package=prefix), patch.dict(reader["ORIGINALS"], {filename: original}),
                  patch.dict(omitted, {k: digest(v) for k, v in binaries.items()})):
                raw = self.archive.read_bytes()
                reduced = reader["_transform"](filename, raw)
                with patch.dict(reader["REDUCED"], {filename: digest(reduced)}):
                    self.assertTrue(prepare.matches_archive(prefix, original, original))
                    self.assertTrue(prepare.matches_archive(prefix, original, digest(reduced)))
                    self.assertFalse(prepare.matches_archive(prefix, digest(reduced), digest(reduced)))
                    self.assertEqual(source_files(self.archive, prefix, original, historical=True)[0], sources | binaries)
                    self.assertEqual(source_files(self.archive, prefix, original), (sources, []))
                    self.archive.write_bytes(reduced)
                    self.assertEqual(source_files(self.archive, prefix, original), (sources, []))
                    with self.assertRaisesRegex(ValueError, "upstream fixture lock"):
                        source_files(self.archive, prefix, digest(reduced))
                    with self.assertRaisesRegex(ValueError, "upstream fixture lock"):
                        source_files(self.archive, prefix, digest(reduced), historical=True)
                    with self.assertRaisesRegex(ValueError, "checksum"):
                        source_files(self.archive, prefix, original, historical=True)
                    self.archive.write_bytes(reduced + b"changed")
                    with self.assertRaisesRegex(ValueError, "Unexpected original archive"):
                        source_files(self.archive, prefix, original)

    def test_only_the_upstream_lock_can_select_the_reviewed_base64_archive(self):
        review = (prepare.HERE / "inputs.json").read_bytes()
        self.assertEqual(digest(review), prepare.YAML_REVIEW)
        row, = (p for p in json.loads(review)["packages"] if p["name"] == "base64")
        self.assertEqual(row["filtered_tree_sha256"], prepare.BASE64_TREE)
        self.assertEqual(row["archive_sha256"], prepare.BASE64_ORIGINAL)
        args = (row["name"] + "-" + row["version"], row["archive_sha256"], prepare.BASE64_FILTERED)
        self.assertTrue(prepare.is_filtered(*args))
        for i, value in enumerate(("other-0.23.1", prepare.BASE64_FILTERED, prepare.BASE64_ORIGINAL)):
            self.assertFalse(prepare.is_filtered(*args[:i], value, *args[i + 1:]))

    def test_distribution_readers_reject_another_lock_or_a_renamed_filtered_archive(self):
        name, upstream, filtered = prepare.BASE64_NAME, prepare.BASE64_ORIGINAL, prepare.BASE64_FILTERED
        self.assertTrue(prepare.matches_archive(name, upstream, upstream))
        self.assertTrue(prepare.matches_archive(name, upstream, filtered))
        self.assertTrue(prepare.matches_archive("other", "a" * 64, "a" * 64))
        for values in ((name, "a" * 64, "a" * 64), (name, filtered, filtered), (name, upstream, "0" * 64),
                       ("other", filtered, filtered), ("other", upstream, filtered)):
            with self.subTest(values=values):
                self.assertFalse(prepare.matches_archive(*values))

    def filtered_archive(self):
        name = prepare.BASE64_NAME
        self.archive = self.root / "registry/cache/reviewed" / (name + ".crate")
        self.archive.parent.mkdir(parents=True)
        original = self.package([(name + "/README.md", b"Intro\n" + PROMOTION + b"End\n"),
                                 (name + "/icon_CLion.svg", b"placeholder"), (name + "/src/lib.rs", b"code"),
                                 (name + "/LICENSE-MIT", b"notice")])
        row = dict(name="base64", version="0.23.1", archive_sha256=original,
                   notices=[dict(path="LICENSE-MIT", sha256=digest(b"notice"))])
        inputs = dict(packages=[row])
        manifest = prepare.prepare(self.root, self.root / "original", inputs)
        observed = manifest["packages"][0]
        tree = observed["filtered_tree_sha256"]
        row.update(filtered_tree_sha256=tree, source_filter=observed["changes"])
        prepare.write_json(self.root / "inputs.json", inputs)
        folder = self.root / "original" / name
        filtered = self.package([(name + "/" + path, (folder / path).read_bytes()) for path in observed["files"]])
        self.enterContext(patch.multiple(prepare, HERE=self.root, BASE64_ORIGINAL=original, BASE64_FILTERED=filtered,
                                         BASE64_TREE=tree, YAML_REVIEW=file_digest(self.root / "inputs.json")))
        return inputs, manifest

    def test_both_archives_produce_the_same_sources_changes_and_cargo_identity(self):
        inputs, expected = self.filtered_archive()
        observed = prepare.prepare(self.root, self.root / "filtered", inputs)
        self.assertEqual(observed, expected)
        self.assertEqual(len(observed["packages"][0]["changes"]), 2)
        before = self.root / "original" / prepare.BASE64_NAME
        after = self.root / "filtered" / prepare.BASE64_NAME
        for path in (*observed["packages"][0]["files"], ".cargo-checksum.json"):
            self.assertEqual((before / path).read_bytes(), (after / path).read_bytes())
        self.assertEqual(json.loads((after / ".cargo-checksum.json").read_bytes())["package"], prepare.BASE64_ORIGINAL)

    def test_reject_wrong_lock_review_or_tree_even_for_a_pinned_filtered_archive(self):
        self.filtered_archive()
        for checksum in (prepare.BASE64_FILTERED, "0" * 64):
            with self.subTest(checksum=checksum), self.assertRaisesRegex(ValueError, "checksum"):
                source_files(self.archive, prepare.BASE64_NAME, checksum)
        with patch.object(prepare, "BASE64_TREE", "0" * 64), self.assertRaisesRegex(ValueError, "compiler files"):
            source_files(self.archive, prepare.BASE64_NAME, prepare.BASE64_ORIGINAL)
        path = self.root / "inputs.json"
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "source review"):
            source_files(self.archive, prepare.BASE64_NAME, prepare.BASE64_ORIGINAL)
        self.archive.write_bytes(self.archive.read_bytes() + b"changed")
        with self.assertRaisesRegex(ValueError, "checksum"):
            source_files(self.archive, prepare.BASE64_NAME, prepare.BASE64_ORIGINAL)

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

"""Reject cross-program, build-role and source substitutions in ordinary Linux evidence."""
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sbom_ordinary as ordinary
from sbom_ordinary import sbom, sbom_inputs as inputs


class OrdinaryInputs(unittest.TestCase):
    def test_transitive_and_host_dependencies_remain_attached_to_their_roots(self):
        pairs = {"combined": ["editor", "database"], "database": ["builder"], "editor": ["gui"]}
        self.assertEqual(inputs.closure(pairs, "editor"), ["editor", "gui"])
        self.assertEqual(inputs.closure(pairs, "combined"), ["builder", "combined", "database", "editor", "gui"])
        graph = {"edges": [(a, b) for a, edges in pairs.items() for b in edges]}
        baseline = {("combined", "DEPENDS_ON", "database"), ("builder", "BUILD_DEPENDENCY_OF", "database")}
        manifests = {"combined": {"dependencies": {"editor": {}}},
                     "editor": {"target": {"cfg(test)": {"dependencies": {"gui": {}}}}}}
        self.assertIn(("builder", "BUILD_DEPENDENCY_OF", "database"), inputs.dependency_roles(graph, baseline, manifests))
        manifests["editor"]["build-dependencies"] = {"gui": {}}
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            inputs.dependency_roles(graph, baseline, manifests)
        with self.assertRaisesRegex(ValueError, "Lost"):
            inputs.dependency_roles({"edges": []}, baseline, manifests)

    def test_registry_source_and_compiled_manifest_must_match_each_other(self):
        registry = "registry+https://github.com/rust-lang/crates.io-index"
        sha = "a" * 64
        lock = f'[[package]]\nname="dep"\nversion="1"\nsource="{registry}"\nchecksum="{sha}"'.encode()
        inventory = {"packages": [dict(name="dep", version="1", source=registry, archiveSha256=sha)]}
        real = dict(reason="compiler-artifact", package_id=registry + "#dep@1", manifest_path="/vendor/dep-1/Cargo.toml",
                    target={"src_path": "/vendor/dep-1/src/lib.rs"})
        def check(item, locked=lock):
            inputs.compiler_sources([json.dumps(item)], ["dep v1"], inventory, {}, locked)
        check(real)
        for change in ({"package_id": "path+file:///project/dep#1"}, {"manifest_path": "/project/dep/Cargo.toml"},
                       {"target": {"src_path": "/vendor/dep-1/../other.rs"}}):
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "compiler source"):
                check({**real, **change})
        with self.assertRaisesRegex(ValueError, "checksum"):
            check(real, lock.replace(sha.encode(), b"7" * 64))

    def test_edited_project_or_license_fails_against_the_original_index(self):
        name = "src/lib.rs"
        data = b"reviewed source"
        index = {name: sbom.sha(data)}
        with patch.object(sbom, "blob", return_value=b"project license"):
            for contents in (data, data + b" changed"):
                archive = BytesIO()
                with ZipFile(archive, "w") as z:
                    z.writestr(name, contents)
                    z.writestr("LICENSE", b"project license")
                    z.writestr(sbom.PROFILE + "/Cargo.lock", b"lock")
                if contents == data:
                    self.assertEqual(inputs.project_files(archive.getvalue(), index, b"lock", "revision")[name], data)
                else:
                    with self.assertRaisesRegex(ValueError, "Changed project"):
                        inputs.project_files(archive.getvalue(), index, b"lock", "revision")

    def test_original_zip_digest_is_checked_before_reading_cargo_or_elf_data(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / "original.zip"
            path.write_bytes(b"changed archive")
            with self.assertRaisesRegex(ValueError, "checksum mismatch"):
                inputs.read(path, "1" * 64, Path(temp))

    def test_editor_license_conclusion_keeps_the_manifest_declaration_visible(self):
        data = {"rust/Cargo.toml": b'[workspace.package]\nlicense = "AGPL-3.0-only"\nversion="0.0.0"',
                "tools/rust-qa/gui/Cargo.toml": b'[package]\nname="native-gui-assessment"\nversion="0.0.0"'}
        row, = ordinary.first_party(data, "revision").values()
        self.assertEqual((row["licenseDeclared"], row["licenseConcluded"]), ("NOASSERTION", "AGPL-3.0-only"))
        data["tools/rust-qa/gui/Cargo.toml"] += b'\nlicense="MIT"'
        with self.assertRaisesRegex(ValueError, "first-party license"):
            ordinary.first_party(data, "revision")


if __name__ == "__main__":
    unittest.main()

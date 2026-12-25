"""Check archive, dependency, grant and PE import attribution for the ordinary Windows programs."""
from io import BytesIO
import json
from pathlib import Path, PureWindowsPath
import sys
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sbom_windows as windows
from sbom_inputs_windows import compiler_sources, import_rows, sbom_inputs, zip_prefix
from sbom_sources import apply_changes, confirm_source_notices, ordinary, renderer_identity, verify_rights
from source_index import TARGET


def zipped(members):
    buffer = BytesIO()
    with ZipFile(buffer, "w") as z:
        for path, data in members.items():
            z.writestr(path, data)
    return buffer.getvalue()


class WindowsAttribution(unittest.TestCase):
    def test_original_and_projected_painter_inputs_belong_to_distinct_reviews(self):
        old = dict(eguiWgpuArchiveSha256="upstream")
        current = dict(old, eguiWgpuProjectedArchiveSha256="reduced")
        projection = dict(archiveSha256="reduced", reviewSha256="review")
        source = dict(name="egui-wgpu", archiveSha256="upstream")
        projected = dict(source, sourceProjection=projection)

        def identity(policy, archived, row):
            records = {"archives": {"egui-wgpu-0.37.0.crate": archived}}
            return renderer_identity(policy, records, {"packages": [row]})

        expected = dict(upstreamArchiveSha256="upstream")
        self.assertEqual(identity(old, "upstream", source), expected)
        self.assertEqual(identity(current, "reduced", projected), dict(expected, sourceProjection=projection))
        for args in [(current, "upstream", source), (current, "reduced", source),
                     (current, "reduced", dict(projected, archiveSha256="reduced")),
                     (old, "upstream", projected), (old, "reduced", projected)]:
            with self.subTest(args=args), self.assertRaises(ValueError):
                identity(*args)

    def test_repeated_dll_identity_preserves_both_native_descriptors_and_thunks(self):
        report = "  Image has the following dependencies:\r\n    kernel32.dll\r\n    KERNEL32.dll\r\n"
        table = {"kernel32.dll": ["CloseHandle"], "KERNEL32.dll": ["WriteFile", "#12"]}
        self.assertEqual(import_rows(report, table), table)
        for bad in ({"kernel32.dll": ["CloseHandle"]}, {**table, "KERNEL32.dll": []},
                    {**table, "EXTRA.dll": ["CreateFileW"]}):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "PE imports"):
                import_rows(report, bad)

    def test_cargo_alias_uses_the_compiled_package_and_rejects_ambiguous_roles(self):
        alias = {"cpu_painter": {"package": "hdrshot-egui-backend", "path": "../../cpu/hdrshot-egui-backend"}}
        manifest = {"egui-wgpu v1": {"target": {"cfg(windows)": {"dependencies": alias}}}}
        graph = {"edges": [["egui-wgpu v1", "hdrshot-egui-backend v1"]]}
        self.assertEqual(sbom_inputs.dependency_roles(graph, [], manifest),
                         {("egui-wgpu v1", "DEPENDS_ON", "hdrshot-egui-backend v1")})
        manifest["egui-wgpu v1"]["build-dependencies"] = alias
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            sbom_inputs.dependency_roles(graph, [], manifest)
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            sbom_inputs.dependency_roles({"edges": [["egui-wgpu v1", "cpu_painter v1"]]}, [], manifest)

    def test_retained_and_painter_grants_must_equal_both_original_bundles(self):
        inner = zipped({"notices/eframe/LICENSE": b"eframe grant"})
        source = zipped({"eframe-source.zip": inner, "notices/cpu/LICENSE": b"CPU grant"})
        original = {"retained/notices/eframe/LICENSE": b"eframe grant", "notices/cpu/LICENSE": b"CPU grant"}
        self.assertEqual(verify_rights(BytesIO(source), BytesIO(zipped(original))),
                         {"windows/" + k: v for k, v in original.items()})
        for bad in ({"notices/cpu/LICENSE": b"CPU grant"}, {**original, "notices/cpu/LICENSE": b"changed"},
                    {**original, "notices/extra": b"unreviewed"}):
            with self.subTest(paths=sorted(bad)), self.assertRaisesRegex(ValueError, "source notice archive"):
                verify_rights(BytesIO(source), BytesIO(zipped(bad)))

    def test_reconstruction_records_the_actual_tree_and_its_upstream_separately(self):
        key = "eframe v1"
        row = {"sourceInfo": '{"upstreamArchiveSha256":"stock"}', "checksums": ["stock"],
               "downloadLocation": "https://example.org/stock", "licenseConcluded": "MIT"}
        refs = {key: {"compilerTree": "old-tree", "notices": ["original"]}}
        revised = {"eframe": {"compiledTree": "actual-tree", "notices": ["original", "additional"]}}
        apply_changes(revised, {ordinary.cargo_id(key): row}, refs)
        self.assertNotIn("checksums", row)
        self.assertEqual(row["downloadLocation"], windows.sbom.UNKNOWN)
        self.assertEqual(row["licenseConcluded"], windows.sbom.UNKNOWN)
        self.assertEqual(json.loads(row["sourceInfo"])["reviewedUpstream"]["upstreamArchiveSha256"], "stock")
        self.assertEqual((refs[key]["reviewedUpstreamTree"], refs[key]["compilerTree"]), ("old-tree", "actual-tree"))
        self.assertEqual(refs[key]["notices"], ["additional", "original"])

    def test_changed_source_local_rights_in_compiler_tree_require_a_new_review(self):
        info = {"packages": [{"name": "winit", "sourceAttributions": {
            "src/keyboard.rs": {"sha256": windows.sbom.sha(b"original credit")}}}]}
        for data in (b"original credit", b"changed credit"):
            archive = zipped({"eframe-source.zip": zipped({}), "compiled/artifacts/retained/winit/src/keyboard.rs": data})
            with ZipFile(BytesIO(archive)) as bundle:
                if data == b"original credit":
                    confirm_source_notices(bundle, info, {"winit": {}}, TARGET)
                else:
                    with self.assertRaisesRegex(ValueError, "file-local rights"):
                        confirm_source_notices(bundle, info, {"winit": {}}, TARGET)

    def test_different_witness_layouts_cannot_supply_the_same_compiler_receipt(self):
        raw = zipped({"compiler.json": b"one", "ordinary-arm64-inputs/compiler.json": b"two"})
        with ZipFile(BytesIO(raw)) as z, self.assertRaisesRegex(ValueError, "ambiguous original"):
            zip_prefix(z, "compiler.json", ("", "ordinary-arm64-inputs/"))

    def test_registry_package_must_come_from_the_reviewed_directory_and_lock(self):
        project = PureWindowsPath("C:/runner/project")
        registry = "registry+https://github.com/rust-lang/crates.io-index"
        lock = f'[[package]]\nname="dep"\nversion="0.1"\nsource="{registry}"\nchecksum="published"'.encode()
        row = {"name": "dep", "version": "0.1", "source": registry, "archiveSha256": "published"}
        directory = "C:/runner/registry/src/reviewed/dep-0.1"
        item = {"reason": "compiler-artifact", "package_id": registry + "#dep@0.1",
                "manifest_path": directory + "/Cargo.toml", "target": {"src_path": directory + "/lib.rs"}}
        def check(record, selected=lock):
            compiler_sources([json.dumps(record)], TARGET, project, {}, {"features": {"dep v0.1": [[]]}},
                             {"packages": [row]}, selected)
        check(item)
        with self.assertRaisesRegex(ValueError, "Unreviewed"):
            check(item, lock.replace(b"published", b"other"))
        with self.assertRaisesRegex(ValueError, "source"):
            check({**item, "package_id": "path+file:///" + directory + "#dep@0.1"})
        with self.assertRaisesRegex(ValueError, "crate root"):
            check({**item, "target": {"src_path": directory + "/../other/lib.rs"}})


if __name__ == "__main__":
    unittest.main()

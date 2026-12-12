"""Check boundaries that could otherwise validate the wrong source or import ABI."""

import copy
import struct
import tempfile
import unittest
from pathlib import Path

from formats import AMD64, ARM64, import_headers
from inputs import upstream
from relink import REGISTRY, check_access, check_link_response, compare_lock, graph_signature


def import_archive(flags, machine=ARM64):
    strings = b"IsProcessorFeaturePresent\0kernel32.dll\0"
    obj = struct.pack("<HHHHIIHH", 0, 0xffff, 0, machine, 0, len(strings), 792, flags) + strings
    header = f"{'kernel32.dll/':<16}{0:<12}{0:<6}{0:<6}{'644':<8}{len(obj):<10}`\n".encode("ascii")
    return b"!<arch>\n" + header + obj + (b"\n" if len(obj) % 2 else b"")


class InputBoundaries(unittest.TestCase):
    def test_x64_rejects_arm64_despite_identical_export_names(self):
        with tempfile.TemporaryDirectory() as folder:
            lib = Path(folder) / "test.lib"
            lib.write_bytes(import_archive(4, AMD64))
            self.assertIn("kernel32.dll", import_headers(lib, AMD64)[0])
            with self.assertRaisesRegex(ValueError, "machine"):
                import_headers(lib, ARM64)
            lib.write_bytes(import_archive(4, ARM64))
            with self.assertRaisesRegex(ValueError, "machine"):
                import_headers(lib, AMD64)

    def test_link_response_rejects_a_published_sibling_with_the_same_filename(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            original = root / "published/windows.0.52.0.lib"
            rebuilt = root / "rebuilt/windows.0.52.0.lib"
            for path in (original, rebuilt):
                path.parent.mkdir()
                path.touch()
            response = root / "link.rsp"
            response.write_text(f'"{original}"\r\n', encoding="utf-16")
            with self.assertRaisesRegex(ValueError, "isolated import library"):
                check_link_response(response, rebuilt)
            response.write_text(f'"{rebuilt}"\r\n', encoding="utf-16")
            check_link_response(response, rebuilt)

    def test_forged_import_kind_fails_even_with_the_expected_name(self):
        with tempfile.TemporaryDirectory() as folder:
            lib = Path(folder) / "test.lib"
            lib.write_bytes(import_archive(4))
            self.assertEqual(import_headers(lib), ({"kernel32.dll": {"IsProcessorFeaturePresent": 792}}, 0))
            lib.write_bytes(import_archive(5))
            with self.assertRaisesRegex(ValueError, "function type"):
                import_headers(lib)

    def test_unreviewed_filtered_archive_refused_before_extraction(self):
        with tempfile.TemporaryDirectory() as folder:
            archive = Path(folder) / "candidate.tar"
            archive.write_bytes(b"wrong input")
            dest = Path(folder) / "sources"
            with self.assertRaisesRegex(ValueError, "tar identity"):
                upstream(dest, False, archive)
            self.assertFalse(dest.exists())

    def test_arm64_graph_preserves_features_and_rejects_foreign_path_sources(self):
        with tempfile.TemporaryDirectory() as folder:
            home = Path(folder).resolve()
            origin = home / "registry/src/index/example-1.0/Cargo.toml"
            package = {"id": "registry#example", "name": "example", "version": "1.0",
                       "source": REGISTRY, "manifest_path": str(origin)}
            node = {"id": package["id"], "deps": [], "features": ["first"]}
            metadata = {"packages": [package], "resolve": {"nodes": [node]}}
            expected = graph_signature(metadata, {}, home)
            source = home / "imports"
            package.update(id="path#example", source=None, manifest_path=str(source / "Cargo.toml"))
            node["id"] = package["id"]
            self.assertEqual(expected, graph_signature(metadata, {"example": source}, home))
            with self.assertRaisesRegex(ValueError, "Unexpected local Cargo source"):
                graph_signature(metadata, {"example": home / "sibling"}, home)
            node["features"].append("second")
            self.assertNotEqual(expected, graph_signature(metadata, {"example": source}, home))

    def test_relinked_get_approval_must_match_the_original_outcome(self):
        cases = {str(i): {"requests": [], "result": {"next": "KeyRejected"}, "redirectConnected": False}
                 for i in range(14)}
        original = {"probeSha256": "first", "cases": cases}
        rebuilt = {"probeSha256": "second", "cases": dict(cases)}
        check_access(original, rebuilt, "second")
        rebuilt["cases"]["1"] = {**cases["1"], "result": {"next": "PermissionChecksRequired"}}
        with self.assertRaisesRegex(ValueError, "access observations differ"):
            check_access(original, rebuilt, "second")

    def test_relinked_empty_uploads_allow_only_a_fresh_boundary(self):
        names = ["fallback", "fallback-bounded", "fallback-redirect", "fallback-rejected"]
        cases = {str(n): {"requests": [], "result": {}, "redirectConnected": False} for n in range(13)}
        for index, name in enumerate(names):
            request = {"method": "POST", "path": "/reverse/Media/API/assets", "keyMatched": True,
                       "userAgentMatched": True, "emptyMultipart": True,
                       "boundary": f"00000000-0000-4000-8000-{index:012x}"}
            cases[name] = {"requests": [request], "result": {}, "redirectConnected": False}
        original = {"probeSha256": "original", "cases": cases}
        rebuilt = copy.deepcopy(original)
        rebuilt["probeSha256"] = "rebuilt"
        post = rebuilt["cases"]["fallback"]["requests"][0]
        post["boundary"] = "11111111-1111-4111-8111-111111111111"
        check_access(original, rebuilt, "rebuilt")
        for change in ({"emptyMultipart": False}, {"path": "/assets"}, {"boundary": "bogus"},
                       {"boundary": cases["fallback-rejected"]["requests"][0]["boundary"]}):
            with self.subTest(change=change):
                trial = copy.deepcopy(rebuilt)
                trial["cases"]["fallback"]["requests"][0].update(change)
                with self.assertRaises(ValueError):
                    check_access(original, trial, "rebuilt")

    def test_variant_may_only_replace_the_one_registry_artifact(self):
        before = {"package": [{"name": "windows_aarch64_msvc", "version": "0.52.6",
                               "source": "registry", "checksum": "original"}]}
        after = {"package": [{"name": "windows_aarch64_msvc", "version": "0.52.6"},
                             {"name": "extra"}]}
        with self.assertRaisesRegex(ValueError, "remaining transport lock"):
            compare_lock(before, after)

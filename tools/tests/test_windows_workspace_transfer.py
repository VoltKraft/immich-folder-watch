"""Controls for separating Cargo's Windows compile output from local execution."""

import json
from pathlib import Path
import runpy
import subprocess
import sys
import unittest


RUNNER = runpy.run_path(str(Path(__file__).resolve().parents[1] / "rust-qa/windows-local/workspace.py"))


class WorkspaceTransferTests(unittest.TestCase):
    def test_product_comparison_starts_with_an_isolated_guest_interpreter(self):
        comparison = Path(__file__).resolve().parents[1] / "rust-qa/storage/product_snapshot.py"
        subprocess.run([sys.executable, "-IB", comparison, "--help"], capture_output=True, check=True)

    def test_only_executable_test_targets_are_transferred(self):
        artifact = {"reason": "compiler-artifact", "package_id": "safe-fs", "profile": {"test": True},
                    "target": {"name": "handles", "kind": ["test"]}, "executable": r"D:\build\handles-abc.exe"}
        messages = [{"reason": "build-finished", "success": True}, dict(artifact, executable=None),
                    dict(artifact, profile={"test": False}), artifact]
        stream = "\n".join(map(json.dumps, messages))
        self.assertEqual(list(RUNNER["harnesses"](stream)), ["handles-abc.exe"])
        with self.assertRaises(ValueError):
            RUNNER["harnesses"](stream + "\n" + json.dumps(artifact))

    def test_apply_peer_requires_the_application_integration_test(self):
        crate = r"D:\checkout\rust\apps\immich-folder-watch"
        target = {"name": "native_http", "kind": ["test"], "src_path": crate + r"\tests\native_http.rs"}
        artifact = {"reason": "compiler-artifact", "manifest_path": crate + r"\Cargo.toml",
                    "profile": {"test": True}, "target": target, "executable": r"D:\build\native_http-ab.exe"}
        read = RUNNER["apply_program"]
        self.assertEqual(read(json.dumps(artifact).encode()), "native_http-ab.exe")
        for change in ({"target": dict(target, src_path=crate + r"\src\main.rs")},
                       {"manifest_path": r"D:\other\Cargo.toml"}, {"profile": {"test": False}}):
            with self.assertRaises(ValueError):
                read(json.dumps(dict(artifact, **change)).encode())
        with self.assertRaises(ValueError):
            read("\n".join([json.dumps(artifact)] * 2).encode())

    def test_guest_requires_an_actual_libtest_summary(self):
        line = b"test result: ok. 11 passed; 0 failed; 1 ignored; 0 measured; 0 filtered out; finished in 0.1s\r\n"
        self.assertEqual(RUNNER["test_counts"](line), {"passed": 11, "failed": 0, "ignored": 1, "measured": 0, "filtered": 0})
        self.assertIsNone(RUNNER["test_counts"](b""))
        self.assertIsNone(RUNNER["test_counts"](line + line))

    def test_snapshot_reader_uses_the_example_main_from_the_release_compiler(self):
        crate = r"D:\code\rust\crates\ifw-persistence"
        artifact = {"reason": "compiler-artifact", "manifest_path": crate + r"\Cargo.toml",
                    "profile": {"test": False, "opt_level": "3"}, "target": {
                        "name": "snapshot_rows", "kind": ["example"], "src_path": crate + r"\examples\snapshot_rows.rs"},
                    "executable": r"D:\build\release\examples\snapshot_rows.exe"}
        read = RUNNER["snapshot_executable"]
        self.assertEqual(read(json.dumps(artifact)), artifact["executable"])
        with self.assertRaises(ValueError):
            read(json.dumps(dict(artifact, profile={"test": True, "opt_level": "3"})))
        with self.assertRaises(ValueError):
            read(json.dumps(artifact) + "\n" + json.dumps(artifact))

"""Check the registry and compiler evidence used by the ordinary Windows GUI."""
import json
from pathlib import Path, PureWindowsPath
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gui import windows_build


class WindowsGuiCompilerTests(unittest.TestCase):
    def test_acquisition_home_is_separate_from_all_compilers(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            manifest = root / "Cargo.toml"
            manifest.with_name("Cargo.lock").write_text("package = []")
            lock = windows_build.source_profile.sha(manifest.with_name("Cargo.lock"))
            cache = root / "acquisition"
            directory = root / "r/registry/src/reviewed"
            with patch.dict(windows_build.vendor.GUI_LOCK_RECEIPTS, {lock: "receipt"}), \
                    patch.object(windows_build.vendor, "prepare", return_value=directory) as prepare:
                actual, env = windows_build.prepare(root, {"CARGO_HOME": str(cache)}, manifest)
            prepare.assert_called_once_with(root / "r", [cache / "registry"], False, selected={}, receipt_sha="receipt")
            self.assertEqual(actual, directory)
            self.assertEqual(env["CARGO_TARGET_DIR"], str(root / "t"))
            self.assertEqual(env["CARGO_NET_OFFLINE"], "true")
            self.assertIn(json.dumps(str(directory)), (Path(env["CARGO_HOME"]) / "config.toml").read_text())
            self.assertFalse((cache / "config.toml").exists())

    def test_windows_compiler_stream_binds_filtered_crate_application_and_features(self):
        project = PureWindowsPath("D:/work")
        directory = PureWindowsPath("C:/temp/r/registry/src/reviewed")
        executable = PureWindowsPath("C:/temp/t/release/native-gui-assessment.exe")
        rows = [
            {"reason": "compiler-artifact", "package_id": "registry+https://github.com/rust-lang/crates.io-index#base64@0.23.1",
             "manifest_path": str(directory / "base64-0.23.1/Cargo.toml"), "features": ["std"]},
            {"reason": "compiler-artifact", "package_id": "path+file:///D:/work/tools/rust-qa/gui#native-gui-assessment@0.0.0",
             "manifest_path": str(project / "tools/rust-qa/gui/Cargo.toml"), "features": [], "executable": str(executable),
             "target": {"src_path": str(project / "tools/rust-qa/gui/src/main.rs")}},
            {"reason": "compiler-artifact", "package_id": "path+file:///D:/work/tools/rust-qa/yaml#ifw-yaml-assessment@0.0.0",
             "manifest_path": str(project / "tools/rust-qa/yaml/Cargo.toml"), "features": [],
             "target": {"src_path": str(project / "tools/rust-qa/yaml/src/lib.rs"), "kind": ["lib"]}},
            {"reason": "build-finished", "success": True},
        ]
        graph = json.dumps({"packages": [{"name": "base64", "version": "0.23.1", "featureSets": [["std"]]},
                                         {"name": "native-gui-assessment", "version": "0.0.0", "featureSets": [[]]},
                                         {"name": "ifw-yaml-assessment", "version": "0.0.0", "featureSets": [[]]}]}).encode()
        with TemporaryDirectory() as temp:
            log = Path(temp) / "compiler.jsonl"

            def read():
                log.write_bytes(b"\n".join(json.dumps(row).encode() for row in rows))
                return windows_build.compiler_units(log, graph, project, directory, executable)

            self.assertEqual(read(), 3)
            with patch.dict(rows[0], manifest_path="D:/cache/registry/src/index/base64-0.23.1/Cargo.toml"), \
                    self.assertRaisesRegex(ValueError, "compiler source"):
                read()
            with patch.dict(rows[0], features=[]), self.assertRaisesRegex(ValueError, "qualified inputs"):
                read()
            with patch.dict(rows[1], executable="C:/other/native-gui-assessment.exe"), \
                    self.assertRaisesRegex(ValueError, "qualified inputs"):
                read()
            with patch.dict(rows[2]["target"], src_path=str(project / "tools/rust-qa/yaml/src/main.rs")), \
                    self.assertRaisesRegex(ValueError, "library entry"):
                read()

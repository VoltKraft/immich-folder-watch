"""Check the distinction between the native ARM64 edition, historic comparisons and x64 GDI."""
import json
from pathlib import Path, PureWindowsPath
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gui import windows_arm64, windows_build


class OrdinaryArm64Tests(unittest.TestCase):
    def test_requires_the_profile_archive_and_explicit_historical_comparison(self):
        root = Path("checkout")
        record = {"source": "1" * 40}
        with patch.object(windows_build.subprocess, "check_output", return_value=b""):
            self.assertFalse(windows_build.verify_arm64_inputs(root, record, root))
        with patch.object(windows_build.subprocess, "check_output", return_value=b"arm64 projection"):
            with self.assertRaisesRegex(ValueError, "requires the ordinary"):
                windows_build.verify_arm64_inputs(root, record, root)
        control = {**record, "rendererProfile": "comparison-wgpu"}
        with self.assertRaises(ValueError):
            windows_build.verify_arm64_inputs(root, control, root)
        self.assertFalse(windows_build.verify_arm64_inputs(root, control, root, comparison=True))
        with self.assertRaises(ValueError):
            windows_build.verify_arm64_inputs(root, {**control, "painter": {}}, root, comparison=True)
        files = windows_build.release_compiler_files({"tools/rust-qa/yaml/Cargo.toml": "hash"}, retained=True)
        self.assertEqual(files, ("compiler.jsonl", "registry-sources.json", "arm64-source.zip"))
        with patch.object(windows_arm64, "verify", return_value={"sourceArchiveSha256": "original"}) as replay:
            ordinary = {**record, "rendererProfile": windows_arm64.PROFILE, "windowLifetime": "retained",
                        "retained": {"sourceArchiveSha256": "original"}}
            self.assertTrue(windows_build.verify_arm64_inputs(root, ordinary, root))
            replay.assert_called_once_with(root, root / windows_arm64.ARCHIVE)
            for change in ({"retained": {}}, {"windowLifetime": "teardown"}, {"painter": {}}):
                with self.subTest(change=change), self.assertRaises(ValueError):
                    windows_build.verify_arm64_inputs(root, {**ordinary, **change}, root)

    def test_real_compiler_roots_for_winit_eframe_and_the_stock_wgpu_renderer(self):
        private = PureWindowsPath("D:/private")
        directory, project = private / "r/registry/src/reviewed", private / "project"
        executable = private / "t/release/native-gui-assessment.exe"
        gui = project / "tools/rust-qa/gui"
        packages = {"eframe": "0.37.0", "winit": "0.30.13", "egui-wgpu": "0.37.0", "native-gui-assessment": "0.0.0"}
        streams = []
        for name, version in packages.items():
            local = name != "egui-wgpu"
            package = gui / "artifacts/retained" / name if local else directory / (name + "-" + version)
            app = name == "native-gui-assessment"
            if app:
                package = gui
            package_id = ("path+file:///" + package.as_posix() if local
                          else "registry+https://github.com/rust-lang/crates.io-index") + f"#{name}@{version}"
            target = {"name": name.replace("-", "_"), "src_path": str(package / ("src/main.rs" if app else "src/lib.rs")),
                      "kind": ["bin" if app else "lib"]}
            streams.append({"reason": "compiler-artifact", "target": target, "manifest_path": str(package / "Cargo.toml"),
                            "executable": str(executable) if app else None, "features": [], "package_id": package_id})
        graph = json.dumps({"packages": [{"name": name, "version": v, "featureSets": [[]]} for name, v in packages.items()]})
        streams.append({"reason": "build-finished", "success": True})
        with TemporaryDirectory() as temp:
            log = Path(temp) / "compiler.jsonl"

            def read():
                log.write_text("\n".join(map(json.dumps, streams)))
                return windows_build.compiler_units(log, graph, project, directory, executable, retained=True)

            self.assertEqual(read(), 4)
            for index, wrong in ((0, directory / "eframe-0.37.0"), (1, directory / "winit-0.30.13"),
                                 (2, gui / "artifacts/gdi/egui-wgpu")):
                with self.subTest(index=index), patch.dict(streams[index], manifest_path=str(wrong / "Cargo.toml")), \
                        self.assertRaisesRegex(ValueError, "compiler source"):
                    read()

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
    def test_release_receipt_selects_required_evidence_from_the_checked_out_manifest(self):
        with TemporaryDirectory() as temporary:
            root = Path(temporary)
            gui = root / "tools/rust-qa/gui"
            manifest = gui / "Cargo.toml"
            gui.mkdir(parents=True)
            target = "aarch64-pc-windows-msvc"
            platform = """[target.'cfg(target_os = "windows")'.dependencies]"""
            manifest.write_text("[dependencies]\n" + platform)
            for p in windows_build.project_sources(root, "windows"):
                p.parent.mkdir(exist_ok=True, parents=True)
                p.touch()
            (root / "graph.json").write_text("synthetic graph")
            digest = windows_build.source_profile.sha
            lock = digest(gui / "Cargo.lock")
            graph = digest(root / "graph.json")
            policy = root / "rust/audit/gui-profile.json"
            policy.parent.mkdir()
            policy.write_text(json.dumps({"lockSha256": lock, "targetReportSha256": {target: graph}}))
            sources = windows_build.release_sources(root)
            receipt = dict(target=target, compilerSources=sources, graphSha256=graph, lockSha256=lock)
            # This fixture isolates the original source/registry receipt without an ARM64 projection.
            historical = patch.object(windows_build, "verify_arm64_inputs", return_value=False)
            self.addCleanup(historical.stop)
            historical.start()
            verify = windows_build.verify_release_sources
            self.assertEqual(windows_build.release_compiler_files(sources), ())
            verify(root, receipt, root, target, sources)

            manifest.write_text('[dependencies]\nifw-yaml-assessment = { path = "../yaml" }\n' + platform)
            yaml = gui.parent / "yaml"
            (yaml / "src").mkdir(parents=True)
            (yaml / "Cargo.toml").touch()
            (yaml / "src/lib.rs").touch()
            selected = windows_build.release_sources(root)
            with self.assertRaisesRegex(ValueError, "compiler inputs"):
                verify(root, receipt, root, target, selected)
            receipt["compilerSources"] = selected
            with self.assertRaisesRegex(ValueError, "compiler stream"):
                verify(root, receipt, root, target, selected)
            stream, registry = [root / name for name in windows_build.release_compiler_files(selected)]
            stream.write_text("original stream")
            registry.write_text("reviewed registry receipt")
            receipt.update(compilerStreamSha256=digest(stream), registryReceiptSha256=digest(registry),
                           compilerProject="C:/project", compilerDirectory="C:/root/r/registry/src/reviewed",
                           compilerExecutable="C:/root/t/release/native-gui-assessment.exe", compilerUnits=3)
            with patch.dict(windows_build.vendor.GUI_LOCK_RECEIPTS, {lock: digest(registry)}), \
                    patch.object(windows_build, "compiler_units", return_value=3) as replay:
                verify(root, receipt, root, target, selected)
                replay.assert_called_once()
                with self.assertRaisesRegex(ValueError, "unit count"):
                    verify(root, {**receipt, "compilerUnits": 2}, root, target, selected)
                registry.write_text("other registry receipt")
                with self.assertRaisesRegex(ValueError, "registry receipt"):
                    verify(root, {**receipt, "registryReceiptSha256": digest(registry)}, root, target, selected)

    def test_ordinary_x64_requires_its_painter_and_rejects_an_explicit_wgpu_control(self):
        root = Path("checkout")
        source = {"source": "1" * 40}
        with patch.object(windows_build.subprocess, "check_output", return_value=b"100644 blob source\n"):
            with self.assertRaisesRegex(ValueError, "requires the ordinary"):
                windows_build.verify_painter_inputs(root, source, root)
        with patch.object(windows_build.subprocess, "check_output", return_value=b""):
            self.assertIsNone(windows_build.verify_painter_inputs(root, source, root))
        control = {**source, "rendererProfile": "comparison-wgpu"}
        with self.assertRaisesRegex(ValueError, "control"):
            windows_build.verify_painter_inputs(root, control, root)
        self.assertIsNone(windows_build.verify_painter_inputs(root, control, root, comparison=True))
        with self.assertRaisesRegex(ValueError, "control"):
            windows_build.verify_painter_inputs(root, {**control, "painter": {}}, root, comparison=True)

    def test_x64_painter_compiler_requires_the_staged_library_and_correct_macro_target(self):
        private = PureWindowsPath("C:/private")
        project = private / "project"
        directory = private / "r/registry/src/reviewed"
        exe = private / "t/release/native-gui-assessment.exe"
        gui = project / "tools/rust-qa/gui"
        macro = gui / "artifacts/cpu/constify"
        units = [
            {"reason": "compiler-artifact", "package_id": "path+file:///C:/private/project/tools/rust-qa/gui#native-gui-assessment@0.0.0",
             "manifest_path": str(gui / "Cargo.toml"), "target": {"src_path": str(gui / "src/main.rs")},
             "features": [], "executable": str(exe)},
            {"reason": "compiler-artifact", "package_id": "path+file:///C:/private/project/tools/rust-qa/gui/artifacts/cpu/constify#0.0.1",
             "manifest_path": str(macro / "Cargo.toml"), "features": [],
             "target": {"name": "constify", "kind": ["proc-macro"], "src_path": str(macro / "src/lib.rs")}},
            {"reason": "build-finished", "success": True},
        ]
        with TemporaryDirectory() as tmp:
            stream = Path(tmp) / "compiler.jsonl"
            def verify():
                stream.write_text("\n".join(json.dumps(row) for row in units))
                return windows_build.compiler_units(stream, b'{"packages":[]}', project, directory, exe,
                                                    painter={"native-gui-assessment v0.0.0": [[]], "constify v0.0.1": [[]]})
            self.assertEqual(2, verify())
            with patch.dict(units[1]["target"], kind=["lib"]), self.assertRaisesRegex(ValueError, "painter compiler target"):
                verify()
            with patch.dict(units[1], manifest_path=str(directory / "constify-0.0.1/Cargo.toml")), self.assertRaisesRegex(ValueError, "compiler source"):
                verify()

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

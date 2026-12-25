"""Portable source, budget and resident-page classification checks for the Windows comparison."""
import ctypes as c
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile

import inputs
import measure
import residency
from scan_present import correlate

spec = importlib.util.spec_from_file_location("warm_builder", inputs.HERE / "build.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


class WarmTests(unittest.TestCase):
    def test_compiler_reports_the_actual_local_binary_and_entry_point(self):
        with tempfile.TemporaryDirectory() as tmp:
            gui, exe = Path(tmp) / "gui", Path(tmp) / "native-gui-assessment.exe"
            exe.write_bytes(b"test executable")
            target = {"kind": ["bin"], "crate_types": ["bin"], "name": "native-gui-assessment",
                      "src_path": str(gui / "src/main.rs")}
            unit = {"reason": "compiler-artifact", "manifest_path": str(gui / "Cargo.toml"),
                    "target": target, "executable": str(exe), "filenames": [str(exe)]}
            library = {**unit, "target": {**target, "kind": ["lib"]}, "executable": None, "filenames": []}
            expected = {"target": target["name"], "crateRoot": "src/main.rs", "output": exe.name, "sha256": builder.sha(exe)}
            self.assertEqual(builder.application_artifact([library, unit], gui, exe), expected)
            for units in ([library], [unit, unit], [{**unit, "filenames": []}], [{**unit, "filenames": [str(exe)] * 2}],
                          [{**unit, "executable": None}], [{**unit, "executable": str(gui / exe.name)}],
                          [{**unit, "manifest_path": str(exe.parent / "Cargo.toml")}],
                          [{**unit, "target": {**target, "src_path": str(gui / "src/lib.rs")}}],
                          [{**unit, "target": {**target, "name": "other-binary"}}]):
                with self.subTest(units=units), self.assertRaises(ValueError):
                    builder.application_artifact(units, gui, exe)

    def test_all_compiled_features_and_source_identities_must_match_the_retained_graph(self):
        registry = "registry+https://github.com/rust-lang/crates.io-index"
        with tempfile.TemporaryDirectory() as temp:
            gui = Path(temp) / "project/tools/rust-qa/gui"
            gui.mkdir(parents=True)
            (gui / "Cargo.lock").write_text(
                f'[[package]]\nname="windows"\nversion="0.62.2"\nsource="{registry}"\n'
                '[[package]]\nname="eframe"\nversion="0.37.0"\n', encoding="utf-8")
            eframe = gui / builder.eframe_source.PACKAGE
            local = {"reason": "compiler-artifact", "package_id": "path+" + eframe.as_uri() + "#0.37.0",
                     "manifest_path": str(eframe / "Cargo.toml"), "features": ["wgpu_no_default_features"]}
            win = {"reason": "compiler-artifact", "package_id": registry + "#windows@0.62.2", "features": ["std"]}
            finished = {"reason": "build-finished", "success": True}
            selected = [("windows", "0.62.2", ("std",)), ("eframe", "0.37.0", ("wgpu_no_default_features",))]
            self.assertEqual(builder.compiler_graph([local, win, win, finished], gui, selected),
                             {"units": 3, "featureSets": 2, "packages": 2})
            for changed in ([], [local, finished], [local, win], [local, win, finished, finished],
                            [finished, local, win],
                            [local, win, {**finished, "success": False}],
                            [local, {**win, "features": []}, finished],
                            [local, {**win, "package_id": "path+file:///unreviewed#windows@0.62.2"}, finished],
                            [local, {**win, "package_id": registry + "#windows@0.62.1"}, finished],
                            [{**local, "manifest_path": str(gui / "Cargo.toml")}, win, finished]):
                with self.subTest(changed=changed), self.assertRaises(ValueError):
                    builder.compiler_graph(changed, gui, selected)

    def test_timed_trial_requires_one_memory_usage_device_and_no_allocator_sampling(self):
        with tempfile.TemporaryDirectory() as temp:
            log = Path(temp) / "trial.log"
            device = ("GRAPHICS_DX12_WAIT generation=1 policy=Wait\nGRAPHICS_MEMORY generation=1 hint=MemoryUsage\nGRAPHICS_READY generation=1\n"
                      "GRAPHICS_SURFACE generation=1 desktop=WindowsDx12Cpu offered=[Mailbox, Fifo]\n"
                      "GRAPHICS_PRESENT generation=1 desktop=WindowsDx12Cpu mode=Mailbox latency=Some(1)\n")
            log.write_text(device)
            self.assertEqual(measure.measured_generation(log, "Mailbox")["memoryHint"], "MemoryUsage")
            deeper = device.replace("Some(1)", "Some(2)")
            log.write_text(deeper)
            self.assertEqual(measure.measured_generation(log, "Mailbox", frame_latency=2)["desiredMaximumFrameLatency"], 2)
            for invalid in (deeper.replace("policy=Wait", "policy=DontWait"), deeper.replace("policy=Wait", "policy=None"),
                            deeper.replace("GRAPHICS_DX12_WAIT", "IGNORED"), deeper + "GRAPHICS_DX12_WAIT generation=2 policy=Wait\n"):
                log.write_text(invalid)
                with self.assertRaisesRegex(ValueError, "waitable object"):
                    measure.measured_generation(log, "Mailbox", frame_latency=2)
            for invalid in (device.replace("MemoryUsage", "Performance"), device + "GRAPHICS_READY generation=2\n",
                            device + "WGPU_ALLOCATOR unavailable\n"):
                log.write_text(invalid)
                with self.assertRaisesRegex(ValueError, "single warm MemoryUsage"):
                    measure.measured_generation(log, "Mailbox")
            for invalid in (device.replace("[Mailbox, Fifo]", "[Fifo]"), device.replace("Some(1)", "Some(2)"),
                            device.replace("mode=Mailbox", "mode=Fifo")):
                log.write_text(invalid)
                with self.assertRaisesRegex(ValueError, "supported presentation mode"):
                    measure.measured_generation(log, "Mailbox")

    def test_only_owned_non_tearing_presents_on_the_same_work_clock_can_supply_the_comparison(self):
        requests = [dict(action="reopen" if i % 2 == 0 else "close", issuedQpc=20 + 10 * i, responseQpc=25 + 10 * i)
                    for i in range(15)]
        inventory = dict(passes=[dict(firstFileQpc=10, lastFileQpc=200)], eligibleResponses=requests)
        # Every close overlaps one 4 ms present for 3 ms. Reopens share no present call.
        rows = [f"DXGI 42 7 0 0 {32 + 20 * i} {36 + 20 * i}" for i in range(7)]
        trace = "\n".join(["READY", "QPC 42 1000", *rows, "COMPLETE"])

        def read(text, mode="Mailbox"):
            return correlate(text, 42, 1000, [8, 205], inventory, mode)

        result = read(trace)
        self.assertEqual((result["successfulPresents"], result["presentP95Ms"]), (7, 4))
        self.assertEqual(result["actions"]["close"], dict(requests=7, requestsIntersectingPresent=7, longestPresentOverlapP95Ms=3))
        self.assertEqual(result["actions"]["reopen"]["requestsIntersectingPresent"], 0)
        self.assertEqual(read(trace.replace("42 7 0 0", "42 7 1 0"), "Fifo")["syncInterval"], 1)
        for invalid in (trace.replace("QPC 42", "QPC 7"), trace.replace("QPC 42 1000", "QPC 42 2000"),
                        trace.replace("DXGI 42", "DXGI 7"), trace.replace("42 7 0 0", "42 7 1 0"),
                        trace.replace("42 7 0 0", "42 7 0 512"), trace.replace("42 7 0 0", "42 7 0 1"),
                        trace.replace("32 36", "4 36"), trace.replace("COMPLETE", "TRACE_ERROR"),
                        "\n".join(["READY", "QPC 42 1000", *rows[:3], "COMPLETE"])):
            with self.assertRaises(ValueError):
                read(invalid)

    def test_selects_only_the_reviewed_manifest_pair_for_each_canonical_lock(self):
        source = builder.eframe_source
        base = json.loads(source.PINS.read_bytes())
        self.assertIs(source.retained_pins(base, base["canonicalLockSha256"], base["canonicalManifestSha256"]), base)
        builds = builder.language_profile()["builds"]
        locks = [build["retained"]["canonicalLockSha256"] for build in builds]
        self.assertIn("bdda6dc843f34b90bbe9efd99c84e994fd293a5d6ad88c52f6c70ceb8ea97679", locks)
        self.assertIn(builder.sha(builder.GUI / "Cargo.lock"), locks)
        for build in builds:
            language = build["retained"]
            self.assertEqual(source.retained_pins(base, language["canonicalLockSha256"], language["canonicalManifestSha256"]),
                             {**base, **language})
        with self.assertRaisesRegex(ValueError, "Unreviewed canonical GUI lock"):
            source.retained_pins(base, "0" * 64, base["canonicalManifestSha256"])
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            (project / "Cargo.lock").write_bytes((builder.GUI / "Cargo.lock").read_bytes())
            (project / "Cargo.toml").write_text("[package]\nname='unexpected'\n")
            with self.assertRaisesRegex(ValueError, "Changed source input"):
                builder.input_receipt(project)
            (project / "Cargo.toml").write_bytes((builder.GUI / "Cargo.toml").read_bytes())
            (project / "src").mkdir()
            (project / "src/main.rs").write_text("fn main() {}\n")
            with self.assertRaisesRegex(ValueError, "Unreviewed canonical main.rs"):
                builder.input_receipt(project)

    def test_formatter_reads_the_product_module_from_the_selected_checkout(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            gui = root / "tools/rust-qa/gui"
            (gui / "src").mkdir(parents=True)
            wrapper = gui / "src/linux_legacy.rs"
            wrapper.write_bytes(b"fn historical_standalone_module() {}\n")
            self.assertEqual(builder.formatter_sources(gui), {})
            relative = "rust/apps/immich-folder-watch/src/linux_legacy.rs"
            wrapper.write_text(f'#[path = "../../../../{relative}"]\nmod endpoint;\n', encoding="utf-8")
            with self.assertRaises(FileNotFoundError):
                builder.formatter_sources(gui)
            endpoint = root / relative
            endpoint.parent.mkdir(parents=True)
            endpoint.write_bytes(b"// private fixture\r\n")
            self.assertEqual(builder.formatter_sources(gui), {relative: endpoint.read_bytes()})

    def test_staging_preserves_the_shared_inputs(self):
        if not (builder.GUI / "artifacts/text/egui").is_dir():
            self.skipTest("requires the reconstructed canonical GUI inputs")
        with tempfile.TemporaryDirectory() as temp:
            gui = builder.stage(Path(temp) / "stage")
            relative = "rust/apps/immich-folder-watch/src/linux_legacy.rs"
            self.assertEqual(builder.formatter_sources(gui), {relative: (builder.ROOT / relative).read_bytes()})
            builder.eframe_source.verify_lock(gui, builder.eframe_source.pins_for(builder.GUI))
            env = dict(os.environ, PATH=str(builder.ROOT / "artifacts/rust/toolchain/bin") + os.pathsep + os.environ["PATH"],
                       CARGO_HOME=str(Path(temp) / "empty-cargo-home"), CARGO_TARGET_DIR=str(Path(temp) / "target"))
            for target in builder.TARGETS:
                with self.subTest(target=target):
                    ordinary = builder.canonical_feature_rows(gui, target, env)
                    self.assertEqual(ordinary, builder.feature_rows(gui / "Cargo.toml", target, env))
                    self.assertFalse(any(name.startswith("zbus-lockstep") for name, _, _ in ordinary))
            for name in ("src/windows_worker.rs", "src/windows_control_input.rs", "src/windows_tray.rs",
                         "src/windows_tray_state.rs", "src/windows_tray_shell.rs", "src/windows_tray_menu.rs",
                         "src/fonts.rs", "src/linux.rs", "src/tray-icon.argb"):
                self.assertEqual(builder.sha(builder.GUI / name), builder.sha(gui / name))
            self.assertEqual(builder.sha(gui / "src/loop_wake.rs"), builder.sha(builder.HERE / "loop_wake.rs"))
            self.assertEqual(builder.sha(gui / "src/windows_present.rs"), builder.sha(builder.HERE / "windows_present.rs"))
            retained = (gui / "src/main.rs").read_text(encoding="utf-8")
            self.assertIn("struct Wake {\n    context: egui::Context,", retained)
            self.assertIn("Some(Wake {\n            context: creation.egui_ctx.clone(),", retained)
            files, frozen = builder.comparison_inputs(builder.GUI)
            canonical = files["main.rs"].decode("utf-8")
            drop = canonical.split("impl Drop for Window {", 1)[1].split("impl eframe::App", 1)[0]
            self.assertIn("impl Drop for Window {" + drop, retained)
            receipt = builder.input_receipt(builder.GUI)
            for name, digest in receipt["canonicalInputs"].items():
                self.assertEqual(hashlib.sha256(files[name]).hexdigest(), digest)
                self.assertNotEqual(builder.sha(gui / "src" / name), digest)
            if frozen is not None:
                self.assertEqual(receipt["comparisonProjection"]["revision"], frozen["revision"])
                self.assertEqual(receipt["comparisonProjection"]["ordinary"],
                                 {n: builder.sha(builder.GUI / "src" / n) for n in frozen["current"]})
                self.assertEqual(builder.sha(gui / "src/main.rs"),
                                 builder.language_profile()["editors"][frozen["editor"]]["frameReadyMain"][0])
                frame = json.loads((builder.QA / "windows-frame-cost/frame-ready-pins.json").read_bytes())
                self.assertEqual(builder.sha(gui / "src/native_window.rs"), frame["files"]["src/native_window.rs"][0])

    def test_reviewed_close_handler_cannot_be_paired_with_another_native_window(self):
        frozen = builder.language_profile()["frozenWindowInputs"]
        if not any(row["main.rs"] == builder.sha(builder.GUI / "src/main.rs") for row in frozen["ordinary"]):
            self.skipTest("requires the ordinary shared close-handler source")
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            (project / "src").mkdir()
            for name in ("Cargo.toml", "Cargo.lock", "src/main.rs", "src/graphics.rs"):
                (project / name).write_bytes((builder.GUI / name).read_bytes())
            blob = frozen["revision"] + ":tools/rust-qa/gui/src/native_window.rs"
            (project / "src/native_window.rs").write_bytes(subprocess.check_output(["git", "cat-file", "blob", blob], cwd=builder.ROOT))
            with self.assertRaisesRegex(ValueError, "Unreviewed combination"):
                builder.comparison_inputs(project)
            for rev in ("5228e8c84bcdad8decfea96cb9aa64a88f897b8e", "c15b0aa71dc9c8cd1342b45e114367550d17c7cb"):
                for name in builder.ORIGINALS:
                    blob = rev + ":tools/rust-qa/gui/src/" + name
                    (project / "src" / name).write_bytes(subprocess.check_output(["git", "cat-file", "blob", blob], cwd=builder.ROOT))
                receipt = builder.input_receipt(project)["comparisonProjection"]
                self.assertEqual(receipt["ordinary"], {n: builder.sha(project / "src" / n) for n in builder.ORIGINALS})
                self.assertEqual(receipt["comparison"]["graphics.rs"], builder.ORIGINALS["graphics.rs"])
            blob = frozen["revision"] + ":tools/rust-qa/gui/src/graphics.rs"
            (project / "src/graphics.rs").write_bytes(subprocess.check_output(["git", "cat-file", "blob", blob], cwd=builder.ROOT))
            with self.assertRaisesRegex(ValueError, "Unreviewed combination"):
                builder.comparison_inputs(project)

    def test_retained_source_archive_replays_identically_and_preserves_original_notices(self):
        if not (builder.GUI / "artifacts/text/egui").is_dir():
            self.skipTest("requires the reconstructed canonical GUI inputs")
        source = builder.eframe_source
        pins = source.pins_for(builder.GUI)
        winit = json.loads(source.WINIT_PINS.read_bytes())
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            archives = []
            for name in ("first", "second"):
                gui = builder.stage(root / name / "project")
                archive = root / name / "eframe-source.zip"
                receipt = source.source_bundle(gui, archive)
                self.assertEqual(receipt, {"pins": pins, "winitPins": winit, "archive": archive.name,
                                           "archiveSha256": builder.sha(archive)})
                archives.append(archive)
            self.assertEqual(archives[0].read_bytes(), archives[1].read_bytes())
            expected = {source.PATCH.name: source.PATCH,
                        source.APPLICATION_PATCH.name: source.APPLICATION_PATCH, "winit-pins.json": source.WINIT_PINS,
                        source.WINIT_PATCH.name: source.WINIT_PATCH, "notices/winit/LICENSE": gui / source.WINIT_PACKAGE / "LICENSE"}
            for family, folder in (("canonical", builder.GUI), ("retained", gui)):
                for filename in ("Cargo.lock", "Cargo.toml"):
                    expected[family + "/" + filename] = folder / filename
            for filename, evidence in pins["notices"].items():
                expected["notices/" + filename] = builder.ROOT / evidence["path"]
            if (gui.parent / "yaml/Cargo.toml").is_file():
                sibling = gui.parent / "yaml"
                for p in [sibling / "Cargo.toml", sibling / "Cargo.lock", *sorted((sibling / "src").rglob("*.rs"))]:
                    expected["yaml/" + p.relative_to(sibling).as_posix()] = p
            packages = {review["crate"] + ".crate": review["archiveSha256"] for review in (pins, winit)}
            with ZipFile(archives[0]) as bundle:
                self.assertEqual(bundle.namelist(), sorted(["pins.json", *packages, *expected]))
                self.assertEqual(json.loads(bundle.read("pins.json")), pins)
                for package, digest in packages.items():
                    self.assertEqual(hashlib.sha256(bundle.read(package)).hexdigest(), digest)
                for member, original in expected.items():
                    self.assertEqual(bundle.read(member), original.read_bytes(), member)
            window_state = gui / source.WINIT_PACKAGE / "src/platform_impl/windows/window_state.rs"
            reviewed = window_state.read_bytes()
            window_state.write_bytes(reviewed + b"// Unreviewed native source change\n")
            with self.assertRaisesRegex(ValueError, "winit source changed during compilation"):
                source.source_bundle(gui, root / "wrong.zip")
            window_state.write_bytes(reviewed)
            changed_notice = root / "changed-notice"
            changed_notice.write_text("Changed license text", encoding="utf-8")
            pins["notices"]["eframe/LICENSE-MIT"]["path"] = str(changed_notice)
            changed_pins = root / "pins.json"
            changed_pins.write_text(json.dumps(pins), encoding="utf-8")
            with patch.object(source, "PINS", changed_pins), self.assertRaisesRegex(ValueError, "Changed source input"):
                source.source_bundle(gui, root / "wrong.zip")
            (gui / source.PACKAGE / "src/lib.rs").write_bytes(b"")
            with self.assertRaisesRegex(ValueError, "changed during compilation"):
                source.source_bundle(gui, root / "wrong.zip")
            self.assertFalse((root / "wrong.zip").exists())
            lock = gui / "Cargo.lock"
            lock.write_bytes(lock.read_bytes().replace(b'version = 4\n', b'version = 3\n', 1))
            pins["retainedLockSha256"] = builder.sha(lock)
            with self.assertRaisesRegex(ValueError, "registry identity"):
                source.verify_lock(gui, pins)

    def test_reconstruction_rejects_changed_archive_patch_or_unreviewed_source_digest(self):
        source = builder.eframe_source
        pins = json.loads(source.PINS.read_bytes())
        try:
            archive = source.original_archive(pins)
        except FileNotFoundError:
            self.skipTest("requires the original native GUI crate cache")
        patch = source.PATCH.read_bytes()
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "eframe"
            for inputs in ((archive + b"changed", patch), (archive, patch + b"changed")):
                with self.assertRaisesRegex(ValueError, "archive or retained source patch"):
                    source.reconstruct(dest, pins, *inputs)
                self.assertFalse(dest.exists())
            pins["modified"].pop("src/epi.rs")
            with self.assertRaisesRegex(ValueError, "Unexpected modified eframe compiler sources"):
                source.reconstruct(dest, pins, archive, patch)

    def test_reconstructed_winit_policy_uses_real_flag_definitions_and_updates_its_cache(self):
        source = builder.eframe_source
        pins = json.loads(source.WINIT_PINS.read_bytes())
        try:
            archive = source.original_archive(pins)
        except FileNotFoundError:
            self.skipTest("requires the original native GUI crate cache")
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            winit = work / "winit"
            source.reconstruct(winit, pins, archive, source.WINIT_PATCH.read_bytes())
            code = (winit / "src/platform_impl/windows/window_state.rs").read_text(encoding="utf-8")
            self.assertEqual(builder.sha(winit / pins["licenseFile"]), pins["licenseSha256"])
            # Compile the real flags, style mapping and state changes against a recording User32 stand-in.
            start = code.rindex("bitflags!", 0, code.index("pub struct WindowFlags"))
            flags = code[start:code.index("\n}", start) + 2]

            def method(signature):
                begin = code.index(signature)
                return code[begin:code.index("\n    }\n", begin) + 6]

            state = method("    pub fn set_window_flags<F>")
            command = method("    fn retained_visibility(")
            styles = method("    pub fn to_window_styles(")
            src = work / "src"
            src.mkdir()
            (src / "winit_policy.rs").write_text(
                f"{flags}\nimpl WindowState {{\n{state}\n}}\nimpl WindowFlags {{\n{command}\n{styles}\n}}\n", encoding="utf-8")
            (src / "lib.rs").write_bytes((inputs.HERE / "visibility_controls.rs").read_bytes())
            packages = tomllib.loads((builder.GUI / "Cargo.lock").read_text(encoding="utf-8"))["package"]
            native_winit, = [p for p in packages if p["name"] == "winit" and p["version"] == "0.30.13"]
            def winit_version(name):
                dependency, = [dep for dep in native_winit["dependencies"] if dep.startswith(name + " ")]
                return dependency.split()[1]

            (work / "Cargo.toml").write_text(
                '[package]\nname="retained-visibility-controls"\nversion="0.0.0"\nedition="2024"\n'
                f'[workspace]\n[dependencies]\nbitflags="={winit_version("bitflags")}"\n'
                f'[dependencies.windows-sys]\nversion="={winit_version("windows-sys")}"\n'
                'features=["Win32_UI_WindowsAndMessaging"]\n', encoding="utf-8")
            toolchain = builder.ROOT / "artifacts/rust/toolchain/bin"
            cargo = str(toolchain / ("cargo.exe" if os.name == "nt" else "cargo"))
            from gui.startup import vendor
            home = work / "cargo-home"
            home.mkdir()
            registry = builder.ROOT / "artifacts/rust/assessment-cache/registry"
            vendor.configure_cargo_home(home, vendor.compiler_directory(registry))
            env = dict(os.environ, PATH=str(toolchain) + os.pathsep + os.environ["PATH"],
                       CARGO_HOME=str(home), CARGO_TARGET_DIR=str(work / "target"))
            subprocess.run([cargo, "generate-lockfile", "--offline"], cwd=work, env=env, check=True)
            selected = tomllib.loads((work / "Cargo.lock").read_text(encoding="utf-8"))["package"]
            registry = {(p["name"], p["version"]): (p["source"], p["checksum"]) for p in packages if "source" in p}
            for dep in selected:
                if dep["name"] != "retained-visibility-controls":
                    self.assertEqual((dep["source"], dep["checksum"]), registry[dep["name"], dep["version"]])
            subprocess.run([cargo, "test", "--lib", "--frozen", "--quiet"], cwd=work, env=env, check=True)

    def test_compiler_receipt_requires_the_staged_library_sources_features_and_outputs(self):
        source = builder.eframe_source
        with tempfile.TemporaryDirectory() as temp:
            gui = Path(temp) / "gui"
            build = Path(temp) / "build"
            build.mkdir()
            finished = {"reason": "build-finished", "success": True}
            for package, features in ((source.PACKAGE, ["accesskit", "clipboard", "wgpu_no_default_features"]),
                                      (source.WINIT_PACKAGE, ["rwh_06"])):
                rlib = build / ("lib" + package.name + ".rlib")
                rlib.write_bytes(b"compiler test fixture")
                unit = {"reason": "compiler-artifact", "manifest_path": str(gui / package / "Cargo.toml"),
                        "target": {"name": package.name, "kind": ["lib"], "src_path": str(gui / package / "src/lib.rs")},
                        "features": features, "filenames": [str(rlib)]}
                result = builder.compiled_library([unit, finished], gui, build, package, features)
                self.assertEqual(result["outputs"], {rlib.name: builder.sha(rlib)})
                for messages in ([finished], [unit, unit, finished], [unit, dict(finished, success=False)],
                                 [dict(unit, manifest_path=str(gui / "Cargo.toml")), finished],
                                 [dict(unit, target=dict(unit["target"], kind=["custom-build"])), finished],
                                 [dict(unit, target=dict(unit["target"], src_path=str(gui / "registry/src/lib.rs"))), finished],
                                 [dict(unit, features=[*features, "unexpected"]), finished],
                                 [dict(unit, filenames=[str(rlib), str(rlib)]), finished],
                                 [dict(unit, filenames=[str(build / "libother.rlib")]), finished],
                                 [dict(unit, filenames=[str(gui / "elsewhere.rlib")]), finished]):
                    with self.assertRaises(ValueError):
                        builder.compiled_library(messages, gui, build, package, features)

    def test_resident_pages_are_counted_once_with_image_ownership(self):
        api = Mock()
        def working(proc, blocks, size):
            blocks[0:5] = (4, 1 << 12, 2 << 12, 3 << 12 | 0x100, 4 << 12)
            return True
        def region(proc, address, output, size):
            result = output._obj
            result.base = (address // 4096) * 4096
            result.size, result.state = 4096, 0x1000
            result.kind = {4096: 0x20000, 8192: 0x20000, 12288: 0x1000000, 16384: 0x40000}[address]
            result.allocation = result.base
            return c.sizeof(residency.Region)
        def mapped(proc, address, buffer, size):
            buffer.value = r"\Device\HarddiskVolume3\Windows\System32\d3d10warp.dll"
            return len(buffer.value)
        handlers = {"GetSystemInfo": lambda data: data.__setitem__(1, 4096), "K32QueryWorkingSet": working,
                    "VirtualQueryEx": region, "K32GetMappedFileNameW": mapped}
        with patch("native.bind", side_effect=lambda lib, name, *_: handlers[name]):
            found = residency.sample(api, 123)
        self.assertEqual(found["regionBytes"], {"private": 8192, "image": 4096, "mapped": 4096})
        self.assertEqual(found["imageBytes"], {"d3d10warp.dll": 4096})
        self.assertEqual(found["residentBytes"], 16384)
        self.assertEqual(found["shareableBytes"], 4096)

    def test_old_host_or_changed_budget_cannot_supply_limits(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            where = root / "artifacts/rust/windows-performance/native-x86_64-pc-windows-msvc"
            where.mkdir(parents=True)
            env = {"COMPUTERNAME": "fixture", "ImageVersion": "test"}
            trials = [{"metrics": {"idle_close_p95_ms": 4}}] * 3
            baseline = {"target": inputs.TARGETS[0], "candidateRevision": "rev", "guiBinarySha256": "cold",
                        "guiReceiptSha256": "receipt", "referenceRevision": measure.REFERENCE,
                        "referenceSourceSha256": measure.REFERENCE_SOURCE_SHA256}
            meta = {"run": "1234", "attempt": "1", "revision": "rev", "baseline": "cold", "baselineReceipt": "receipt"}
            (where / "inputs.json").write_text(json.dumps(baseline))
            fixed = {"sourceInputsSha256": inputs.sha(where / "inputs.json"), "reference": {"idle_close_p95_ms": 4},
                     "maximums": {"idle_close_p95_ms": 14.0}}
            budget = where / "reference-budget.json"
            budget.write_text(json.dumps(fixed))
            host = {"host": {"run": "1234", "attempt": "1", "computerIdSha256": hashlib.sha256(b"fixture").hexdigest(),
                             "runnerImage": "test"}, "budgetSha256": inputs.sha(budget), "trials": {"wpf": trials}}
            (where / "result.json").write_text(json.dumps(host))
            with patch.object(measure, "ROOT", root), patch.dict(os.environ, env):
                self.assertEqual(measure.reference(inputs.TARGETS[0], meta)[1], fixed)
                with self.assertRaisesRegex(ValueError, "matching frozen WPF"):
                    measure.reference(inputs.TARGETS[0], {**meta, "attempt": "2"})
                fixed["maximums"]["idle_close_p95_ms"] = 150
                budget.write_text(json.dumps(fixed))
                with self.assertRaisesRegex(ValueError, "matching frozen WPF"):
                    measure.reference(inputs.TARGETS[0], meta)

    def test_fifo_can_report_a_full_over_budget_control_but_cannot_pair_different_or_missing_work(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "mailbox.json"
            values = {key: {"candidate": 22.0, "maximum": 14.0, "passed": False} for key in measure.METRICS}
            common = dict(target=inputs.TARGETS[0], run="test", attempt="1", revision="rev", binary="bin",
                          buildReceipt="build", referenceBudgetSha256="budget", observerInputs={}, trials=[{}] * 3,
                          inputs={"workload": {"files": 100000}}, comparison=values)
            fifo = dict(common, presentMode="Fifo", diagnosticControl=True)
            mailbox = dict(common, presentMode="Mailbox", diagnosticControl=False)
            path.write_text(json.dumps(mailbox))
            self.assertEqual(measure.paired_scan(path, fifo)["metrics"]["Fifo"]["scan_close_p95_ms"], values["scan_close_p95_ms"])
            with self.assertRaisesRegex(ValueError, "different inputs"):
                measure.paired_scan(path, dict(fifo, binary="different"))
            with self.assertRaisesRegex(ValueError, "eleven measured"):
                measure.paired_scan(path, dict(fifo, comparison={**values, "startup_ms": {"passed": None}}))
            with self.assertRaisesRegex(ValueError, "different WPF"):
                measure.paired_scan(path, dict(fifo, comparison={**values, "scan_close_p95_ms": {**values["scan_close_p95_ms"], "maximum": 20}}))


if __name__ == "__main__":
    unittest.main()

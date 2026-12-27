"""Verify the staged ordinary x64 application and its separately qualified native libraries."""
from io import BytesIO
import json
from pathlib import Path, PureWindowsPath
import shutil
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

from compiler_inputs import verify_gui_units
import windows_retained


class OrdinaryRetainedTests(unittest.TestCase):
    def test_replay_requires_actual_projected_sources_and_keeps_the_windows_argument_parser(self):
        root = windows_retained.QA.parents[1]
        with TemporaryDirectory() as t:
            gui = Path(t)
            (gui / "src").mkdir()
            for name in windows_retained.APP_FILES[:-1]:
                shutil.copyfile(windows_retained.HERE / "src" / name, gui / "src" / name)
            windows_retained.apply_window(gui)
            projected = {n: (gui / "src" / n).read_bytes() for n in windows_retained.APP_FILES}
            original = (windows_retained.HERE / "src/main.rs").read_bytes()
            suffix = original[original.index(b"fn windows_background_launch"):]

            self.assertTrue(projected["main.rs"].endswith(suffix))
            members = {"compiled/src/" + n: data for n, data in projected.items()}
            members.update({"window/" + n: (windows_retained.INPUT / n).read_bytes() for n in ("loop_wake.rs", "window.patch")})
            for source, replacement in ((None, None), ("compiled/src/main.rs", original), ("window/window.patch", b"")):
                with self.subTest(source=source):
                    data = BytesIO()
                    with ZipFile(data, "w") as archive:
                        for name, contents in members.items():
                            archive.writestr(name, replacement if source == name else contents)
                    with ZipFile(data) as archive:
                        if source is None:
                            windows_retained.verify_app(archive, root)
                        else:
                            with self.assertRaisesRegex(ValueError, "lifetime|differs"):
                                windows_retained.verify_app(archive, root)

    def test_winit_build_script_cannot_replace_the_linked_library(self):
        project = PureWindowsPath(r"C:\project")
        editor = project / "tools/rust-qa/gui"
        local = "tools/rust-qa/gui/artifacts/retained/winit"
        executable = project / "target/release/native-gui-assessment.exe"

        def artifact(name, version, crate, kind, folder, entry, binary=None):
            return dict(reason="compiler-artifact", package_id=f"path+file:///{folder.as_posix()}#{name}@{version}",
                        manifest_path=str(folder / "Cargo.toml"), features=[], executable=str(binary) if binary else None,
                        target=dict(name=crate, kind=[kind], src_path=str(folder / entry)))

        app = artifact("native-gui-assessment", "0.0.0", "native-gui-assessment", "bin", editor, "src/main.rs", executable)
        custom = artifact("winit", "0.30.13", "build-script-build", "custom-build", project / local, "build.rs")
        library = artifact("winit", "0.30.13", "winit", "lib", project / local, "src/lib.rs")
        with TemporaryDirectory() as t:
            log = Path(t) / "compiler.jsonl"
            def verify(rows):
                log.write_text("".join(json.dumps(r) + "\n" for r in [*rows, dict(reason="build-finished", success=True)]))
                return verify_gui_units(log, {"native-gui-assessment v0.0.0": [[]], "winit v0.30.13": [[]]},
                                        project=project, executable=executable, extra_local={"winit": local})
            self.assertEqual(verify([custom, library, app]), 3)
            with self.assertRaisesRegex(ValueError, "qualified inputs"):
                verify([custom, app])
            wrong_target = {**custom, "target": {**custom["target"], "src_path": str(project / local / "src/lib.rs")}}
            with self.assertRaisesRegex(ValueError, "compiler target"):
                verify([wrong_target, library, app])


if __name__ == "__main__":
    unittest.main()

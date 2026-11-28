"""Require both original crate roots and their actual release executables in the Cargo stream."""
import io
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_linux import verify_programs


class NativePrograms(unittest.TestCase):
    def test_release_images_must_come_from_each_selected_crate(self):
        target = "aarch64-unknown-linux-gnu"
        rows = []
        for name, directory in (("ifw-combined-assessment", "combined-profile"), ("native-gui-assessment", "gui")):
            root = "/project/tools/rust-qa/" + directory
            image = f"/build/{target}/release/{name}"
            rows.append(dict(reason="compiler-artifact", target=dict(kind=["bin"], name=name, src_path=root + "/src/main.rs"),
                             manifest_path=root + "/Cargo.toml", executable=image, filenames=[image], profile={"test": False}))

        def read(items):
            return verify_programs(io.StringIO("\n".join(map(json.dumps, items))), target)

        self.assertEqual(set(read(rows)), {"native-gui-assessment", "ifw-combined-assessment"})
        for changed in (rows[:1], rows + rows[:1], [rows[0], dict(rows[1], manifest_path=rows[0]["manifest_path"])],
                        [rows[0], dict(rows[1], executable=rows[0]["executable"])],
                        [rows[0], dict(rows[1], profile={"test": True})]):
            with self.assertRaises(ValueError):
                read(changed)

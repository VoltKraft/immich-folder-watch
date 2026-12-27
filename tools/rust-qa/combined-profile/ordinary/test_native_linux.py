"""Require both original crate roots and their actual release executables in the Cargo stream."""
import hashlib
import io
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_linux import archive_project, verify_programs


class NativePrograms(unittest.TestCase):
    def test_archived_project_preserves_the_selected_source_and_lock(self):
        with TemporaryDirectory() as directory:
            project = Path(directory) / "project"
            output = Path(directory) / "output"
            combined = project / "tools/rust-qa/combined-profile"
            combined.mkdir(parents=True)
            source = combined / "Cargo.toml"
            lock = combined / "Cargo.lock"
            source.write_bytes(b"original manifest")
            lock.write_bytes(b"original lock")
            hashes = {source.relative_to(project).as_posix(): hashlib.sha256(source.read_bytes()).hexdigest()}
            lock_hash = hashlib.sha256(lock.read_bytes()).hexdigest()
            archive_project(output, project, hashes, lock_hash)
            with ZipFile(output / "project-sources.zip") as archive:
                for member in (source, lock):
                    self.assertEqual(archive.read(member.relative_to(project).as_posix()), member.read_bytes())
            for changed in (source, lock):
                original = changed.read_bytes()
                changed.write_bytes(b"altered")
                with self.assertRaisesRegex(ValueError, "Changed staged source"):
                    archive_project(output, project, hashes, lock_hash)
                changed.write_bytes(original)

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

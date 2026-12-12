import hashlib
import json
import os
from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch
import zipfile


PACKAGE = Path(__file__).resolve().parents[1] / "rust-qa/prototype/package.py"
package = runpy.run_path(str(PACKAGE))
write_windows_zip = package["write_windows_zip"]


class PrototypePackageTests(unittest.TestCase):
    def test_linux_programs_must_match_the_selected_architecture(self):
        for platform, machine in [("linux-x64", 62), ("linux-arm64", 183)]:
            with self.subTest(platform=platform):
                header = b"\x7fELF\x02\x01\x01" + bytes(11) + machine.to_bytes(2, "little")
                self.assertTrue(package["linux_image"](header, platform))
                self.assertFalse(package["linux_image"](header[:19], platform))
                self.assertFalse(package["linux_image"](header.replace(b"ELF", b"PE "), platform))
                other = "linux-x64" if platform.endswith("arm64") else "linux-arm64"
                self.assertFalse(package["linux_image"](header, other))

    def test_windows_arm64_does_not_accept_an_x64_compiler_receipt(self):
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            archive = folder / "compiler.zip"
            image = b"native test image"
            revision = "f" * 40
            receipt = dict(revision=revision, target="x86_64-pc-windows-msvc", sha256=hashlib.sha256(image).hexdigest())
            with zipfile.ZipFile(archive, "w") as bundle:
                bundle.writestr("worker.exe", image)
                bundle.writestr("build.json", json.dumps(receipt))
            with self.assertRaisesRegex(ValueError, "Compiler receipt"):
                package["windows_image"](folder, archive, "worker.exe", "build.json", "sha256", "aarch64-pc-windows-msvc")
            self.assertFalse((folder / "worker.exe").exists())

    def test_windows_launcher_must_match_the_worker_and_tracked_source(self):
        source = b"launcher source"
        image = b"compiler output"
        name = package["WINDOWS_LAUNCHER"]
        revision = "f" * 40
        receipt = dict(revision=revision, target="x86_64-pc-windows-msvc",
                       sha256=hashlib.sha256(image).hexdigest(),
                       sourceSha256=hashlib.sha256(source).hexdigest())
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            for case in ("historical", "current", "missing", "other revision", "other source", "other image"):
                with self.subTest(case=case):
                    stage = root / case
                    stage.mkdir()
                    archive = root / "worker.zip"
                    manifest = dict(receipt)
                    if case == "other revision":
                        manifest["revision"] = "0" * 40
                    if case == "other source":
                        manifest["sourceSha256"] = "0" * 64
                    with zipfile.ZipFile(archive, "w") as bundle:
                        if case not in ("historical", "missing"):
                            bundle.writestr(name, image if case != "other image" else b"different")
                            bundle.writestr("launcher-compiler.json", json.dumps(manifest))
                    tree = "" if case == "historical" else package["WINDOWS_LAUNCHER_SOURCE"]
                    with patch("subprocess.check_output", side_effect=[tree, source]):
                        if case in ("current", "historical"):
                            package["add_windows_launcher"](stage, archive, revision)
                            self.assertEqual((stage / name).exists(), case == "current")
                        else:
                            with self.assertRaises(ValueError):
                                package["add_windows_launcher"](stage, archive, revision)

    def test_windows_zip_is_independent_of_staging_metadata_and_file_order(self):
        contents = {"worker.exe": b"worker", "README.md": b"guide\r\n"}
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            archives = []
            for batch, mode in enumerate((0o600, 0o644)):
                stage = root / str(batch) / "immich-folder-watch-windows-x64"
                stage.mkdir(parents=True)
                for name in sorted(contents, reverse=bool(batch)):
                    p = stage / name
                    p.write_bytes(contents[name])
                    p.chmod(mode)
                    stamp = 1_600_000_000 + batch * 86_400
                    os.utime(p, (stamp, stamp))
                archive = stage.parent / "prototype.zip"
                write_windows_zip(stage, archive)
                with zipfile.ZipFile(archive) as z:
                    self.assertEqual(z.namelist(), [f"{stage.name}/{name}" for name in sorted(contents)])
                    self.assertEqual({name: z.read(f"{stage.name}/{name}") for name in contents}, contents)
                archives.append(archive.read_bytes())
            self.assertEqual(archives[0], archives[1])

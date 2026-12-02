import os
from pathlib import Path
import runpy
import tempfile
import unittest
import zipfile


PACKAGE = Path(__file__).resolve().parents[1] / "rust-qa/prototype/package.py"
write_windows_zip = runpy.run_path(str(PACKAGE))["write_windows_zip"]


class PrototypePackageTests(unittest.TestCase):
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

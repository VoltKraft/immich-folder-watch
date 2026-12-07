"""Check source selection, refusal of damaged originals, and the x64 offline staging layout."""
import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import input_set


class OriginalInputs(unittest.TestCase):
    def test_conflicting_checksums_in_two_locks(self):
        def lock(_revision, name):
            digest = ("1" if name == input_set.LOCKS[0] else "2") * 64
            return (f'[[package]]\nname="example"\nversion="1.0.0"\n'
                    f'source="{input_set.CRATES_IO}"\nchecksum="{digest}"\n').encode()

        with patch.object(input_set, "git_blob", side_effect=lock), self.assertRaisesRegex(ValueError, "Conflicting"):
            input_set.registry_pins("a" * 40)

    def test_invalid_archive_path_and_unqualified_git_dependency(self):
        with self.assertRaisesRegex(ValueError, "Invalid source filename"):
            input_set.pin({}, "../unexpected.crate", "a" * 64)
        data = b'[[package]]\nname="other"\nversion="0.1.0"\nsource="git+https://example.invalid/repo"'
        with patch.object(input_set, "git_blob", return_value=data), self.assertRaisesRegex(ValueError, "Unsupported"):
            input_set.registry_pins("b" * 40)

    def test_failed_stage_leaves_destination_empty(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            dest = root / "export"
            dest.mkdir()
            # Simulate the original disappearing or changing after lock verification.
            cache = root / input_set.REGISTRY
            cache.mkdir(parents=True)
            item = cache / "example-0.1.0.crate"
            with (patch.object(input_set, "ROOT", root),
                  patch.object(input_set, "registry_pins", return_value=({item.name: "a" * 64}, {})),
                  patch.object(input_set, "gui_pins", return_value={}),
                  patch.object(input_set, "git_blob", return_value=(
                      b'{"packages":[{"name":"hyper-util","version":"0.1.21","archiveSha256":"' + b'b' * 64 + b'"}]}'))):
                with self.assertRaises(FileNotFoundError):
                    input_set.stage("a" * 40, dest)
                self.assertEqual(list(dest.iterdir()), [])
                item.write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "checksum differs"):
                    input_set.stage("a" * 40, dest)
                self.assertEqual(list(dest.iterdir()), [])
            (dest / "keep").touch()
            with self.assertRaisesRegex(ValueError, "empty directory"):
                input_set.stage("a" * 40, dest)
            self.assertTrue((dest / "keep").is_file())

    @unittest.skipUnless((input_set.ROOT / input_set.INVENTORY_PATH).is_file(),
                         "Requires the retained x64 source corpus")
    def test_reconstruct_portable_7dd1ec5_input_set(self):
        from subprocess import check_output
        revision = check_output(["git", "rev-parse", "--verify", "7dd1ec5^{commit}"],
                                cwd=input_set.ROOT, text=True).strip()
        with tempfile.TemporaryDirectory() as work:
            dest = Path(work)
            result = input_set.stage(revision, dest)
            self.assertEqual(result["revision"], revision)
            self.assertEqual((result["registryArchives"], result["guiInputCount"]), (472, 13))
            self.assertEqual(set(result["notices"]), {"windows-x64", "linux-x64"})
            paths = [p for p in dest.rglob("*") if p.is_file()]
            self.assertEqual({p.relative_to(dest).as_posix() for p in paths}, result["files"].keys())
            self.assertEqual(len(paths), 489)
            for path in paths:
                with path.open("rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                self.assertEqual(result["files"][path.relative_to(dest).as_posix()],
                                 {"bytes": path.stat().st_size, "sha256": digest})


if __name__ == "__main__":
    unittest.main()

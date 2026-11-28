import copy
import hashlib
import json
from pathlib import Path, PureWindowsPath
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cargo_witness import BINARIES, verify_programs
from windows_compiler import compile_native, verify_unit_sources
from source_index import ARM64, FILES, TARGET, derive, digest, load_index, verify_files

PROJECT = PureWindowsPath("D:/runner temp/job/project")
BUILD = PROJECT.parent / "build"


def artifact(name):
    crate = PROJECT / "tools/rust-qa" / BINARIES[name]
    exe = BUILD / TARGET / "release" / (name + ".exe")
    identity = "path+file:///" + quote(crate.as_posix(), safe="/:") + "#" + name + "@0.0.0"
    return {"reason": "compiler-artifact", "fresh": False, "package_id": identity,
            "manifest_path": str(crate / "Cargo.toml"), "profile": {"test": False},
            "target": {"name": name, "kind": ["bin"], "crate_types": ["bin"], "src_path": str(crate / "src/main.rs")},
            "filenames": [str(exe), str(exe.with_suffix(".pdb"))], "executable": str(exe)}


class NativeCompilerTests(unittest.TestCase):
    def test_cargo_gets_the_same_explicit_target_directory_as_the_program_reader(self):
        for target in (TARGET, ARM64):
            with self.subTest(target=target), TemporaryDirectory() as temp:
                root = Path(temp)
                combined = root / "project/tools/rust-qa/combined-profile"
                with patch("windows_compiler.subprocess.check_output", return_value=b'{"packages":[]}'), \
                        patch("windows_compiler.subprocess.run", side_effect=subprocess.CalledProcessError(1, "cargo")) as run:
                    with self.assertRaises(subprocess.CalledProcessError):
                        compile_native(combined, {}, root, target)
                args = run.call_args.args[0]
                self.assertEqual(args[args.index("--target-dir") + 1], str(root / "build"))
                self.assertEqual(args[args.index("--target") + 1], target)

    def setUp(self):
        self.programs = [artifact(name) for name in BINARIES]
        self.finished = {"reason": "build-finished", "success": True}

    def observe(self, rows):
        return verify_programs([b"   Compiling", *(json.dumps(row).encode() for row in rows)], PROJECT, BUILD)

    def test_independent_crates_and_images(self):
        result = self.observe([*self.programs, self.finished])
        self.assertEqual(set(BINARIES), set(result))
        for name, observed in result.items():
            self.assertEqual(observed["executable"], str(BUILD / TARGET / "release" / (name + ".exe")))
            self.assertEqual(observed["manifest"], str(PROJECT / "tools/rust-qa" / BINARIES[name] / "Cargo.toml"))

    def test_rejects_substituted_binary_or_source(self):
        for key, value in (("package_id", self.programs[0]["package_id"]),
                           ("manifest_path", self.programs[0]["manifest_path"]), ("executable", self.programs[0]["executable"]),
                           ("filenames", []), ("executable", None), ("fresh", True), ("profile", {"test": True}),
                           ("package_id", self.programs[1]["package_id"].replace("@0.0.0", "@0.0.1"))):
            with self.subTest(key=key, value=value), self.assertRaises(ValueError):
                self.observe([self.programs[0], {**self.programs[1], key: value}, self.finished])
        for key, value in (("src_path", self.programs[0]["target"]["src_path"]),
                           ("crate_types", ["example"]), ("name", "third-program")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                bad = copy.deepcopy(self.programs[1])
                bad["target"][key] = value
                self.observe([self.programs[0], bad, self.finished])

    def test_requires_completed_unique_dualbuild(self):
        for rows in ([self.programs[0], self.finished], [*self.programs, self.programs[1], self.finished],
                     self.programs, [self.finished, *self.programs], [*self.programs, dict(self.finished, success=False)]):
            with self.subTest(rows=len(rows)), self.assertRaises(ValueError):
                self.observe(rows)

    def test_rejects_host_output_or_unrelated_project(self):
        with self.assertRaises(ValueError):
            verify_programs([], PROJECT, PureWindowsPath("C:/elsewhere/build"))
        with self.assertRaises(ValueError):
            bad = self.programs[0].copy()
            bad["executable"] = bad["executable"].replace(TARGET + "\\", "")
            self.observe([bad, self.programs[1], self.finished])

    def test_compiler_source_matches_metadata_for_every_unit(self):
        library = copy.deepcopy(self.programs[0])
        library["target"].update(name="some_library", kind=["lib"])
        libraries = {library["package_id"]: (PureWindowsPath(library["manifest_path"]),
                     {("some_library", ("lib",), PureWindowsPath(library["target"]["src_path"]))})}
        verify_unit_sources([json.dumps(library)], libraries)
        for key in ("manifest_path", "package_id"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                verify_unit_sources([json.dumps({**library, key: "C:/elsewhere"})], libraries)
        library["target"]["src_path"] = "C:/elsewhere/lib.rs"
        with self.assertRaises(ValueError):
            verify_unit_sources([json.dumps(library)], libraries)


class SelectionTests(unittest.TestCase):
    def test_derive_and_read_back_every_original(self):
        with TemporaryDirectory() as temp:
            original = Path(temp)
            folder = original / TARGET
            folder.mkdir()
            files = {}
            for name in FILES:
                (folder / name).write_bytes(name.encode())
                files[TARGET + "/" + name] = hashlib.sha256(name.encode()).hexdigest()
            receipt = original / "receipt.json"
            receipt.write_text(json.dumps({"passed": True, "source": "a" * 40, "files": files,
                                           "cargo": ["host: x86_64-unknown-linux-gnu"]}), encoding="utf-8")
            index = derive(original, digest(receipt))
            self.assertEqual(set(index["selection"]), set(load_index()["selection"]))
            self.assertEqual(index["selectionReceiptSha256"], digest(receipt))
            with self.assertRaises(ValueError):
                derive(original, "0" * 64)
            (folder / "extra.txt").touch()
            with self.assertRaises(ValueError):
                verify_files(folder, index)
            (folder / "extra.txt").unlink()
            (folder / "Cargo.lock").write_bytes(b"other lock")
            with self.assertRaisesRegex(ValueError, "Cargo.lock"):
                derive(original, digest(receipt))

    def test_cli_in_fresh_isolated_interpreter(self):
        for name in ("compile_x64.py", "source_index.py"):
            outcome = subprocess.run([sys.executable, "-IB", str(HERE / name), "--help"], capture_output=True, text=True)
            self.assertEqual(outcome.returncode, 0, outcome.stderr)


if __name__ == "__main__":
    unittest.main()

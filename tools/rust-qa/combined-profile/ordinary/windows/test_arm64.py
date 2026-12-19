import copy
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from cargo_witness import verify_programs
from native_arm64 import binaries
from source_index import ARM64, TARGET, checked_index, digest, load_index, members
from test_compiler import artifact, BUILD, PROJECT


class ArchitectureTests(unittest.TestCase):
    def test_both_windows_selections_match_the_reviewed_ordinary_profile(self):
        targets = json.loads((HERE.parent / "profile.json").read_bytes())["targets"]
        for target in (TARGET, ARM64):
            with self.subTest(target=target):
                selection = load_index(target)["selection"]
                self.assertEqual(selection["Cargo.lock"], targets[target]["lockSha256"])
                self.assertEqual(selection["Cargo.toml"], targets[target]["manifestSha256"])
                self.assertEqual(selection["additional-notices.zip"], targets[target]["additionalNoticesSha256"])

    def test_source_selections_are_disjoint_at_the_renderer(self):
        x64, arm = load_index(), load_index(ARM64)
        self.assertEqual(arm["selectionSource"], x64["selectionSource"])
        self.assertEqual(arm["selectionReceiptSha256"], x64["selectionReceiptSha256"])
        self.assertEqual(set(arm["selection"]) - set(x64["selection"]), {"arm64-source.zip", ARM64 + ".json"})
        self.assertEqual(set(x64["selection"]) - set(arm["selection"]), {"cpu-source.zip", TARGET + ".json"})
        for data, target in ((x64, ARM64), (arm, TARGET)):
            with self.assertRaises(ValueError):
                checked_index(data, target)
        replacement = copy.deepcopy(arm)
        replacement["selection"]["cpu-source.zip"] = replacement["selection"].pop("arm64-source.zip")
        with self.assertRaises(ValueError):
            checked_index(replacement, ARM64)

    def test_compiler_stream_requires_both_arm64_targets(self):
        rows = [json.dumps(artifact(name)).replace(TARGET, ARM64)
                for name in ("native-gui-assessment", "ifw-combined-assessment")]
        rows.append(json.dumps({"reason": "build-finished", "success": True}))
        self.assertEqual(set(verify_programs(rows, PROJECT, BUILD, ARM64)), {"native-gui-assessment", "ifw-combined-assessment"})
        with self.assertRaises(ValueError):
            verify_programs(rows, PROJECT, BUILD)
        with self.assertRaises(ValueError):
            verify_programs([rows[0], rows[1].replace(ARM64, TARGET), rows[2]], PROJECT, BUILD, ARM64)

    def test_runtime_rechecks_original_selection_job_and_pe_before_execution(self):
        with TemporaryDirectory() as temp:
            area = Path(temp)
            index = load_index(ARM64)
            (area / "selection").mkdir()
            for name in members(ARM64):
                original = area / "selection" / name
                original.write_bytes(name.encode())
                index["selection"][name] = digest(original)
            record = dict(format="ifw-ordinary-windows-compiler-v1", passed=True, revision="f" * 40,
                          run="123", attempt="1", images={}, outputs={},
                          **{k: index[k] for k in ("target", "selectionSource", "selectionReceiptSha256", "selection")})
            (area / "bin").mkdir()
            for name in ("ifw-combined-assessment", "native-gui-assessment"):
                path = "bin/" + name + ".exe"
                image = area / path
                image.write_bytes(b"MZ" + bytes(58) + (64).to_bytes(4, "little") + b"PE\0\0\x64\xaa" + name.encode())
                record["outputs"][path] = digest(image)
                record["images"][name] = dict(machine=0xaa64, path=path, sha256=digest(image))
            report = area / "compiler.json"
            report.write_text(json.dumps(record))
            with patch("native_arm64.load_index", return_value=index), patch.dict(
                    os.environ, {"GITHUB_RUN_ID": "123", "GITHUB_RUN_ATTEMPT": "1"}):
                self.assertEqual(set(binaries(area, record["revision"])[1]), set(record["images"]))
                with patch.dict(os.environ, {"GITHUB_RUN_ATTEMPT": "2"}), self.assertRaises(ValueError):
                    binaries(area, record["revision"])
                old_selection = area / "selection/arm64-source.zip"
                old_selection.rename(area / "selection/cpu-source.zip")
                with self.assertRaises(ValueError):
                    binaries(area, record["revision"])
                (area / "selection/cpu-source.zip").rename(old_selection)
                gui = record["images"]["native-gui-assessment"]
                image = area / gui["path"]
                image.write_bytes(image.read_bytes().replace(b"\x64\xaa", b"\x64\x86"))
                gui["sha256"] = record["outputs"][gui["path"]] = digest(image)
                report.write_text(json.dumps(record))
                with self.assertRaises(ValueError):
                    binaries(area, record["revision"])


if __name__ == "__main__":
    unittest.main()

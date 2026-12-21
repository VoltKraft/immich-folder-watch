"""The native probe must carry the project license even before Cargo runs."""

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import run


class ProjectLicenseTests(unittest.TestCase):
    def test_record_project_license_before_build(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "results"
            argv = ["run.py", "aarch64-pc-windows-msvc", "--offline", "--output", str(output)]
            with patch.object(run.sys, "argv", argv), patch.object(
                run.hyper_util_source, "original", side_effect=RuntimeError("stop before acquisition")
            ):
                with self.assertRaisesRegex(RuntimeError, "stop before acquisition"):
                    run.main()
            receipt = json.loads((output / "result.json").read_bytes())
            self.assertFalse(receipt["passed"])
            original = run.ROOT / "LICENSE"
            self.assertEqual((output / "LICENSE").read_bytes(), original.read_bytes())
            for index in ("sourceFiles", "outputs"):
                self.assertEqual(receipt[index]["LICENSE"], run.sha256(original))


if __name__ == "__main__":
    unittest.main()

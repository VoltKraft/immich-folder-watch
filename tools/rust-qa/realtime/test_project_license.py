"""The native probe must carry the project license even before Cargo runs."""

import json
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import run


class ProjectLicenseTests(unittest.TestCase):
    def record_before_acquisition(self, *args):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        output = Path(directory.name) / "results"
        argv = ["run.py", *args, "--offline", "--output", str(output)]
        with patch.object(run.sys, "argv", argv), patch.object(
            run.hyper_util_source, "original", side_effect=RuntimeError("stop before acquisition")
        ):
            with self.assertRaisesRegex(RuntimeError, "stop before acquisition"):
                run.main()
        return output, json.loads((output / "result.json").read_bytes())

    def test_record_project_license_before_build(self):
        output, receipt = self.record_before_acquisition("aarch64-pc-windows-msvc")
        self.assertFalse(receipt["passed"])
        original = run.ROOT / "LICENSE"
        self.assertEqual((output / "LICENSE").read_bytes(), original.read_bytes())
        for index in ("sourceFiles", "outputs"):
            self.assertEqual(receipt[index]["LICENSE"], run.sha256(original))

    def test_record_all_local_crate_sources_before_acquisition(self):
        _, receipt = self.record_before_acquisition("x86_64-pc-windows-msvc", "--build-only")
        lock = tomllib.loads((run.HERE / "Cargo.lock").read_text(encoding="utf-8"))
        for package in lock["package"]:
            if package.get("source") or package["name"] == "hyper-util":
                continue
            name = package["name"]
            root = run.HERE if name == "ifw-realtime-probe" else run.WORKSPACE / "crates" / name
            sources = list((root / "src").rglob("*.rs"))
            self.assertTrue(sources, name)
            for path in [root / "Cargo.toml", *sources]:
                key = path.relative_to(run.ROOT).as_posix()
                self.assertEqual(receipt["sourceFiles"].get(key), run.sha256(path), key)

    def test_transport_texts_match_this_graph_and_input_revision(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / "LICENSE").write_bytes(b"project")
            (output / "upstream-notices").mkdir()
            (output / "upstream-notices" / "decoder").write_bytes(b"extra")
            (output / "dep").mkdir()
            (output / "dep" / "LICENSE").write_bytes(b"dependency")
            (output / "hyper").mkdir()
            (output / "hyper" / "LICENSE").write_bytes(b"patched")
            record = {"sourceFiles": {"LICENSE": run.sha256(output / "LICENSE")}, "head": "b" * 40,
                      "decoderUpstreamNotices": {"decoder": run.sha256(output / "upstream-notices" / "decoder")}}
            graph = {"target": "example", "packages": [
                {"source": None, "name": "ifw-realtime-probe"},
                {"source": "registry", "name": "dep", "version": "1",
                 "notices": {"LICENSE": run.sha256(output / "dep" / "LICENSE")}},
                {"source": None, "name": "hyper-util", "version": "2", "reconstructedSource": {},
                 "notices": {"LICENSE": run.sha256(output / "hyper" / "LICENSE")}},
            ]}
            with patch.object(run.hyper_util_source, "SOURCE", output / "hyper"):
                run.retain_transport_notices(output, graph, {("dep", "1"): output / "dep"}, record)
            with ZipFile(output / "transport-notices.zip") as archive:
                self.assertEqual(len(archive.namelist()), 6)
                self.assertEqual(archive.read("LICENSE"), b"project")
                self.assertEqual(archive.read("crates/dep-1/LICENSE"), b"dependency")
                self.assertEqual(archive.read("crates/hyper-util-2/LICENSE"), b"patched")
                self.assertEqual(archive.read("upstream-notices/decoder"), b"extra")
                self.assertEqual(json.loads(archive.read("graph.json")), graph)
                self.assertIn(record["head"].encode(), archive.read("SOURCE.txt"))

    def test_reject_changed_or_duplicate_notice_before_packaging(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            (output / "LICENSE").write_bytes(b"project")
            record = {"sourceFiles": {"LICENSE": run.sha256(output / "LICENSE")},
                      "decoderUpstreamNotices": {}, "head": None}
            dep = {"source": "registry", "name": "dep", "version": "1",
                   "notices": {"LICENSE": run.sha256(output / "LICENSE")}}
            for packages in ([dep, dep], [dict(dep, notices={"LICENSE": "0" * 64})]):
                with self.assertRaisesRegex(ValueError, "transport notice"):
                    run.retain_transport_notices(output, {"packages": packages}, {("dep", "1"): output}, record)
                self.assertFalse((output / "transport-notices.zip").exists())


if __name__ == "__main__":
    unittest.main()

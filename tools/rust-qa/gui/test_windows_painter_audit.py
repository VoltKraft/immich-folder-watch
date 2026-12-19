"""Check graph replay preserves repeated edges and each selected feature group."""

from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import windows_painter_audit as audit

sys.path.insert(0, str(audit.QA))
import kit_sources
from gui.windows_painter import stage_renderer


class PainterGraphTests(unittest.TestCase):
    def test_painter_uses_the_reviewed_projection_and_keeps_the_cargo_lock_identity(self):
        prefix = kit_sources.EGUI
        policy = json.loads(audit.POLICY.read_bytes())
        self.assertEqual(policy["eguiWgpuArchiveSha256"], kit_sources.PINS[prefix])
        self.assertEqual(policy["eguiWgpuProjectedArchiveSha256"], kit_sources.DERIVED[prefix])
        files = {"src/egui.wgsl": b"isolated shader"}
        raw = kit_sources._pack(prefix, files)
        checksums = {path: audit.digest(data) for path, data in files.items()}
        original = b"upstream"
        renderer = dict(version="0.37.0", checksum=audit.digest(original))
        with (TemporaryDirectory() as work,
              patch.dict(kit_sources.PINS, {prefix: renderer["checksum"]}),
              patch.dict(kit_sources.TREES, {prefix: audit.digest(audit.canonical(checksums))}),
              patch.dict(kit_sources.DERIVED, {prefix: audit.digest(raw)})):
            root = Path(work)
            directory = root / "registry/src/reviewed"
            package = root / "renderer"
            archive = root / "registry/cache/reviewed" / (prefix + ".crate")
            archive.parent.mkdir(parents=True)
            members = {}
            with self.assertRaisesRegex(ValueError, "Missing projected"):
                stage_renderer(directory, renderer, package, members)
            for data in (original, raw + b"extra"):
                archive.write_bytes(data)
                with self.assertRaisesRegex(ValueError, "projected x64 renderer"):
                    stage_renderer(directory, renderer, package, members)
            self.assertFalse(package.exists())
            self.assertEqual(members, {})
            archive.write_bytes(raw)
            with self.assertRaisesRegex(ValueError, "upstream"):
                stage_renderer(directory, dict(renderer, checksum=audit.digest(raw)), package, members)
            stage_renderer(directory, renderer, package, members)
            self.assertEqual(members, {"archives/" + archive.name: raw})
            self.assertEqual((package / "src/egui.wgsl").read_bytes(), files["src/egui.wgsl"])

    def test_keeps_repeated_edges_and_distinct_feature_sets(self):
        lines = [
            r"0editor v0.1.0 (C:\build inputs\editor)|",
            "1renderer v1.0.0|capture,winit",
            "2api v0.9.0|std",
            "1macro v2.1.0 (proc-macro)|",
            "2api v0.9.0|std (*)",
            "2api v0.9.0|",
        ]
        tree = audit.parse_tree(lines)
        self.assertEqual(tree["edges"], [
            ["editor v0.1.0", "macro v2.1.0"], ["editor v0.1.0", "renderer v1.0.0"],
            ["macro v2.1.0", "api v0.9.0"], ["renderer v1.0.0", "api v0.9.0"],
        ])
        self.assertEqual(tree["features"]["api v0.9.0"], [[], ["std"]])

    def test_rejects_missing_parents_second_root_and_empty_output(self):
        for lines in ([], ["0a v1|", "0b v1|"], ["0a v1|", "2c v1|"], ["build dependencies"]):
            with self.subTest(lines=lines), self.assertRaises(ValueError):
                audit.parse_tree(lines)

    def test_replay_rejects_removed_edge_with_the_same_packages(self):
        base = {"editor v1": [[]], audit.SYN: [["full"]]}
        additions = {"macro v1": [[]]}
        syn_features = [["extra-traits", "full"]]
        tree = {"features": {**base, **additions, audit.SYN: syn_features},
                "edges": [["editor v1", "macro v1"], ["macro v1", audit.SYN]]}
        policy = {"additionalFeatureSets": additions, "synFeatureSets": syn_features,
                  "resolutionSha256": audit.digest(audit.canonical(tree))}
        audit.check_resolution(base, tree, policy)
        changed = deepcopy(tree)
        changed["edges"].pop()
        with self.assertRaises(ValueError):
            audit.check_resolution(base, changed, policy)
        changed = deepcopy(tree)
        changed["features"][audit.SYN] = [["full"]]
        with self.assertRaises(ValueError):
            audit.check_resolution(base, changed, policy)


if __name__ == "__main__":
    unittest.main()

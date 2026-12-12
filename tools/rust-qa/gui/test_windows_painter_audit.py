"""Check graph replay preserves repeated edges and each selected feature group."""

from copy import deepcopy
import unittest

import windows_painter_audit as audit


class PainterGraphTests(unittest.TestCase):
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

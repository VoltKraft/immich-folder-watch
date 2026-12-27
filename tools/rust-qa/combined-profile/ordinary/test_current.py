"""Reject dependency changes outside the ordinary editor and the reviewed combined lock."""
import importlib.util
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("current_combined", Path(__file__).with_name("run.py"))
current = importlib.util.module_from_spec(spec)
spec.loader.exec_module(current)


def graph(features, edges):
    return {"features": features, "edges": edges}


class CombinedInputs(unittest.TestCase):
    def test_union_allows_the_editor_macro_features_and_keeps_dependency_edges(self):
        root, gui, proc = current.COMBINED, current.GUI, "syn v2.0.119"
        old = graph({root: [[]], proc: [["derive"]]}, [[root, proc]])
        editor = graph({gui: [[]], proc: [["derive", "extra-traits"]]}, [[gui, proc]])
        both = graph({**old["features"], **editor["features"]}, [[root, gui], [gui, proc], [root, proc]])
        self.assertEqual(current.compare(old, editor, both)[proc]["combined"], [["derive", "extra-traits"]])
        with self.assertRaisesRegex(ValueError, "edges"):
            current.compare(old, editor, {**both, "edges": both["edges"][:-1]})
        with self.assertRaisesRegex(ValueError, "feature"):
            current.compare(old, editor, {**both, "features": {**both["features"], proc: [["derive", "full"]]}})
        with self.assertRaisesRegex(ValueError, "package"):
            current.compare(old, editor, {**both, "features": {**both["features"], "other v0.1": [[]]}})

    def test_retained_source_does_not_authorize_any_other_registry_change(self):
        def entry(name, version, details=""):
            return f'\n[[package]]\nname = "{name}"\nversion = "{version}"\n' + details

        with TemporaryDirectory() as tmp:
            base, gui, combined = (Path(tmp) / n for n in ("base", "gui", "combined"))
            for p in base, gui, combined:
                p.mkdir()
            root = entry("ifw-combined-assessment", "0.0.0", 'dependencies = ["winit"]\n')
            winit = entry("winit", "0.30.13")
            original = 'source = "registry+https://github.com/rust-lang/crates.io-index"\nchecksum = "upstream"\n'
            extra = entry("inactive", "1.0", original)
            editor = entry("native-gui-assessment", "0.0.0")
            (base / "Cargo.lock").write_text("version=4\n" + root + winit + original + extra)
            (gui / "Cargo.lock").write_text("version=4\n" + editor + winit)
            merged = "version=4\n" + root.replace('["winit"]', '["native-gui-assessment", "winit"]') + winit + extra + editor
            path = combined / "Cargo.lock"
            path.write_text(merged)
            with patch.object(current, "HERE", base):
                current.verify_lock(combined, gui, {"winit"})
                path.write_text(merged.replace('"upstream"', '"different"'))
                with self.assertRaisesRegex(ValueError, "combined lock"):
                    current.verify_lock(combined, gui, {"winit"})

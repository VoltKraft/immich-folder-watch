"""Portable checks of the dedicated client role. No executable or linker is run."""
from copy import deepcopy
from pathlib import Path
import runpy
import unittest

CLIENT = runpy.run_path(str(Path(__file__).with_name("client.py")))


class UpgradeClient(unittest.TestCase):
    def test_one_x64_upgrade_output_with_the_worker_argument_policy(self):
        lines = ["-machine:x64", "-out:immich_folder_watch_upgrade.exe", "-lldmap:/private/link.map",
                 "inputs/crt2.o", "inputs/libmsi.a"]
        files = set(lines[-2:])
        args, name = CLIENT["arguments"](lines, files)
        self.assertEqual(name, "immich_folder_watch_upgrade.exe")
        self.assertEqual(args, lines[:2] + lines[-2:] + ["-lldmap:replay.map"])
        for bad in (lines[1:], lines + lines[1:2], lines + ["-out:immich_folder_watch_worker.exe"],
                    lines + ["-lldmap:extra"], lines + ["unrecorded.a"], ["-machine:arm64", *lines[1:]]):
            with self.assertRaises(ValueError):
                CLIENT["arguments"](bad, files)

    def test_only_the_application_binary_changes(self):
        target = CLIENT["TARGET"]
        root = "immich-folder-watch v0.0.0"
        original = dict(binary=CLIENT["WORKER"], target=target, rootPackage=root, nativeBuildDirectives={},
                        units=[dict(package=root, compiledFor=[target], kinds=["bin"], features=[],
                                    targetName="immich-folder-watch-worker"),
                               dict(package="safe-fs v0.0.0", compiledFor=[target], kinds=["lib"], features=[],
                                    targetName="safe_fs")])
        worker = dict(compilerUnits=original)
        current = deepcopy(original)
        current["binary"] = CLIENT["CLIENT"]
        current["units"][0]["targetName"] = "immich-folder-watch-upgrade"
        CLIENT["check_units"](current, worker)
        for modify in (lambda r: r["units"][1].update(features=["new"]),
                       lambda r: r.update(nativeBuildDirectives={"package": ["changed"]}),
                       lambda r: r["units"][0].update(compiledFor=["host"]),
                       lambda r: r["units"].pop(0), lambda r: r.update(target="x86_64-pc-windows-msvc")):
            bad = deepcopy(current)
            modify(bad)
            with self.assertRaises(ValueError):
                CLIENT["check_units"](bad, worker)


if __name__ == "__main__":
    unittest.main()

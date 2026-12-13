"""Check the disposable UID launcher without Docker or GNOME."""
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import gnome_inventory_uid as trial


class GnomeInventoryUidTests(unittest.TestCase):
    def setUp(self):
        private = tempfile.TemporaryDirectory()
        self.addCleanup(private.cleanup)
        self.root = Path(private.name)
        self.exe = self.root / trial.EDITOR
        self.output = self.root / "report"
        self.package = {trial.EDITOR: b"editor", trial.WORKER: b"worker", "REVISION.txt": b"a" * 40 + b"\n"}
        self.hashes = {}
        for name, data in self.package.items():
            (self.root / name).write_bytes(data)
            self.hashes[name] = hashlib.sha256(data).hexdigest()
        (self.root / "SHA256SUMS").write_text("".join(f"{h}  {name}\n" for name, h in self.hashes.items()))

    def test_only_disposable_copies_are_relabeled(self):
        area = self.root / "temporary"
        area.mkdir()
        (self.root / "personal").write_text("unrelated")
        receipt = trial.stage(area, self.exe)
        self.assertEqual(receipt["sourceRevision"], "a" * 40)
        files = {f.name for f in (area / "trial").iterdir()}
        self.assertEqual(files, self.package.keys() | set(trial.SCRIPTS))
        self.assertIn("gnome_scan.py", files)
        for name in self.package:
            self.assertFalse((area / "trial" / name).samefile(self.root / name))
            self.assertEqual(receipt["inputs"][name], self.hashes[name])
        command = trial.command(area, receipt["image"], False)
        self.assertEqual(command[command.index("--user") + 1], "65532:65532")
        for flag in ("--pull=never", "--network=none", "--read-only", "--cap-drop=ALL",
                     "--security-opt=no-new-privileges", "--log-driver=none"):
            self.assertIn(flag, command)
        for pos, part in enumerate(command):
            if part == "--volume":
                self.assertTrue(command[pos + 1].startswith(str(area) + "/"))
                self.assertTrue(command[pos + 1].endswith(":ro,Z"))
            if part == "--mount":
                self.assertIn(command[pos + 1], {
                    f"type=bind,src={path},dst={path},readonly,bind-recursive=disabled" for path in
                    ("/usr/bin", "/usr/lib64", "/usr/libexec", "/usr/share", "/etc/fonts", "/etc/ld.so.cache")})
        self.assertEqual(command[-1], "--inside")

    @patch.object(trial.subprocess, "run")
    def test_mixed_pair_refused_before_launch(self, docker):
        self.exe.with_name(trial.WORKER).write_bytes(b"different")
        with self.assertRaisesRegex(ValueError, "Different package input"):
            trial.run(self.exe, self.output, False)
        with self.assertRaises(FileExistsError):
            trial.run(self.exe, self.output, False)
        docker.assert_not_called()

    @patch.object(trial, "probe", return_value={"watchDescriptors": 16})
    @patch.object(trial.subprocess, "run")
    def test_preflight_has_no_desktop_start(self, launch, probe):
        with patch("builtins.print") as output:
            trial.inside(True)
        self.assertEqual(json.loads(output.call_args.args[0]), {"preflight": probe.return_value})
        launch.assert_not_called()

    @patch.object(trial.subprocess, "run")
    def test_session_failure_keeps_no_positive_result(self, docker):
        docker.return_value.stdout = json.dumps(dict(preflight={}, failure=dict(exit=1, frames=[])))
        with self.assertRaisesRegex(RuntimeError, "GNOME inventory failed"):
            trial.run(self.exe, self.output, False)
        self.assertTrue((self.output / "failure.json").is_file())
        self.assertFalse((self.output / "result.json").exists())

    def test_report_belongs_to_the_real_pair_and_all_three_watchers(self):
        result = dict(sha256={k: self.hashes[k] for k in (trial.EDITOR, trial.WORKER)},
                      protocol="Wayland", normalQuit=True, watchers=[1, 2, 3], nativeSources=16,
                      periodicOnlySources=1, stopSeconds=1, localIntervalSeconds=120,
                      uploadsBeforeRestart=0, matchingUploadsAfterTwoStarts=1,
                      soleMapping=[["arrival.jpg", "synthetic-photo-id", 0, 0]])
        trial.verify(result, self.hashes)
        for change in (dict(watchers=[1, 2, 2]), dict(sha256={}), dict(nativeSources=15),
                       dict(matchingUploadsAfterTwoStarts=2), dict(soleMapping=[]), dict(stopSeconds=120)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                trial.verify(result | change, self.hashes)


if __name__ == "__main__":
    unittest.main()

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

    def test_scope_command_stages_only_its_additional_dependencies(self):
        area = self.root / "private"
        area.mkdir()
        receipt = trial.stage(area, self.exe, case=trial.SCOPE)
        expected = set(trial.SCRIPTS) | {"gnome_folder_scope.py", "gnome_logs.py", "accepted_clock.py"}
        self.assertEqual(receipt["inputs"].keys(), expected | self.package.keys())
        for name in expected:
            self.assertEqual(receipt["inputs"][name], trial.digest(trial.HERE / name))
        for preflight in (True, False):
            command = trial.command(area, receipt["image"], preflight, case=trial.SCOPE)
            self.assertEqual(command[-3:], ["--inside-preflight" if preflight else "--inside",
                                            "--new-folder-scope", "root"])

    @patch.object(trial, "probe", return_value={"watchDescriptors": 16})
    @patch.object(trial.subprocess, "run")
    def test_scope_runs_the_original_observer_only_after_preflight(self, launch, _probe):
        launch.return_value.returncode = 0
        with patch("builtins.print"), patch.object(Path, "read_bytes", return_value=b"{}"):
            trial.inside(True, case=trial.SCOPE)
            launch.assert_not_called()
            trial.inside(False, case=trial.SCOPE)
        command = launch.call_args.args[0]
        self.assertIn(trial.HERE / "gnome_desktop.py", command)
        self.assertEqual(command[-4:-2], ["--new-folder-scope", "root"])
        self.assertNotIn("--check-final-inventory", command)

    def test_scope_requires_only_root_then_two_new_child_arrivals(self):
        final = ["child/after-opt-in.jpg", "child/after-restart.jpg", "root.jpg"]
        result = dict(sha256={k: self.hashes[k] for k in (trial.EDITOR, trial.WORKER)},
                      protocol="wayland", watcherPids=[4, 5, 6], initialIncludeSubdirectories=False,
                      initialUploads=["root.jpg"], initialMappings=["root.jpg"], explicitScopeAfterRestart=True,
                      mappingsAfterRestart=final, uploadsAfterOptInAndRestart=final)
        trial.verify_scope(result, self.hashes)
        for change in (dict(sha256={}), dict(protocol="x11"), dict(watcherPids=[1, 2, 1]),
                       dict(watcherPids=[True, 2, 3]), dict(initialIncludeSubdirectories=True),
                       dict(initialUploads=["child/before-opt-in.jpg", "root.jpg"]), dict(initialMappings=[]),
                       dict(explicitScopeAfterRestart=False), dict(mappingsAfterRestart=final[1:]),
                       dict(uploadsAfterOptInAndRestart=final + ["child/before-opt-in.jpg"])):
            with self.subTest(change=change), self.assertRaises(ValueError):
                trial.verify_scope(result | change, self.hashes)


    def test_batch_requires_two_watchers_and_separates_manual_scan(self):
        sessions = [dict(editorPid=10, watcherPid=11), dict(editorPid=20, watcherPid=21)]
        batch = dict(previous=False, firstFromLaunch=16, fullAfterFirst=4, nextPartialFromFull=16,
                     firstQueue=dict(pending=1), nextQueue=dict(pending=1),
                     manualScanSeconds=1, restartRows=[[n, f"{n}.jpg"] for n in range(5)],
                     uploads=[dict(name=f"{n}.jpg") for n in range(5)] + [dict(name="manual-scan.jpg")])
        report = dict(executableSha256={n: self.hashes[n] for n in (trial.EDITOR, trial.WORKER)},
                      session="wayland", sessions=sessions, trials={"batch-interval": batch})
        trial.verify_batch(report, self.hashes)
        for field, value in (("firstFromLaunch", 2), ("nextPartialFromFull", 3), ("fullAfterFirst", 16),
                             ("manualScanSeconds", 16), ("uploads", batch["uploads"][:-1]),
                             ("nextQueue", dict(pending=0)),
                             ("restartRows", [[n, "manual-scan.jpg"] for n in range(5)])):
            with self.subTest(field=field), patch.dict(batch, {field: value}), self.assertRaises(ValueError):
                trial.verify_batch(report, self.hashes)
        with patch.dict(sessions[1], watcherPid=11), self.assertRaises(ValueError):
            trial.verify_batch(report, self.hashes)

    def test_deletion_stages_and_runs_the_unmodified_desktop_observer(self):
        area = self.root / "private"
        area.mkdir()
        receipt = trial.stage(area, self.exe, trial.DELETION)
        expected = set(trial.SCRIPTS) | {"gnome_large_deletion.py", "large_folder_deletion.py",
                                         "large_folder_moves.py", "gnome_logs.py", "accepted_clock.py"}
        self.assertEqual(receipt["inputs"].keys(), expected | self.package.keys())
        for name in expected:
            self.assertEqual(receipt["inputs"][name], trial.digest(trial.HERE / name))
        for preflight in (True, False):
            cmd = trial.command(area, receipt["image"], preflight, trial.DELETION)
            self.assertEqual(cmd[-3:], ["--inside-preflight" if preflight else "--inside",
                                       "--large-deletion", "trash"])
        with patch.object(trial, "probe", return_value={}), patch.object(trial.subprocess, "run") as launch:
            launch.return_value.returncode = 0
            with patch("builtins.print"), patch.object(Path, "read_bytes", return_value=b"{}"):
                trial.inside(True, trial.DELETION)
                launch.assert_not_called()
                trial.inside(False, trial.DELETION)
            self.assertEqual(launch.call_args.args[0][-4:-2], ["--large-deletion", "trash"])

    def test_deletion_requires_one_exact_recoverable_request_and_persistent_mapping(self):
        result = dict(sha256={k: self.hashes[k] for k in (trial.EDITOR, trial.WORKER)},
                      protocol="Wayland", normalQuit=True, watcherPids=[4, 5], initialFiles=257,
                      initialHandles={"count": 256, "tail": False}, otherOriginalsUnchanged=256,
                      before=[257, "photo-256", "Large Album", 0, None],
                      after=[257, "photo-256", "Large Album", 1, "2026-12-13T21:37:19Z"],
                      trashed=True, mutations=[["DELETE", "/api/assets", {"ids": ["photo-256"], "force": False}]],
                      afterRestartLabel="0 uploaded  ·  0 downloaded  ·  256 unchanged  ·  0 pending  ·  0 failed")
        trial.verify_deletion(result, self.hashes)
        for change in (dict(sha256={}), dict(watcherPids=[4, 4]), dict(normalQuit=False),
                       dict(initialHandles={"count": 257, "tail": True}), dict(otherOriginalsUnchanged=255),
                       dict(after=[256, *result["after"][1:]]), dict(after=result["before"]),
                       dict(trashed=False), dict(mutations=[]), dict(mutations=result["mutations"] * 2),
                       dict(mutations=[["DELETE", "/api/assets", {"ids": ["photo-256"], "force": True}]]),
                       dict(mutations=[["DELETE", "/api/assets", {"ids": ["photo-255"], "force": False}]]),
                       dict(afterRestartLabel="1 failed")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                trial.verify_deletion(result | change, self.hashes)


if __name__ == "__main__":
    unittest.main()

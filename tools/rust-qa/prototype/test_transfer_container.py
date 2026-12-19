"""Exercise the Linux transfer wrapper with synthetic inputs and no Docker daemon."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import transfer_container as trial


class TransferContainer(unittest.TestCase):
    def setUp(self):
        private = tempfile.TemporaryDirectory()
        self.addCleanup(private.cleanup)
        self.root = Path(private.name)
        self.worker = self.root / "sample"
        self.worker.write_bytes(b"synthetic test worker")
        self.revision = self.root / "REVISION.txt"
        self.revision.write_text("a" * 40 + "\n")
        self.output = self.root / "evidence"

    def test_only_staged_inputs_are_needed_for_all_eight_cases(self):
        payload = self.root / "trial"
        observer, receipt = trial.stage(payload, self.worker)
        self.assertEqual(len(observer["CASES"]), 8)
        self.assertEqual(receipt["sourceRevision"], "a" * 40)
        self.assertEqual(set(receipt["inputs"]), {
            "worker", "REVISION.txt", "ntfs_transfers.py", "worker_flow.py", "sync_flow.py", *observer["SCRIPTS"],
        })
        for path in payload.iterdir():
            self.assertEqual(receipt["inputs"][path.name], hashlib.sha256(path.read_bytes()).hexdigest())
            self.assertEqual(path.stat().st_mode & 0o777, 0o555 if path.name == "worker" else 0o444)
        for case in observer["CASES"]:
            subprocess.run([sys.executable, "-IB", "-c", observer["ENTRY"], payload / (case + ".py"), "--help"],
                           cwd=payload, check=True, stdout=subprocess.DEVNULL)

    @patch.object(subprocess, "run")
    def test_do_not_start_on_an_incomplete_revision_or_existing_output(self, docker):
        self.revision.write_text("a" * 8)
        with self.assertRaisesRegex(ValueError, "full package revision"):
            trial.run(self.worker, self.output)
        self.revision.write_text("a" * 40)
        with self.assertRaises(FileExistsError):
            trial.run(self.worker, self.output)
        docker.assert_not_called()

    @patch.object(subprocess, "run")
    def test_fixture_error_stops_the_run_before_recording_a_pass(self, docker):
        docker.return_value.stdout = json.dumps([{}, {"album_unassign": {"exit": 1, "log": "private"}}])
        with self.assertRaisesRegex(RuntimeError, "album_unassign") as caught:
            trial.run(self.worker, self.output)
        self.assertNotIn("private", str(caught.exception))
        self.assertFalse((self.output / "result.json").exists())
        receipt = json.loads((self.output / "inputs.json").read_bytes())
        self.assertEqual(receipt["uid"], 65532)
        self.assertEqual(receipt["inputs"]["worker"], hashlib.sha256(self.worker.read_bytes()).hexdigest())
        command, = docker.call_args.args
        self.assertTrue(docker.call_args.kwargs["check"])
        self.assertEqual(command[command.index("--user") + 1], "65532:65532")
        self.assertEqual(command.count("--volume"), 1)
        mount = command[command.index("--volume") + 1]
        self.assertTrue(mount.endswith(":/trial:ro,Z"))
        self.assertFalse(Path(mount.split(":")[0]).exists())
        for flag in ("--rm", "--pull=never", "--network=none", "--read-only", "--cap-drop=ALL",
                     "--security-opt=no-new-privileges", "--memory=512m", receipt["image"],
                     "/tmp:rw,nodev,nosuid,noexec,size=2048m,mode=1777"):
            self.assertIn(flag, command)

    @patch.object(subprocess, "run")
    def test_incomplete_report_is_rejected_by_the_shared_verifier(self, docker):
        docker.return_value.stdout = json.dumps([{}, {}])
        with self.assertRaisesRegex(ValueError, "Missing or unexpected transfer trial"):
            trial.run(self.worker, self.output)
        self.assertFalse((self.output / "result.json").exists())


if __name__ == "__main__":
    unittest.main()

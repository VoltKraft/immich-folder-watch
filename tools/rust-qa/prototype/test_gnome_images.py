"""Check the hosted Immich fixture's download boundary without Docker."""
import io
import subprocess
import unittest
from unittest.mock import patch

import pull_immich


@patch("pull_immich.sys.stderr", new=io.StringIO())
@patch("pull_immich.time.sleep")
@patch("pull_immich.subprocess.run")
class ImagePullTests(unittest.TestCase):
    def test_rate_limit_retries_same_digest(self, run, sleep):
        run.side_effect = [subprocess.CompletedProcess([], 1, stderr="toomanyrequests: retry-after: 617µs"),
                           subprocess.CompletedProcess([], 0)]
        pull_immich.pull(pull_immich.SERVER)
        self.assertEqual(run.call_count, 2)
        for call in run.call_args_list:
            self.assertEqual(call.args[0], ["docker", "pull", "--quiet", pull_immich.SERVER])
        sleep.assert_called_once_with(15)

    def test_persistent_rate_limit_fails(self, run, sleep):
        run.return_value = subprocess.CompletedProcess([], 1, stderr="429 Too Many Requests")
        with self.assertRaises(subprocess.CalledProcessError):
            pull_immich.pull(pull_immich.DATABASE)
        self.assertEqual(run.call_count, 4)
        self.assertEqual(sleep.call_count, 3)

    def test_digest_mismatch_stops_immediately(self, run, sleep):
        run.return_value = subprocess.CompletedProcess([], 1, stderr="digest mismatch")
        with self.assertRaises(subprocess.CalledProcessError):
            pull_immich.pull(pull_immich.REDIS)
        self.assertEqual(run.call_count, 1)
        sleep.assert_not_called()

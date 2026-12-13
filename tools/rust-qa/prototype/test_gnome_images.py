"""Check the hosted Immich fixture's download boundary without Docker."""
import io
import subprocess
import unittest
from unittest.mock import call, patch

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

    def test_valkey_keeps_the_shorter_limit(self, run, sleep):
        run.return_value = subprocess.CompletedProcess([], 1, stderr="429 Too Many Requests")
        with self.assertRaises(subprocess.CalledProcessError):
            pull_immich.pull(pull_immich.REDIS)
        self.assertEqual(run.call_count, 4)
        self.assertEqual(sleep.call_count, 3)

    def test_server_recovers_after_four_rate_limits(self, run, sleep):
        limited = subprocess.CompletedProcess([], 1, stderr="toomanyrequests: retry-after: 61µs")
        run.side_effect = [limited] * 4 + [subprocess.CompletedProcess([], 0)]
        pull_immich.pull(pull_immich.SERVER)
        self.assertEqual(sleep.call_args_list, [call(15), call(45), call(90), call(180)])
        self.assertEqual([attempt.args[0] for attempt in run.call_args_list],
                         [["docker", "pull", "--quiet", pull_immich.SERVER]] * 5)

    def test_server_exhausts_the_extra_attempt(self, run, sleep):
        run.return_value = subprocess.CompletedProcess([], 1, stderr="429 Too Many Requests")
        with self.assertRaises(subprocess.CalledProcessError):
            pull_immich.pull(pull_immich.SERVER)
        self.assertEqual(run.call_count, 5)
        self.assertEqual(sleep.call_count, 4)

    def test_database_recovers_after_four_rate_limits(self, run, sleep):
        limited = subprocess.CompletedProcess([], 1, stderr="error pulling image configuration: toomanyrequests")
        run.side_effect = [limited] * 4 + [subprocess.CompletedProcess([], 0)]
        pull_immich.pull(pull_immich.DATABASE)
        self.assertEqual(sleep.call_args_list, [call(15), call(45), call(90), call(180)])
        self.assertEqual([attempt.args[0] for attempt in run.call_args_list],
                         [["docker", "pull", "--quiet", pull_immich.DATABASE]] * 5)

    def test_database_exhausts_the_extra_attempt(self, run, sleep):
        run.return_value = subprocess.CompletedProcess([], 1, stderr="429 Too Many Requests")
        with self.assertRaises(subprocess.CalledProcessError):
            pull_immich.pull(pull_immich.DATABASE)
        self.assertEqual(run.call_count, 5)
        self.assertEqual(sleep.call_count, 4)

    def test_digest_mismatch_stops_immediately(self, run, sleep):
        run.return_value = subprocess.CompletedProcess([], 1, stderr="digest mismatch")
        with self.assertRaises(subprocess.CalledProcessError):
            pull_immich.pull(pull_immich.REDIS)
        self.assertEqual(run.call_count, 1)
        sleep.assert_not_called()

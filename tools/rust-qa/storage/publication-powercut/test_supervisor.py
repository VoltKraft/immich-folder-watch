"""Check owned-child cleanup using ordinary processes without KVM or a real guest slot."""
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import unittest

from run import owned_process


class SupervisorTests(unittest.TestCase):
    def test_early_failure_cannot_target_an_unrelated_pid_or_wait_for_a_pidfile(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with subprocess.Popen([sys.executable, "-c", "import time; time.sleep(15)"]) as unrelated:
                try:
                    # A stale PID from outside the owned child and an absent real PID file have no authority.
                    (root / "misleading.pid").write_text(str(unrelated.pid))
                    with self.assertRaises(TimeoutError):
                        with owned_process([sys.executable, "-c", "import time; time.sleep(15)"], cwd=root,
                                           pass_fds=()) as (child, pidfd):
                            self.assertGreaterEqual(pidfd, 0)
                            self.assertNotEqual(child.pid, unrelated.pid)
                            self.assertFalse((root / "guest.pid").exists())
                            raise TimeoutError("No guest acknowledgement")
                    self.assertEqual(child.returncode, -signal.SIGKILL)
                    self.assertIsNone(unrelated.poll())
                finally:
                    unrelated.terminate()
                    unrelated.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()

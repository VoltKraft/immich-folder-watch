"""GNOME worker discovery on Linux kernels with and without task children."""
from pathlib import Path
import sys
import tempfile
import unittest

from gnome_desktop import desktop_worker_pids, role_matches


class NativeControlRoles(unittest.TestCase):
    def test_button_across_atspi_versions(self):
        for role in ('push button', 'button'):
            self.assertTrue(role_matches(role, ('button',)))
            self.assertFalse(role_matches(role, ('toggle button', 'radio button')))
        for role in ('toggle button', 'radio button', 'check box', 'label', 'entry'):
            self.assertFalse(role_matches(role, ('button',)))
            self.assertTrue(role_matches(role, (role,)))


@unittest.skipUnless(sys.platform == 'linux', 'Linux procfs layout')
class DesktopWorkerDiscovery(unittest.TestCase):
    def setUp(self):
        tree = tempfile.TemporaryDirectory()
        self.addCleanup(tree.cleanup)
        self.proc = Path(tree.name)
        self.task = self.proc / '17/task'
        (self.task / '17').mkdir(parents=True)
        self.add_process(20, 17)
        self.add_process(21, 17, command='check')
        self.add_process(22, 17, executable='other')
        self.add_process(23, 170)
        self.add_process(24, 20)
        self.add_process(25, 17, command='watch-extra')
        (self.proc / '26').mkdir()  # Disappeared before reading status.

    def add_process(self, pid, parent, executable='immich-folder-watch-worker', command='watch'):
        path = self.proc / str(pid)
        path.mkdir()
        (path / 'status').write_bytes(b'Name:\t\xff\n' + f'PPid:\t{parent}\n'.encode())
        (path / 'exe').symlink_to(self.proc / executable)
        (path / 'cmdline').write_bytes(f'{executable}\0--profile\0/test\0{command}\0'.encode())

    def test_without_children_requires_exact_parent_executable_and_verb(self):
        self.assertEqual(list(desktop_worker_pids(17, (b'watch',), self.proc)), [20])
        self.assertEqual(list(desktop_worker_pids(17, (b'check',), self.proc)), [21])

    def test_available_children_of_all_threads_take_priority(self):
        (self.task / '17/children').write_text('21 22 25 ')
        (self.task / '18').mkdir()
        (self.task / '18/children').write_text('20 26 ')
        self.add_process(27, 17)
        self.assertEqual(list(desktop_worker_pids(17, (b'watch',), self.proc)), [20])


if __name__ == '__main__':
    unittest.main()

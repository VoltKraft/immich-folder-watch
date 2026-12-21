"""Synthetic Linux path-boundary tests for the Codex Cloud worker launcher."""
import os
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch

CLOUD = runpy.run_path(str(Path(__file__).parents[1] / 'codex-cloud/ifw.py'))


@unittest.skipUnless(os.name == 'posix', 'Linux pathname semantics')
class CloudFixtureTests(unittest.TestCase):
    def test_counts_encoded_bytes_and_includes_the_terminator(self):
        suffix = '/ifw-12345678/ifw-legacy-1234567-ancestors/parent/runtime/immich-folder-watch.sock'
        path = '/' + 'a' * (106 - len(suffix))
        self.assertTrue(CLOUD['fits_worker_socket'](path))
        self.assertFalse(CLOUD['fits_worker_socket'](path + 'b'))
        self.assertFalse(CLOUD['fits_worker_socket'](path[:-1] + 'ä'))

    def test_long_worker_path_falls_back_to_shared_memory(self):
        original = '/dev/shm/ifw39.12345678/tmp'
        with patch('tempfile.gettempdir', return_value=original), patch('os.access', return_value=True), \
                patch('subprocess.check_output', return_value='tmpfs\n'):
            self.assertEqual(CLOUD['fixture_parent'](), '/dev/shm')

    def test_unavailable_fallback_does_not_select_a_long_directory(self):
        with patch('tempfile.gettempdir', return_value='/' + 'x' * 60), \
                patch('os.access', side_effect=lambda path, mode: path != '/dev/shm'), \
                patch('subprocess.check_output', return_value='tmpfs\n'):
            with self.assertRaisesRegex(SystemExit, 'short writable path'):
                CLOUD['fixture_parent']()


if __name__ == '__main__':
    unittest.main()

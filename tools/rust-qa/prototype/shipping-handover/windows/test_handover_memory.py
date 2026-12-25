"""Verify the guest memory receipt independently of the desktop result."""
from pathlib import Path
import runpy
import unittest


verify_memory = runpy.run_path(str(Path(__file__).with_name('verify_fresh_handover.py')))['verify_memory']


class HandoverMemory(unittest.TestCase):
    def test_fixed_memory_and_historical_default(self):
        verify_memory({'ramMiB': 2048}, 2048)
        for size in (2048, 3072, 4096):
            verify_memory({'ramMiB': size, 'qemuMemory': {'base-memory': size << 20}}, size)

    def test_require_the_selected_size_and_observation(self):
        for record in ({'ramMiB': 3072}, {'ramMiB': 2048},
                       {'ramMiB': 3072, 'qemuMemory': {'base-memory': 2048 << 20}},
                       {'ramMiB': 3072, 'qemuMemory': {'base-memory': 3072 << 20, 'plugged-memory': 1}}):
            with self.assertRaises((AssertionError, KeyError)):
                verify_memory(record, 3072)
        with self.assertRaises(AssertionError):
            verify_memory({'ramMiB': 3072, 'qemuMemory': {'base-memory': 3072 << 20}}, 2048)

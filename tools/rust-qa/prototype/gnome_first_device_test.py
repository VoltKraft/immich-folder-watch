"""Verify the cold-start Vulkan observer's three distinct outcomes."""
import unittest

from gnome_first_device import verify


class DeviceTraceTests(unittest.TestCase):
    def test_control_and_recovery_cannot_substitute_for_each_other(self):
        cases = [('expect-no-retry', b'CX', 1), ('baseline', b'CSRFF', 0),
                 ('retry', b'CXCSRFFFF', 0), ('unavailable', b'CXCX', 1)]
        for expected, _, _ in cases:
            for mode, trace, status in cases:
                with self.subTest(expected=expected, actual=mode):
                    if expected == mode:
                        verify(expected, trace, status)
                    else:
                        with self.assertRaises(ValueError):
                            verify(expected, trace, status)

    def test_missing_fault_extra_attempts_and_missing_frames(self):
        for trace in (b'', b'CSRFFF', b'CXCE', b'CXCSR', b'CXCSRF', b'CXCXCSRFF', b'CXCSRFFCS', b'CXCSRFFE'):
            with self.subTest(trace=trace), self.assertRaises(ValueError):
                verify('retry', trace, 0)

    def test_reject_crashes_and_wrong_exit_codes(self):
        for mode, trace, code in [('expect-no-retry', b'CX', 0), ('expect-no-retry', b'CX', -11),
                                  ('retry', b'CXCSRFFF', 1), ('baseline', b'CSRFF', -6)]:
            with self.subTest(mode=mode, code=code), self.assertRaises(ValueError):
                verify(mode, trace, code)


if __name__ == '__main__':
    unittest.main()

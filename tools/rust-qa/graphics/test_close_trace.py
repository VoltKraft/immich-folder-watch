"""Check recorded Close ordering before a native window can reopen."""
import unittest

from close_trace import closed_root


TRACE = b"""GRAPHICS_ATTEMPT generation=1 policy=preferred
GRAPHICS_CLOSE_REQUEST generation=1 root=99
GRAPHICS_DESTROY generation=1
GRAPHICS_LOST generation=1 reason=Destroyed
GRAPHICS_CLOSE_APPLIED generation=1 root=99 intent=HiddenByUser
GRAPHICS_ERROR device_lost=true detail=None
GRAPHICS_RETRY generation=1
WINDOW_RELEASED passes=13
"""


class CloseTraceTests(unittest.TestCase):
    def test_original_root_and_opaque_wayland_identity(self):
        self.assertEqual(closed_root(TRACE, 99), 99)
        self.assertEqual(closed_root(TRACE, None), 99)

    def test_foreign_window_missing_callback_or_unrequested_replacement_fails(self):
        for data, root in ((TRACE, 87), (TRACE.replace(b"APPLIED generation=1 root=99", b"APPLIED generation=1 root=100"), None),
                           (TRACE.replace(b"reason=Destroyed", b"reason=Unknown"), 99),
                           (TRACE.replace(b"GRAPHICS_LOST", b"IGNORED"), 99),
                           (TRACE.replace(b"HiddenByUser", b"Visible"), 99),
                           (TRACE.replace(b"detail=None", b'detail=Some("Native window retirement timed out")'), 99),
                           (TRACE.replace(b"device_lost=true", b"device_lost=false"), 99),
                           (TRACE.replace(b"GRAPHICS_ERROR", b"IGNORED"), 99),
                           (TRACE + b"GRAPHICS_ATTEMPT generation=2 policy=cpu\n", 99)):
            with self.subTest(data=data, root=root), self.assertRaises(ValueError):
                closed_root(data, root)

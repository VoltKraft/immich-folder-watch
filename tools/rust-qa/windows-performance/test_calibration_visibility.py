"""Verify that the independent native sampler arms before the reopen and joins its thread."""
import ctypes as c
from ctypes import wintypes as w
from itertools import count
import os
from threading import Event, get_native_id
import unittest

import calibration_visibility as visibility


class Clock:
    def __init__(self):
        self.ticks = count(100)

    def clock(self):
        return next(self.ticks)


class Window:
    def __init__(self):
        self.shown = Event()
        self.reads = set()

    def owner(self, hwnd, caller):
        c.cast(caller, c.POINTER(w.DWORD)).contents.value = 7
        return 8

    def ancestor(self, hwnd, flag):
        return hwnd

    def is_visible(self, hwnd):
        self.reads.add(get_native_id())
        return self.shown.is_set()


class VisibilityTests(unittest.TestCase):
    def test_worker_confirms_the_real_open_after_arming_on_the_hidden_root(self):
        api, window = Clock(), Window()
        root = dict(pid=7, tid=8, hwnd=9)
        with visibility.observe(api, window, root) as report:
            self.assertIs(report["hiddenRead"]["visible"], False)
            issued = api.clock()
            window.shown.set()
        tick = visibility.confirmed_tick(report, root, 10, issued, api.clock())
        self.assertEqual(tick, report["shownRead"]["qpc"][1])
        self.assertEqual(report["callerTid"], get_native_id())
        self.assertEqual(report["observerPid"], os.getpid())
        self.assertEqual(window.reads, {report["observerTid"]})

    def test_already_visible_or_wrong_root_cannot_supply_a_new_read(self):
        for pid in (7, 12):
            api, window = Clock(), Window()
            root = dict(pid=pid, tid=8, hwnd=9)
            window.shown.set()
            with visibility.observe(api, window, root) as report:
                self.assertIn("error", report)
            with self.assertRaisesRegex(ValueError, "observer or owner"):
                visibility.confirmed_tick(report, root, 10, api.clock(), api.clock())

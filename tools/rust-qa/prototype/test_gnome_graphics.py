"""Private GNOME software Vulkan observer checks."""
import unittest

from gnome_graphics import (
    LOADER_OBSERVER, OBSERVER, PAIRED_LOADER_OBSERVER, PAIRED_OBSERVER,
    observers, paired_signals, replaced,
)


class GraphicsLoss(unittest.TestCase):
    def test_one_and_two_marker_observers_are_disjoint(self):
        single = set(observers(False))
        paired = set(observers(True))
        self.assertEqual(single, {OBSERVER, LOADER_OBSERVER})
        self.assertEqual(paired, {PAIRED_OBSERVER, PAIRED_LOADER_OBSERVER})
        self.assertEqual(len(single | paired), 4)
        for digest in single | paired:
            self.assertRegex(digest, '^[a-f0-9]{64}$')

    def test_require_two_quiesced_queue_failures_in_order(self):
        idle = 'GRAPHICS_DRIVER_QUEUE_IDLE result=0 elapsed_us=5\n'
        lost = 'GRAPHICS_DRIVER_SIGNAL vkQueueSubmit returned VK_ERROR_DEVICE_LOST after VK_SUCCESS\n'
        self.assertTrue(paired_signals(idle+lost+'recovered\n'+idle+lost))
        for log in (idle+lost, idle+lost+lost, 2*idle+2*lost, 3*(idle+lost),
                    idle+lost+idle.replace('result=0', 'result=1')+lost):
            self.assertFalse(paired_signals(log))

    def test_replace_only_the_previous_surface_in_either_order(self):
        first = dict(event='map', surface='a')
        unmap = dict(event='unmap', surface='a')
        second = dict(event='map', surface='b')
        self.assertTrue(replaced([first, unmap, second]))
        self.assertTrue(replaced([first, second, unmap]))
        for events in ([first, unmap], [first, unmap, first], [first, unmap, second, first],
                       [first, second, dict(event='unmap', surface='b')]):
            self.assertFalse(replaced(events))

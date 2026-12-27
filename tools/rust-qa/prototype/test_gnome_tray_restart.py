"""Check tray restart counts with and without a system journal."""
import unittest

from gnome_tray_restart import watch_counts


class WatchCountsTest(unittest.TestCase):
    def test_counts_both_log_destinations(self):
        prefix = '[Information] WorkerService: Folder monitoring '
        fallback = ' System log unavailable. Saved in this profile.'
        for suffix in ('', fallback):
            with self.subTest(suffix=suffix):
                activity = [prefix + state + suffix for state in ('started.', 'stopped.', 'started.')]
                self.assertEqual(watch_counts({'activity': activity}), (2, 1))

    def test_ignores_other_endings(self):
        fallback = ' System log unavailable. Saved in this profile.'
        for suffix in (' ', ' Retry scheduled.', ' System log unavailable.',
                       ' Configured log directory unavailable. Saved in this profile.',
                       fallback + ' ', fallback * 2, ' Retry scheduled.' + fallback):
            with self.subTest(suffix=suffix):
                activity = [f'Folder monitoring {state}.' + suffix for state in ('started', 'stopped')]
                self.assertEqual(watch_counts({'activity': activity}), (0, 0))

    def test_ignores_unrelated_activity(self):
        self.assertEqual(watch_counts({'activity': []}), (0, 0))
        self.assertEqual(watch_counts({'activity': ['Folder monitoring started', 'Folder monitoring restarted.',
                                                    'Upload stopped.']}), (0, 0))


if __name__ == '__main__':
    unittest.main()

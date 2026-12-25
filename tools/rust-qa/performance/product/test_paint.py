"""Private counter and budget fixtures only. No desktop or package launches."""
from pathlib import Path
import tempfile
import unittest

import budget
import paint
from test_product import trial


def measured(count=0):
    row = trial()
    sample = dict(seconds=15, render_passes=count, render_passes_per_second=round(count/15, 3),
                  median_rss_mib=999, cpu_percent_one_core=999, damage_rectangles_per_second=999)
    row['paint'] = paint.measurement(sample, sample, 2, 1, 4)
    row['paint']['totalPasses'] = 3+2*count
    return row


class PaintComparison(unittest.TestCase):
    def test_only_paint_launch_gets_diagnostics(self):
        ordinary = ['flatpak', 'run', '--user', 'app/test']
        managed = paint.command(ordinary, False)
        native = paint.command(ordinary, True)
        self.assertIn('DOTNET_STARTUP_HOOKS', managed[-1])
        self.assertNotIn('LD_LIBRARY_PATH', managed[-1])
        self.assertNotIn('DOTNET_STARTUP_HOOKS', native[-1])
        self.assertIn('LD_LIBRARY_PATH', native[-1])
        for command in (managed, native):
            self.assertIn('--filesystem='+str(paint.PROBES)+':ro', command)
            self.assertTrue(command[-1].endswith('exec /app/bin/immich-folder-watch'))
        self.assertEqual(ordinary, ['flatpak', 'run', '--user', 'app/test'])

    def test_positive_controls_cannot_be_substituted(self):
        for key in ('initialPasses', 'show_control_render_passes', 'show_control_damage_rectangles', 'totalPasses'):
            rows = [measured() for _ in range(3)]
            rows[1]['paint'][key] = 0
            with self.assertRaises(ValueError):
                budget.summary(rows)
        rows = [measured() for _ in range(3)]
        rows[0]['paint']['hidden']['render_passes_per_second'] = 4
        with self.assertRaises(ValueError):
            budget.summary(rows)

    def test_paint_only_sets_two_limits(self):
        rows = [measured() for _ in range(3)]
        fixed = budget.freeze(rows, 'test')
        base = budget.freeze([trial() for _ in range(3)], 'test')
        self.assertEqual(len(fixed['maximums']), 11)
        self.assertLess(base['maximums'].items(), fixed['maximums'].items())
        self.assertEqual(fixed['maximums']['shown_render_passes_per_second'], .067)
        self.assertEqual(budget.compare(fixed, rows)['status'], 'within-limits')
        result = budget.compare(fixed, [measured(2) for _ in range(3)])
        self.assertEqual(result['overBudget'], ['shown_render_passes_per_second', 'hidden_render_passes_per_second'])
        self.assertEqual(budget.compare(fixed, [trial() for _ in range(3)])['status'], 'partial')

    def test_frames_require_attachment_then_monotonic_presentations(self):
        for invalid in (b'FR', b'RFR', b'RX'):
            with tempfile.TemporaryDirectory() as cache:
                frames = paint.Frames(Path(cache))
                frames.path.write_bytes(invalid)
                with self.assertRaises(RuntimeError):
                    frames.read()
        with tempfile.TemporaryDirectory() as cache:
            frames = paint.Frames(Path(cache))
            self.assertEqual(frames.read(), 0)
            frames.path.write_bytes(b'RF')
            self.assertEqual(frames.read(), 1)
            with frames.path.open('ab') as stream:
                stream.write(b'FF')
            self.assertEqual(frames.read(), 3)
            self.assertEqual(frames.read(), 3)
            frames.path.write_bytes(b'R')
            with self.assertRaises(RuntimeError):
                frames.read()

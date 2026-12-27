"""Fixture-only tests. No Flatpak is launched and no display is opened."""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace
import tempfile
import unittest
from unittest.mock import patch

import budget
import compare
import portable_close


def trial():
    mode = dict(seconds=15, cpu_percent_one_core=2, median_rss_mib=100, damage_rectangles_per_second=0)
    idle = dict(startup_ms=150, shown=mode, hidden=dict(mode), show_control_damage_rectangles=1)
    reads = SimpleNamespace(overflow=False, count=100,
                            events=[(i/100, i % 100) for i in range(200)])
    events = [(i/10, i/10+.01, action) for i in range(10)
              for action in ('show' if i % 2 else 'close',)]
    return dict(idle=idle, scan=budget.scan_window(reads, events, 0))


class ProductBudget(unittest.TestCase):
    def test_paired_scan_preserves_both_windows_and_requires_coverage_in_each(self):
        windows = [trial()['scan'], trial()['scan']]
        with self.assertRaisesRegex(ValueError, 'Missing paired'):
            budget.paired_scan(windows[:1])
        for window in windows:
            window['input_samples'] = window['input_samples'][:6]
        row = trial()
        row['scan'] = budget.paired_scan(windows)
        self.assertEqual([s['launch'] for s in row['scan']['input_samples']], [1]*6+[2]*6)
        self.assertIn('scan_show_p95_ms', budget.summary([row]*3))
        windows[1]['minimumReadsPerDirectory'] = 1
        row['scan'] = budget.paired_scan(windows)
        self.assertNotIn('scan_show_p95_ms', budget.summary([row]*3))
        windows = [trial()['scan'], trial()['scan']]
        windows[1]['input_samples'] = windows[1]['input_samples'][::2]
        row['scan'] = budget.paired_scan(windows)
        self.assertNotIn('scan_show_p95_ms', budget.summary([row]*3))
        self.assertIn('scan_close_p95_ms', budget.summary([row]*3))

    def test_completeness_and_existing_limits(self):
        baseline = [trial() for _ in range(3)]
        fixed = budget.freeze(baseline, 'test')
        limits = fixed['maximums']
        self.assertEqual(limits['startup_ms'], 180)
        self.assertEqual(limits['hidden_cpu_percent_one_core'], 3)
        self.assertEqual(limits['shown_median_rss_mib'], 110)
        self.assertEqual(limits['hidden_damage_rectangles_per_second'], .067)
        result = budget.compare(fixed, baseline)
        self.assertEqual(result['status'], 'partial')
        self.assertEqual(result['missing'], ['shown_render_passes_per_second', 'hidden_render_passes_per_second'])
        self.assertEqual(len(result['comparison']), 11)

    def test_violation_is_preserved_with_missing_scan_or_render_data(self):
        baseline = [trial() for _ in range(3)]
        fixed = budget.freeze(baseline, 'test')
        candidate = deepcopy(baseline)
        candidate[0]['scan']['input_samples'].pop()
        for row in candidate[1:]:
            row['idle']['shown']['median_rss_mib'] = 111
        result = budget.compare(fixed, candidate)
        self.assertEqual(result['overBudget'], ['shown_median_rss_mib'])
        self.assertEqual(result['status'], 'over-budget')
        self.assertIn('scan_show_p95_ms', result['missing'])
        self.assertNotIn('scan_close_p95_ms', result['missing'])
        baseline[2]['scan']['minimumReadsPerDirectory'] = 1
        self.assertNotIn('scan_close_p95_ms', budget.freeze(baseline, 'test')['maximums'])

    def test_lost_events_or_invalid_controls_are_never_counted(self):
        rows = [trial() for _ in range(3)]
        with self.assertRaises(ValueError):
            budget.summary(rows[:2])
        rows[0]['idle']['show_control_damage_rectangles'] = 0
        with self.assertRaises(ValueError):
            budget.summary(rows)
        reads = SimpleNamespace(events=[(0, i) for i in range(100)], count=100, overflow=True)
        with self.assertRaises(ValueError):
            budget.scan_window(reads, [], 0)
        reads.overflow = False
        active = budget.scan_window(reads, [(-1, 0, 'close'), (0, .1, 'show'), (1, 2, 'close')], -1)
        self.assertEqual(len(active['input_samples']), 1)
        self.assertEqual(active['input_samples'][0]['input'], 'show')
        self.assertFalse(active['input_samples'][0]['finished_during_directory_reads'])

    def test_changed_candidate_or_receipt_stops_before_execution(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            app = path/'candidate.flatpak'
            app.write_bytes(b'changed')
            receipt = path/'build.json'
            receipt.write_text('{"revision":"'+compare.REVISION+'","bundleSha256":"wrong"}')
            with self.assertRaisesRegex(RuntimeError, 'Wrong Rust build receipt'):
                compare.inputs(app)
            with patch.object(compare, 'RECEIPT', compare.sha(receipt)):
                with self.assertRaisesRegex(RuntimeError, 'Wrong Rust package'):
                    compare.inputs(app)

    def test_receipt_selects_one_revision_and_exact_bundle(self):
        with tempfile.TemporaryDirectory() as name:
            app = Path(name)/'candidate.flatpak'
            receipt = app.with_name('build.json')
            pins = {'RECEIPT': compare.REVISION, 'LOCAL_RECEIPT': compare.LOCAL_REVISION,
                    'RECOVERY_RECEIPT': compare.RECOVERY_REVISION, 'MAPPING_RECEIPT': compare.MAPPING_REVISION,
                    'BUSY_RECEIPT': compare.BUSY_REVISION,
                    'INCOMPLETE_RECEIPT': compare.INCOMPLETE_REVISION,
                    'BATCH_RECEIPT': compare.BATCH_REVISION,
                    'PROFILE_RECEIPT': compare.PROFILE_REVISION,
                    'HANDOFF_RECEIPT': compare.HANDOFF_REVISION,
                    'PUBLICATION_RECEIPT': compare.PUBLICATION_REVISION,
                    'REGISTRATION_RECEIPT': compare.REGISTRATION_REVISION,
                    'DRAIN_RECEIPT': compare.DRAIN_REVISION}
            for pin, revision in pins.items():
                with self.subTest(pin=pin):
                    app.write_bytes(b'original')
                    record = dict(revision=revision, bundleSha256=compare.sha(app))
                    receipt.write_text(json.dumps(record))
                    digest = compare.sha(receipt)
                    for other in pins.keys() - {pin}:
                        with patch.object(compare, other, digest), self.assertRaisesRegex(RuntimeError, 'Wrong Rust package'):
                            compare.verified_build(app)
                    with patch.object(compare, pin, digest):
                        self.assertEqual(compare.verified_build(app), (record, digest))
                        app.write_bytes(b'changed')
                        with self.assertRaisesRegex(RuntimeError, 'Wrong Rust package'):
                            compare.verified_build(app)

    def test_portable_close_rejects_either_unpaired_image_before_launch(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)
            bundle = path/'candidate.flatpak'
            bundle.touch()
            images = [path/portable_close.NAME, path/portable_close.WORKER.name]
            for image in images:
                image.write_text(image.name)
            files = {'bin/'+p.name: compare.sha(p) for p in images}
            for image in images:
                with (self.subTest(image=image.name), patch.object(compare.os, 'umask'),
                      patch.object(compare, 'inputs', return_value=({'candidate': {'files': files}}, [])),
                      self.assertRaisesRegex(RuntimeError, 'Portable pair differs')):
                    image.write_text('other build')
                    portable_close.launch(*images, path/'out', bundle=bundle)
                self.assertFalse((path/'out').exists())
                image.write_text(image.name)

    def test_launcher_uses_only_the_private_session_and_network(self):
        with tempfile.TemporaryDirectory() as name:
            path = Path(name)/'fresh'
            app = Path(name)/'fixture.flatpak'
            app.touch()
            with (patch.object(compare.sys, 'argv', ['compare.py', '--bundle', str(app), '--output', str(path)]),
                  patch.object(compare, 'inputs', return_value=({}, [])),
                  patch.object(compare.os, 'umask'),
                  patch.object(compare.subprocess, 'run', side_effect=RuntimeError('test stop')) as launch):
                with self.assertRaisesRegex(RuntimeError, 'test stop'):
                    compare.main()
            command = launch.call_args.args[0]
            for flag in ('--unshare-all', '--clearenv', '--die-with-parent', 'dbus-run-session'):
                self.assertIn(flag, command)
            self.assertNotIn('--share-net', command)
            self.assertEqual(command[-1], '/driver/product/desktop.py')
            self.assertNotIn(str(Path.home()), command)


if __name__ == '__main__':
    unittest.main()

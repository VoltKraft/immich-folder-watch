"""Host-only checks for the packaged mixed-scale desktop observer."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gnome_mixed_dpi as dpi


def receipt():
    steps = []
    for connector, scale, before, after in (('left', 1, '', 'mmmmmmmm'),
                                            ('right', 2, 'mmmmmmmm', 'iiiiiiii'),
                                            ('left', 1, 'iiiiiiii', 'wwwwwwww')):
        steps.append(dict(connector=connector, scale_120ths=scale * 120, focused_wl_keyboards=['5'],
                          focusedBefore=True, focusedAfter=True, before=before, after=after,
                          pid=54, surface='10', toplevel='15', field=[8 * scale, 109 * scale, 804 * scale, 22 * scale],
                          frame=dict(pixels=[820 * scale, 630 * scale], viewport_logical=[820, 630]),
                          monitorPixels=[1920, 1080] if scale == 1 else [2560, 1440],
                          pixelsBefore='a' * 64, pixelsAfter='b' * 64,
                          changedColumns=12 * scale, changedRows=4 * scale))
    return dict(steps=steps, pid=54, surface='10', toplevel='15', connectors=['left', 'right'],
                exitCode=0, settingsBefore='c' * 64, settingsAfter='c' * 64,
                inputs={'namespaces': dict.fromkeys(dpi.SPACES, 'outside')},
                namespaces=dict.fromkeys(dpi.SPACES, 'inside'))


class ObservationTests(unittest.TestCase):
    def test_round_trip_accepts_scaled_field_rounding_and_rendering_threshold(self):
        trial = receipt()
        trial['steps'][1]['field'] = [16, 215, 1608, 43]
        dpi.validate(trial)

    def test_rejects_lost_identity_focus_draft_and_insufficient_rendering(self):
        for key, invalid in [('pid', 55), ('surface', '11'), ('toplevel', '16'), ('connector', 'left'),
                             ('scale_120ths', 120), ('focused_wl_keyboards', []), ('focusedBefore', False),
                             ('focusedAfter', False), ('before', ''), ('after', 'mmmmmmmm'),
                             ('pixelsAfter', 'a' * 64), ('changedColumns', 23), ('changedRows', 7),
                             ('field', [8, 109, 804, 22]), ('monitorPixels', [1920, 1080]),
                             ('frame', {'pixels': [820, 630], 'viewport_logical': [820, 630]}),
                             ('frame', {'pixels': [820, 630], 'viewport_logical': [410, 315]})]:
            with self.subTest(key=key, invalid=invalid):
                trial = receipt()
                trial['steps'][1][key] = invalid
                with self.assertRaises(ValueError):
                    dpi.validate(trial)

    def test_rejects_partial_result_host_access_and_saved_changes(self):
        for mutate in [lambda r: r['steps'].pop(), lambda r: r.update(exitCode=1),
                       lambda r: r['namespaces'].update(net='outside'),
                       lambda r: r.update(settingsAfter='e' * 64)]:
            trial = receipt()
            mutate(trial)
            with self.assertRaises(ValueError):
                dpi.validate(trial)

    def test_rejects_recycled_wayland_ids(self):
        trace = ('xdg_wm_base#8.get_xdg_surface(new id xdg_surface#11, wl_surface#10)\n'
                 'xdg_surface#11.get_toplevel(new id xdg_toplevel#15)\n'
                 'xdg_toplevel#15.set_title("Immich Folder Watch")\n')
        self.assertEqual(dpi.toplevel(trace, '10'), '15')
        with self.assertRaises(ValueError):
            dpi.toplevel(trace, '1')
        for event in ('wl_surface#10.attach(nil, 0, 0)', 'wl_surface#10.destroy()',
                      'xdg_toplevel#15.destroy()', 'xdg_toplevel#15.destroy()\n' + trace):
            with self.assertRaises(ValueError):
                dpi.toplevel(trace + event, '10')

    def test_caret_alone_does_not_count_as_an_edit(self):
        from PIL import Image

        trial = receipt()
        step = trial['steps'][0]
        first = Image.new('RGB', (804, 22))
        second = first.copy()
        second.paste('white', (10, 0, 11, 22))
        step.update(dpi.changes(first, second))
        self.assertEqual((step['changedColumns'], step['changedRows']), (1, 22))
        with self.assertRaises(ValueError):
            dpi.validate(trial)

    def test_client_must_fit_inside_captured_monitor(self):
        from PIL import Image

        view = Image.new('RGB', (140, 90))
        view.paste('white', (20, 10, 120, 80))
        step = dict(frame={'pixels': [100, 70]}, field=[4, 10, 92, 12], monitorPixels=[140, 90])
        image, area = dpi.crop(view, step)
        self.assertEqual((image.size, area), ((92, 12), (24, 20, 116, 32)))
        step['frame']['pixels'][1] = 81
        with self.assertRaises(ValueError):
            dpi.crop(view, step)

    def test_pin_manifest_and_compiler_to_both_executables(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            revision = 'd' * 40
            (root / 'REVISION.txt').write_text(revision + '\n')
            files = {}
            for name in (dpi.EDITOR, dpi.WORKER):
                (root / name).write_bytes(name.encode())
                files[name] = {'sha256': dpi.digest(root / name)}
            (root / 'compiler.json').write_text(json.dumps(dict(revision=revision, profile='release',
                                                              target='x86_64-unknown-linux-gnu', executables=files)))

            def manifest():
                lines = [dpi.digest(p) + '  ' + p.name for p in root.iterdir() if p.name != 'SHA256SUMS']
                (root / 'SHA256SUMS').write_text('\n'.join(lines) + '\n')

            manifest()
            self.assertEqual(dpi.inputs(root, revision)['revision'], revision)
            with self.assertRaises(ValueError):
                dpi.inputs(root, 'c' * 40)
            (root / dpi.WORKER).write_text('different')
            manifest()
            with self.assertRaises(ValueError):
                dpi.inputs(root, revision)
            (root / dpi.WORKER).write_text(dpi.WORKER)
            with self.assertRaises(ValueError):
                dpi.inputs(root, revision)


if __name__ == '__main__':
    unittest.main()

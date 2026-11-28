"""Portable checks for the physical foreground at a refused installed WPF Quit."""
from itertools import count
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from shared import write
import quit_hit


class PhysicalQuitHitTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / 'quit-menu.json'
        self.target = quit_hit.identity(90, 20, 21)
        self.row = dict(primary=dict(pid=11, created=123), root=dict(hwnd=70, pid=11, tid=13),
                        quit=dict(receiver=80, tid=13, issuedQpc=900), defaultSession=2)
        self.rect = dict(left=-20, top=11, right=1008, bottom=732)
        self.menu = dict(status='incomplete', stage='anchor-before', sourceSha256=quit_hit.QUIT_SOURCE,
                         pid=11, tid=13, created=123, root=70, receiver=80,
                         diagnostic=dict(root=quit_hit.identity(70, 11, 13), foreground=self.target),
                         anchor=dict(dpiContext='per-monitor-v2', before=self.target, point=dict(x=237, y=191),
                                     clientRect=self.rect, cursor=None, physicalCursor=None, after=None,
                                     probes=[self.target] * 16))
        self.desk = desk = Mock(spec_set=['awareness', 'visible', 'iconic', 'owner', 'ancestor', 'pid_session',
                                          'point_window', 'foreground', 'window', 'client_rect', 'to_screen'])
        desk.awareness.side_effect = lambda value: 18 if value == -4 else -4
        desk.visible.return_value, desk.iconic.return_value = True, False
        def owner(hwnd, pid):
            pid._obj.value = 11 if hwnd == 70 else 20
            return 13 if hwnd == 70 else 21
        desk.owner.side_effect = owner
        desk.ancestor.side_effect = lambda hwnd, _kind: hwnd
        desk.pid_session.return_value = 2
        def client(hwnd, rect):
            rect._obj.right, rect._obj.bottom = 1028, 721
            return True
        def screen(hwnd, point):
            point._obj.x -= 20
            point._obj.y += 11
            return True
        desk.client_rect.side_effect, desk.to_screen.side_effect = client, screen
        desk.point_window.side_effect = lambda p: 90 if (p.x, p.y) == (237, 191) else 0
        desk.foreground.return_value = 90
        desk.window.return_value = {'pid': 20, 'tid': 21, 'class': 'Covered', 'executable': 'Cover.exe',
                                    'rect': [-32, 0, 1090, 765]}
        self.samples = SimpleNamespace(row=self.row, api=SimpleNamespace(clock=count(1000).__next__),
                                       original_failure=Mock(return_value=None), session=2, desk=desk)

    def record(self):
        write(self.path, self.menu)
        quit_hit.record(self.samples, self.path)
        return quit_hit.replay(self.row, self.menu)

    def test_metadata_read_only_while_live_foreground_matches_the_original_hits(self):
        observed = self.record()
        self.assertEqual(observed['status'], 'observed')
        self.assertEqual(observed['foreground'], {'class': 'Covered', 'basename': 'Cover.exe', 'desktop': 'Default',
                                                 'session': 2, 'bounds': [-32, 0, 1090, 765]})
        self.desk.window.assert_called_once_with(90)
        self.assertEqual([call.args for call in self.desk.awareness.call_args_list], [(-4,), (18,)])
        for changed in ({'after': {**observed['after'], 'foreground': 71}},
                        {'foreground': {**observed['foreground'], 'pid': 20}},
                        {'foreground': {**observed['foreground'], 'basename': r'C:\path\Cover.exe'}}):
            with self.subTest(changed=changed), patch.dict(observed, changed), self.assertRaises(ValueError):
                quit_hit.replay(self.row, self.menu)

    def test_contradictory_original_refusal_stops_before_any_window_read(self):
        for section, mutation in [('anchor', {'probes': [self.target] * 15}),
                                  ('anchor', {'before': {**self.target, 'rootTid': 3}}),
                                  ('anchor', {'point': {'x': 237, 'y': 192}}),
                                  ('anchor', {'cursor': {'x': 1, 'y': 1}}),
                                  ('diagnostic', {'foreground': quit_hit.identity(90, 20, 23)})]:
            with self.subTest(mutation=mutation), patch.dict(self.menu[section], mutation):
                self.assertEqual(self.record()['status'], 'unavailable')
                self.desk.window.assert_not_called()
                self.desk.awareness.assert_not_called()

    def test_current_owner_and_process_session_must_still_match(self):
        for method, side_effect, reason in [('pid_session', lambda pid: 2 if pid == 11 else {'win32Error': 5}, 'win32Error'),
                                           ('foreground', lambda: 99, 'GetForegroundWindow'),
                                           ('ancestor', lambda hwnd, _kind: 0 if hwnd == 90 else hwnd, 'GetAncestor'),
                                           ('point_window', lambda p: 72, 'WindowFromPoint')]:
            with self.subTest(method=method), patch.object(self.desk, method, side_effect=side_effect):
                result = self.record()
                self.assertIn(reason, result['reason'])
                self.desk.window.assert_not_called()
        with patch.object(self.samples, 'original_failure', return_value='The active unlocked console changed'):
            self.assertIn('active unlocked', self.record()['reason'])
            self.desk.window.assert_not_called()

    def test_switch_during_read_discards_foreign_metadata_and_restores_dpi_context(self):
        self.desk.foreground.side_effect = [90, 70]
        result = self.record()
        self.assertIn('after the metadata read', result['reason'])
        self.assertNotIn('foreground', result)
        self.desk.awareness.assert_called_with(18)
        self.desk.window.assert_called_once_with(90)

    def test_process_name_permission_error_preserves_bounds_and_class(self):
        self.desk.window.return_value['executable'] = {'win32Error': 5}
        result = self.record()
        self.assertEqual(result['foreground']['basename'], {'win32Error': 5})
        self.assertEqual(result['foreground']['class'], 'Covered')
        self.assertNotIn('method', self.row['quit'])

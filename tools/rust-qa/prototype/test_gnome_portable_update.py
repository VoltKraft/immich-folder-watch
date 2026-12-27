"""Synthetic AT-SPI login transitions without an application or desktop."""
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from gnome_portable_update import START_AT_LOGIN, disable_login_once


class StaleControl(Exception):
    pass


def box(*, pid=42, checked=True, enabled=True, action='click'):
    states = {'checked': checked, 'enabled': enabled}
    return SimpleNamespace(get_role_name=lambda: 'check box', get_name=lambda: START_AT_LOGIN,
                           get_process_id=lambda: pid, action=action,
                           get_state_set=lambda: SimpleNamespace(contains=states.get))


class LoginTransition(unittest.TestCase):
    def setUp(self):
        self.app = SimpleNamespace(pid=42)
        self.entry = Mock()
        self.entry.is_file.return_value = self.entry.exists.return_value = True
        self.nodes = Mock()
        self.click = Mock(side_effect=self.disable)
        actions = SimpleNamespace(get_n_actions=lambda node: int(bool(node.action)),
                                  get_action_name=lambda node, index: node.action, do_action=self.click)
        atspi = SimpleNamespace(StateType=SimpleNamespace(CHECKED='checked', ENABLED='enabled'), Action=actions)
        self.ui = SimpleNamespace(Atspi=atspi, GLib=SimpleNamespace(Error=StaleControl),
                                  check_alive=Mock(), nodes=self.nodes, wait_for=self.wait)

    def wait(self, probe, timeout, message):
        self.assertEqual(timeout, 10)
        for _ in range(6):
            if result := probe():
                return result
        raise TimeoutError(message)

    def disable(self, node, index):
        self.entry.is_file.return_value = self.entry.exists.return_value = False
        return True

    def toggle(self):
        with patch.dict(sys.modules, import_desktop=self.ui):
            disable_login_once(self.app, 'old-editor.log', self.entry)

    def test_waits_for_current_action_and_both_confirmed_states(self):
        ready = box()
        self.ui.Atspi.Action.get_n_actions = Mock(side_effect=[StaleControl(), 0, 1, 1])
        self.nodes.side_effect = [[box(enabled=False)], [box()], [box(action=None)], [ready],
                                  [box(checked=False, enabled=False)], [box(checked=False)]]
        self.toggle()
        self.click.assert_called_once_with(ready, 0)
        self.assertEqual(self.nodes.call_count, 6)
        self.assertTrue(all(call.args == (42,) for call in self.nodes.call_args_list))

    def test_never_clicks_an_unconfirmed_or_ambiguous_control(self):
        for nodes in ([box(pid=41)], [box(checked=False)], [box(action='open')], [box(), box()]):
            with self.subTest(nodes=nodes), self.assertRaises(TimeoutError):
                self.nodes.return_value = nodes
                self.toggle()
        self.entry.is_file.return_value = False
        self.nodes.return_value = [box()]
        with self.assertRaises(TimeoutError):
            self.toggle()
        self.click.assert_not_called()

    def test_file_disappears_or_editor_changes_during_lookup(self):
        def replaced(pid):
            self.app.pid = 99
            return [box(pid=pid)]

        self.nodes.return_value = [box()]
        self.entry.is_file.side_effect = [True, False]
        with self.assertRaises(AssertionError):
            self.toggle()
        self.entry.is_file.side_effect = None
        self.nodes.side_effect = replaced
        with self.assertRaises(AssertionError):
            self.toggle()
        self.click.assert_not_called()

    def test_lost_reply_and_unconfirmed_disable_never_repeat_the_click(self):
        self.nodes.return_value = [box()]
        self.click.side_effect = StaleControl()
        with self.assertRaises(StaleControl):
            self.toggle()
        self.click.assert_called_once()
        self.click.reset_mock()
        self.click.side_effect = self.disable
        with self.assertRaises(TimeoutError):
            self.toggle()
        self.click.assert_called_once()


if __name__ == '__main__':
    unittest.main()

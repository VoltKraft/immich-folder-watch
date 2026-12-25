"""Check the portal peer with real variants and no desktop, bus or worker."""
from pathlib import Path
import sys
import time
import unittest
from unittest.mock import Mock, patch

if not sys.platform.startswith('linux'):
    raise unittest.SkipTest('Linux desktop observer')
try:
    from gi.repository import GLib
except ImportError:
    raise unittest.SkipTest('Requires PyGObject')

with patch.object(sys, 'path', [str(Path(__file__).resolve().parent), *sys.path]):
    import gnome_session_end as probe


class PortalTests(unittest.TestCase):
    sender = ':1.55'
    session = probe.PATH + '/session/1_55/monitor'

    def setUp(self):
        self.bus = Mock()
        self.reply = Mock()
        with patch.object(probe, 'private_bus', return_value=self.bus), patch.object(probe, 'call', return_value=(1,)):
            self.portal = probe.Portal(None, None)
        self.portal.app = Mock(pid=4321)

    def create(self, pid=4321):
        options = {'handle_token': GLib.Variant('s', 'check'), 'session_handle_token': GLib.Variant('s', 'monitor')}
        args = GLib.Variant('(sa{sv})', ('', options))
        with patch.object(probe, 'call', return_value=(pid,)):
            self.portal.receive(self.bus, self.sender, probe.PATH, probe.INHIBIT, 'CreateMonitor', args, self.reply)

    def test_refuses_a_direct_launch_or_an_inherited_home(self):
        for parent in (False, True):
            with self.subTest(parent=parent), patch.object(Path, 'samefile', return_value=parent), \
                    patch.dict(probe.os.environ, {'HOME': '/other'}, clear=True), self.assertRaises(AssertionError):
                probe.private_bus(None, Path('/trial'))

    def test_version_and_early_signals_use_the_two_distinct_tokens(self):
        prop = self.bus.register_object.call_args.args[3]()
        self.assertEqual((prop.get_type_string(), prop.unpack()), ('u', 3))
        order = []
        self.bus.emit_signal.side_effect = lambda *args: order.append(args)
        self.reply.return_value.side_effect = order.append
        self.create()
        self.assertIsNone(self.portal.error)
        response, initial, returned = order
        request = probe.PATH + '/request/1_55/check'
        self.assertEqual(response[:4], (self.sender, request, 'org.freedesktop.portal.Request', 'Response'))
        self.assertEqual(response[4].unpack(), (0, {'session_handle': self.session}))
        field = response[4].get_child_value(1).lookup_value('session_handle', None)
        self.assertEqual(field.get_type_string(), 's')
        self.assertEqual(initial[:4], (self.sender, probe.PATH, probe.INHIBIT, 'StateChanged'))
        self.assertEqual(initial[4].get_type_string(), '(oa{sv})')
        self.assertEqual(initial[4].unpack(), (self.session, {'session-state': 1}))
        self.assertEqual(returned.unpack(), (request,))

    def test_rejects_another_editor(self):
        self.create(pid=4322)
        self.assertIsInstance(self.portal.error, AssertionError)
        self.bus.emit_signal.assert_not_called()
        self.reply.return_dbus_error.assert_called_once()

    def test_only_the_monitored_client_and_session_can_acknowledge(self):
        self.create()
        self.portal.started = time.monotonic()
        self.portal.watcher = 42
        with patch.object(probe, 'exited', return_value=True) as exited:
            for sender, path in [(self.sender, self.session), (':1.66', self.session), (self.sender, '/other')]:
                self.portal.error = None
                self.portal.receive(self.bus, sender, probe.PATH, probe.INHIBIT, 'QueryEndResponse',
                                    GLib.Variant('(o)', (path,)), self.reply)
                self.assertEqual(self.portal.error is None, (sender, path) == (self.sender, self.session))
                self.assertEqual(len(self.portal.responses), 1)
            exited.assert_called_once_with(42)
        self.assertTrue(self.portal.responses[0]['workerExited'])


if __name__ == '__main__':
    unittest.main()

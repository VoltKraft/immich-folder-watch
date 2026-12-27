"""Check the rapid-activation driver without a desktop, bus or process signals."""
from contextlib import ExitStack
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import gnome_rapid_activation as rapid


class ProbeTest(unittest.TestCase):
    def test_replacement(self):
        def event(action, surface):
            return dict(event=action, surface=surface)

        mapped = event('map', '22')
        hidden = event('unmap', '22')
        new = event('map', '31')
        self.assertTrue(rapid.replacement([mapped, hidden, new]))
        self.assertTrue(rapid.replacement([mapped, hidden, mapped]))
        self.assertTrue(rapid.replacement([mapped, new, hidden]))
        self.assertFalse(rapid.replacement([mapped]))
        self.assertFalse(rapid.replacement([mapped, hidden]))
        self.assertFalse(rapid.replacement([mapped, new, event('unmap', '31')]))
        self.assertFalse(rapid.replacement([mapped, hidden, new, hidden]))

    def run_pair(self, target=42, changed=False, rejected=False):
        bus = Mock()
        app = SimpleNamespace(pid=42, poll=lambda: None)
        gio, glib = Mock(), Mock()
        glib.MainContext.default.return_value.pending.return_value = False
        glib.Variant.side_effect = lambda _, args: args
        glib.Error = ValueError
        self.actions = []
        self.signals = []
        replies = {'ListNames': ['io.github.voltkraft.ImmichFolderWatch.Prototype.p1'],
                   'GetNameOwner': ':1.23', 'GetConnectionUnixProcessID': target}

        def call_sync(dest, path, interface, method, *_):
            self.assertEqual(dest, rapid.DBUS)
            response = replies[method]
            if method == 'GetNameOwner' and self.actions:
                self.assertEqual(self.actions, ['close', 'open'])
                self.assertEqual(self.signals, [rapid.signal.SIGSTOP])
                response = ':1.24' if changed else response
            return SimpleNamespace(unpack=lambda: (response,))

        def call(dest, path, interface, method, params, *args):
            self.assertEqual((dest, path, interface, method), (':1.23', rapid.OBJECT, rapid.INTERFACE, 'ActivateAction'))
            self.actions.append(params[0])
            self.assertEqual(self.signals, [rapid.signal.SIGSTOP])
            complete, action = args[-2:]
            complete(bus, None, action)

        bus.call_sync.side_effect = call_sync
        bus.call.side_effect = call
        bus.call_finish.return_value.unpack.return_value = ()
        if rejected:
            bus.call_finish.side_effect = ValueError('rejected')

        def send(fd, sig):
            self.assertEqual(fd, 71)
            self.signals.append(sig)

        with ExitStack() as stack:
            stack.enter_context(patch.dict('sys.modules', desktop_input=SimpleNamespace(Gio=gio, GLib=glib)))
            system = stack.enter_context(patch.object(rapid, 'os'))
            system.pidfd_open.return_value = 71
            system.getpid.return_value = 41
            system.waitid.return_value = SimpleNamespace(si_code=system.CLD_STOPPED, si_status=rapid.signal.SIGSTOP)
            child = stack.enter_context(patch.object(rapid, 'Path')).return_value.__truediv__.return_value
            child.__truediv__.return_value.read_text.return_value = 'PPid:\t41\n'
            stack.enter_context(patch.object(rapid.signal, 'pidfd_send_signal', send))
            result = rapid.pair(bus, app, '/app/editor', lambda probe, *_: probe())
            system.pidfd_open.assert_called_once_with(42)
            system.close.assert_called_once_with(71)
            return result[1]

    def test_both_routed_before_resume(self):
        self.assertEqual(self.run_pair(), ':1.23')
        self.assertEqual(self.signals, [rapid.signal.SIGSTOP, rapid.signal.SIGCONT])
        self.assertEqual(self.actions, ['close', 'open'])

    def test_wrong_owner_never_signalled(self):
        with self.assertRaisesRegex(RuntimeError, 'not the private editor'):
            self.run_pair(target=43)
        self.assertFalse(self.signals)

    def test_owner_change_resumes_original(self):
        with self.assertRaisesRegex(RuntimeError, 'election changed'):
            self.run_pair(changed=True)
        self.assertEqual(self.signals, [rapid.signal.SIGSTOP, rapid.signal.SIGCONT])

    def test_rejected_action_fails_both_modes(self):
        with self.assertRaisesRegex(RuntimeError, 'Unsuccessful activation pair'):
            self.run_pair(rejected=True)
        self.assertEqual(self.signals, [rapid.signal.SIGSTOP, rapid.signal.SIGCONT])


if __name__ == '__main__':
    unittest.main()

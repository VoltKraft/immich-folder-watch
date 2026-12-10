"""Require a real second session and the named product refusal for the RDP guard trial."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import service_rdp


def observations():
    exe = r'C:\ifw-ui\Portable Rust Service\immich-folder-watch.exe'
    profile = r'C:\Users\ifw-ui\AppData\Local\immich-folder-watch-prototype'
    console = dict(sid='S-test', admin=False, explorer=11, session=1, protocol=0, state=0)
    remote = dict(console, session=3, protocol=2, explorer=27, migrationPid=44, migrationSession=3,
                  consoleStateDuringAttempt=0, consoleSession=1, consoleEditor=19, blockedByOpenEditor=True,
                  revision='revision', editorSha256='123', editor=exe, profile=profile, exit=1)
    baseline = {'loginCount': 0, r'active\config.yaml': '3a'*32, r'active\sync-state.db': 'c9'*32}
    check = dict(console=console, remote=remote, editorStillOpen=19, before=baseline, after=baseline.copy())
    enabled = dict(editorPid=19, editor=exe, otherSession=check)
    result = dict(firstStart=dict(enabled=enabled, defaultSelection=dict(path=profile)),
                  desktop=dict(migrated={'exit': 0}, repeat={'exit': 0}, transfer={'upload': 'one', 'restart': 'one'}))
    inputs = dict(revision='revision', files={'app/immich-folder-watch.exe': '123'})
    return inputs, console.copy(), result


class ServiceRdpTests(unittest.TestCase):
    def test_disconnect_always_fails_before_shutdown_and_stop_needs_a_guest_error(self):
        for code in (0, 131):
            self.assertIn(f'status {code}', service_rdp.failure_before_shutdown(code, False, False))
        self.assertIsNone(service_rdp.failure_before_shutdown(None, True, False))
        self.assertIsNone(service_rdp.failure_before_shutdown(None, False, True))
        self.assertIn('observer failure', service_rdp.failure_before_shutdown(None, True, True))

    def test_requires_concurrent_distinct_sessions_and_specific_refusal(self):
        inputs, console, result = observations()
        service_rdp.verify(inputs, console, result)
        for field, value in [('session', 1), ('protocol', 0), ('state', 4), ('consoleStateDuringAttempt', 4),
                             ('sid', 'S-other'), ('migrationSession', 1), ('exit', 0), ('blockedByOpenEditor', False),
                             ('editorSha256', 'other'), ('consoleEditor', 77)]:
            with self.subTest(field=field):
                changed = deepcopy(result)
                changed['firstStart']['enabled']['otherSession']['remote'][field] = value
                with self.assertRaises(AssertionError):
                    service_rdp.verify(inputs, console, changed)
        changed = deepcopy(result)
        changed['firstStart']['enabled']['otherSession']['after'][r'active\config.yaml'] = '00'*32
        with self.assertRaises(AssertionError):
            service_rdp.verify(inputs, console, changed)

    def test_password_only_reaches_stdin_and_listener_is_removed(self):
        from unittest.mock import Mock
        monitor = Mock()
        desktop = {'rdpCertificateSha256': 'ce' * 32}
        with tempfile.TemporaryDirectory() as temp, patch.object(service_rdp, 'forward', return_value=49519), \
                patch.object(service_rdp.shutil, 'which', return_value='/usr/bin/sdl-freerdp'), \
                patch.object(service_rdp.subprocess, 'Popen') as launch:
            proc = launch.return_value.__enter__.return_value
            proc.poll.return_value = None
            with service_rdp.client(monitor, Path(temp), desktop, 'synthetic-password') as child:
                self.assertIs(child, proc)
                proc.stdin.write.assert_called_once_with(b'synthetic-password\n')
                args, options = launch.call_args
                self.assertNotIn('synthetic-password', str(args) + str(options))
                self.assertIn('/cert:fingerprint:sha256:' + 'ce' * 32, args[0])
                self.assertIn('-clipboard', args[0])
                self.assertFalse(any(value.startswith('/drive:') for value in args[0]))
            proc.terminate.assert_called_once()
            monitor.call.assert_called_once_with('human-monitor-command', {'command-line': 'hostfwd_remove ifwrdp tcp:127.0.0.1:49519'})

    def test_forward_requires_qemu_to_own_the_exact_loopback_endpoint(self):
        class Monitor:
            def __init__(self, address):
                self.address = address
                self.commands = []

            def call(self, cmd, args):
                self.commands.append((cmd, args['command-line']))
                if args['command-line'] == 'info usernet':
                    return f'TCP[HOST_FORWARD] 11 {self.address} 49519 10.0.2.15 3389 0 0'
                return ''

        with patch.object(service_rdp.socket, 'socket') as listener:
            listener.return_value.__enter__.return_value.getsockname.return_value = ('127.0.0.1', 49519)
            success = Monitor('127.0.0.1')
            self.assertEqual(service_rdp.forward(success), 49519)
            self.assertEqual(success.commands[0][1], 'hostfwd_add ifwrdp tcp:127.0.0.1:49519-10.0.2.15:3389')
            with self.assertRaises(RuntimeError):
                service_rdp.forward(Monitor('0.0.0.0'))


if __name__ == '__main__':
    unittest.main()

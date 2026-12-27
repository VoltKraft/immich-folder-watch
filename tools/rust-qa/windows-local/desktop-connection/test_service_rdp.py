"""Require a real second session and the named product refusal for the RDP guard trial."""
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import service_rdp
import service_rdp_workers as workers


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
    imported = profile.replace('prototype', 'imported')
    selection = '8e'*32
    result['desktop'].update(destination=imported, selection=dict(path=imported, selection=selection))
    inputs = dict(revision='revision', files={'app/immich-folder-watch.exe': '123',
                  'app/immich-folder-watch-worker.exe': '03'*32}, msiBuildInputs={'service_rdp_workers.py': '4f'*32})
    def held(pid, session):
        return dict(pid=pid, session=session, unchanged=1, exit=0, held=[33, 33], released=[0, 0])
    def denied(pid, session):
        return dict(pid=pid, session=session, busy=True, exit=1, before=[33, 33], after=[33, 33])
    result['desktop']['transfer']['writerHandover'] = dict(
        binding=dict(profile=imported, selection=selection, revision='revision', workerSha256='03'*32,
                     observerSha256='4f'*32, locks=['54f:77', '54f:78']),
        upload=held(101, 1), rdpDenied=denied(102, 3), rdp=held(103, 3),
        consoleDenied=denied(104, 1), restart=held(105, 1))
    return inputs, console.copy(), result


class ServiceRdpTests(unittest.TestCase):
    def test_worker_message_order_between_upload_and_restart(self):
        inputs, console, result = observations()
        evidence = result['desktop']['transfer']['writerHandover']
        main = workers.Console.__new__(workers.Console)
        main.evidence = {}
        peer = workers.Participant.__new__(workers.Participant)
        peer.argv, peer.env = ['observer'], {}
        def receive(party):
            return lambda tag, *args: workers.Participant.receive(party, tag, timeout=3)
        for party, sid, role in ((main, 1, 'consoleDenied'), (peer, 3, 'rdpDenied')):
            party.nonce, party.session = 'b'*32, sid
            party.receive = receive(party)
            party.bind = Mock(return_value=evidence['binding'])
            party.check = lambda held: [33, 33] if held else [0, 0]
            party.refuse = Mock(return_value=evidence[role])
        report = dict(unchanged=1, pending=0, failed=0, uploaded=0, downloaded=0)
        with tempfile.TemporaryDirectory() as tmp, patch.object(workers, 'WORK', Path(tmp)), \
                patch.object(workers, 'session', side_effect=lambda pid: 3 if pid == 103 else 1), \
                patch.object(workers.subprocess, 'Popen') as launch, ThreadPoolExecutor(1) as pool:
            process = launch.return_value.__enter__.return_value
            process.pid, process.returncode = 103, 0
            process.poll.return_value = None
            process.stdout = io.BytesIO(json.dumps(report).encode())
            process.wait.return_value = 0
            remote = pool.submit(peer.peer)
            for phase, pid in (('upload', 101), ('restart', 105)):
                watcher = Mock(pid=pid)
                watcher.poll.return_value = None
                main.opened(phase, watcher, report)
                if phase == 'upload':
                    peer.refuse.assert_called_once()
                    launch.assert_not_called()
                watcher.returncode = 0
                main.stopped(phase, watcher)
                if phase == 'upload':
                    main.takeover()
                    remote.result(timeout=3)
                    main.refuse.assert_called_once()
                    process.stdin.write.assert_called_once_with(b'stop\n')
            self.assertEqual(main.evidence, evidence)
            service_rdp.verify(inputs, console, result)

    def test_worker_binding_live_lock_and_reacquisition_are_mandatory(self):
        inputs, console, result = observations()
        for role, name, wrong in (
                ('binding', 'locks', ['54f:77', '54f:77']), ('binding', 'profile', 'other'),
                ('binding', 'selection', '5c'*32), ('binding', 'workerSha256', '5c'*32),
                ('binding', 'observerSha256', '5c'*32), ('binding', 'revision', 'other'),
                ('upload', 'held', [0, 33]), ('upload', 'exit', 1), ('upload', 'session', 3),
                ('rdpDenied', 'exit', 0), ('rdpDenied', 'pid', 101), ('rdpDenied', 'busy', False),
                ('rdpDenied', 'after', [33, 0]), ('rdp', 'unchanged', 0), ('rdp', 'session', 1),
                ('rdp', 'released', [33, 0]), ('consoleDenied', 'session', 3),
                ('consoleDenied', 'before', [0, 33]), ('consoleDenied', 'exit', True),
                ('restart', 'held', [0, 0]), ('restart', 'released', [False, 0])):
            with self.subTest(role=role, key=name):
                changed = deepcopy(result)
                changed['desktop']['transfer']['writerHandover'][role][name] = wrong
                with self.assertRaises(AssertionError):
                    service_rdp.verify(inputs, console, changed)

    def test_historical_editor_only_guard_requires_explicit_legacy_replay(self):
        inputs, console, result = observations()
        del result['desktop']['transfer']['writerHandover']
        with self.assertRaises(KeyError):
            service_rdp.verify(inputs, console, result)
        with self.assertRaises(AssertionError):
            service_rdp.verify(inputs, console, result, legacy=True)
        del inputs['msiBuildInputs']['service_rdp_workers.py']
        service_rdp.verify(inputs, console, result, legacy=True)

    def test_lock_probe_rejects_replaced_entry_and_refusal_requires_specific_error(self):
        participant = workers.Participant.__new__(workers.Participant)
        participant.sessions = (1, 3)
        participant.paths = ('transfer', 'writer')
        participant.ids = ['5:11', '5:12']
        participant.session = 3
        participant.argv, participant.env = ['observer'], {}
        with patch.object(workers, 'active'), patch.object(workers, 'probe_lock',
                side_effect=[('5:11', 33), ('5:22', 33)]):
            with self.assertRaises(RuntimeError):
                participant.check(True)
        with patch.object(participant, 'check', return_value=[33, 33]), \
                patch.object(workers, 'session', return_value=3), patch.object(workers.subprocess, 'Popen') as launch:
            proc = launch.return_value.__enter__.return_value
            proc.pid = 42
            proc.wait.return_value = 1
            proc.communicate.return_value = (b'', b'{"error":"operation would block"}')
            self.assertTrue(participant.refuse()['busy'])
            proc.communicate.return_value = (b'', b'{"error":"access denied"}')
            with self.assertRaisesRegex(RuntimeError, 'transfer lock refusal'):
                participant.refuse()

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

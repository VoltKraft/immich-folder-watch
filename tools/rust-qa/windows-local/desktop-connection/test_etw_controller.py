"""Portable controller tests use in-memory channels and synthetic recorder output only."""
from collections import Counter
from contextlib import nullcontext
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

from product_budget import etw_client as client, etw_controller as controller


HERE = Path(__file__).parent
TAG = 'a' * 32
NONCE = 'b' * 64
MEDIA = rf'C:\ifw-ui\ifw-rw02-{TAG}\files'


class EtwController(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(controller, 'ROOT', self.home))
        self.enterContext(patch.object(client, 'ROOT', self.home))

    def test_pinned_observers_match_historical_receipt(self):
        names = runpy.run_path(str(HERE.parent/'performance_guest.py'))['OBSERVER_INPUTS']
        self.assertEqual(controller.PINS, {name: row['sha256'] for name, row in names.items()})

    def test_rejects_other_commands_processes_and_paths(self):
        for command in ('stop', 'wpf 0 '+TAG, 'rust 4294967296 '+TAG, 'rust 1 '+MEDIA, 'wpf 1',
                        'rust 7 '+TAG+'x', 'present 8 '+TAG, 'present 8 --stop-owned', 'present -7'):
            with self.subTest(command=command), self.assertRaises(RuntimeError):
                controller.request(command)
        for kind, path in (('rust', controller.WORKER), ('present', controller.GUI),
                           ('wpf', controller.WPF + '.tmp'), ('present', controller.WORKER)):
            with self.subTest(kind=kind, path=path), self.assertRaises(RuntimeError):
                controller.admit(Counter(), kind, path)
        counts = Counter()
        for kind, path in (('wpf', controller.WPF), ('present', controller.WPF),
                           ('present', controller.GUI), ('rust', controller.WORKER)):
            for _ in range(3):
                controller.admit(counts, kind, path)
            with self.assertRaises(RuntimeError):
                controller.admit(counts, kind, path)
        self.assertEqual(sum(counts.values()), 12)

    def test_only_complete_reference_sets_can_switch_to_rust(self):
        counts = Counter({('wpf', 'present'): 3})
        for scans in (1, 2):
            with self.assertRaises(RuntimeError):
                controller.admit(counts + Counter({('wpf', 'wpf'): scans}), 'present', controller.GUI)
        for _ in range(3):
            controller.admit(counts, 'present', controller.GUI)
        for kind, image in (('rust', controller.WORKER), ('wpf', controller.WPF)):
            with self.assertRaises(RuntimeError):
                controller.admit(counts, kind, image)

    def test_controller_rechecks_the_held_process_token_and_active_session(self):
        windows = Mock()
        kernel = windows.kernel32
        kernel.OpenProcess.return_value = 112
        kernel.WTSGetActiveConsoleSessionId.return_value = 4
        kernel.WaitForSingleObject.return_value = 258
        with patch.object(controller.c, 'windll', windows, create=True), \
                patch.object(controller, 'session', return_value=4) as session, \
                patch.object(controller, 'token', return_value=('fixture', False)) as token:
            with controller.subject(112, 'fixture') as (_, check):
                kernel.OpenProcess.assert_called_once_with(0x101000, False, 112)
                for identity in [('SYSTEM', True), ('fixture', True), ('other', False)]:
                    token.return_value = identity
                    with self.assertRaises(RuntimeError):
                        check()
                token.return_value = ('fixture', False)
                session.return_value = 3
                with self.assertRaises(RuntimeError):
                    check()
                session.return_value = 4
                kernel.WaitForSingleObject.return_value = 0
                with self.assertRaises(RuntimeError):
                    check()
            kernel.CloseHandle.assert_called_once()

    def test_only_the_controller_selects_names_and_paths(self):
        for kind in ('wpf', 'rust', 'present'):
            label = 'present' if kind == 'present' else 'files'
            command = kind + ' 22' + ('' if label == 'present' else ' '+TAG)
            args = controller.request(command)
            folder = self.home/('c'*32)
            argv, etl, name, ready = controller.capture(*args, folder)
            if label == 'present':
                self.assertEqual(argv, [self.home/'present.exe', '22', folder/'subject.etl', 'IFW-RW02-'+folder.name])
                self.assertEqual(ready, 'READY')
            else:
                self.assertEqual(argv, [self.home/'file-observer.exe', '22', 'IFW-Files-'+folder.name,
                                        folder/'files.etl', MEDIA, kind])
                self.assertEqual(ready, 'READY 22 '+kind)
            self.assertEqual(etl.parent, folder)
            self.assertTrue(name.endswith(folder.name))

    def fake_recorder(self, log, code=0):
        proc = Mock(returncode=code)
        proc.poll.return_value = code

        def launch(argv, *, cwd, stdin, stdout, stderr):
            self.assertEqual(cwd.parent, self.home)
            self.assertEqual(argv[0], self.home/'present.exe')
            self.assertEqual(argv[2], cwd/'subject.etl')
            argv[2].write_bytes(b'ETL')
            stdout.write(log)
            stdout.flush()
            return proc
        self.enterContext(patch.object(controller.subprocess, 'Popen', side_effect=launch))
        confirm = self.enterContext(patch.object(controller.subprocess, 'run'))
        self.enterContext(patch.object(controller, 'subject', return_value=nullcontext((controller.WPF, Mock()))))
        return proc, confirm

    def serve(self, text):
        stream = Mock(readline=io.BytesIO(text.encode()).readline)
        controller.serve(stream, NONCE, 'synthetic SID')
        return [args.args[0].strip() for args in stream.write.call_args_list]

    def test_ready_then_finish_then_release(self):
        proc, confirm = self.fake_recorder(b'READY\r\nCOMPLETE\r\n')
        replies = self.serve(f'OPEN {NONCE}\npresent 112\nFINISH\nRELEASE\nCLOSE\n')
        self.assertEqual(replies[:2]+replies[3:], [b'OPEN', b'READY', b'RELEASED', b'CLOSED'])
        self.assertRegex(replies[2], rb'^[0-9a-f]{32}$')
        proc.stdin.close.assert_called_once()
        proc.wait.assert_called_once_with(timeout=240)
        folder = self.home/replies[2].decode()
        self.assertEqual(confirm.call_args.args[0],
                         [self.home/'present.exe', '--stop-owned', folder/'subject.etl', 'IFW-RW02-'+folder.name])
        self.assertEqual(list(self.home.iterdir()), [])

    def test_failed_inventory_stops_and_releases_before_close(self):
        folder = self.home/TAG
        folder.mkdir()
        (folder/'output.log').write_bytes(b'READY 42 wpf\r\nCOMPLETE\r\n')
        (folder/'files.etl').write_bytes(b'ETL')
        stream = io.BytesIO(f'READY\n{TAG}\nRELEASED\nCLOSED\n'.encode())
        wire, diagnostic = Mock(), Mock()
        with patch.object(client, 'SESSION', (wire, stream)):
            with self.assertRaisesRegex(TimeoutError, 'inventory'):
                with client.recording('wpf', 42, self.home, MEDIA, diagnostics=diagnostic):
                    raise TimeoutError('inventory')
            diagnostic.assert_called_once_with(folder/'files.etl')
            client.close()
        self.assertEqual([call.args[0] for call in wire.sendall.call_args_list],
                         [f'wpf 42 {TAG}\n'.encode(), b'FINISH\n', b'RELEASE\n', b'CLOSE\n'])

    def test_failed_decoder_releases_the_completed_trace_without_a_second_stop(self):
        stop, release, diagnostic = Mock(return_value=self.home/'trace'), Mock(), Mock()
        with patch.object(client, 'start', return_value=stop), patch.object(client, 'release', release):
            with self.assertRaisesRegex(ValueError, 'decoder'):
                with client.recording('rust', 42, self.home, MEDIA, diagnostics=diagnostic) as finish:
                    finish()
                    raise ValueError('decoder')
        stop.assert_called_once_with()
        release.assert_called_once_with()
        diagnostic.assert_not_called()

    def test_trace_loss_preserves_native_numeric_diagnosis_without_publication(self):
        self.fake_recorder(b'READY\r\nTRACE_ERROR 0 0 1 4\r\n', 4)
        with self.assertRaisesRegex(RuntimeError, 'exit=4 bytes=3 TRACE_ERROR 0 0 1 4'):
            self.serve(f'OPEN {NONCE}\npresent 112\nFINISH\n')
        self.assertEqual(list(self.home.iterdir()), [])

    def test_disconnect_and_invalid_requests_drain_without_publication(self):
        _, confirm = self.fake_recorder(b'READY\nCOMPLETE\n')
        for message in ('OPEN invalid\n', 'x'*128+'\n'):
            with self.assertRaises(RuntimeError):
                self.serve(message)
        confirm.assert_not_called()
        for ending in ('', 'START\n', 'FINISH\n', 'FINISH\nCLOSE\n'):
            with self.assertRaises(RuntimeError):
                self.serve(f'OPEN {NONCE}\npresent 112\n'+ending)
            self.assertEqual(list(self.home.iterdir()), [])
        self.assertEqual(confirm.call_count, 4)

    def test_start_error_does_not_stop_a_foreign_trace(self):
        _, confirm = self.fake_recorder(b'START_ERROR 5\r\n', 3)
        with self.assertRaisesRegex(RuntimeError, 'No ETW admission'):
            self.serve(f'OPEN {NONCE}\npresent 112\n')
        confirm.assert_not_called()
        self.assertEqual(list(self.home.iterdir()), [])

    def test_unconfirmed_stop_and_incomplete_decode_never_publish(self):
        _, confirm = self.fake_recorder(b'READY\n')
        with self.assertRaisesRegex(RuntimeError, 'Incomplete ETW log'):
            self.serve(f'OPEN {NONCE}\npresent 112\nFINISH\n')
        confirm.side_effect = subprocess.TimeoutExpired('stop', 15)
        with self.assertRaises(subprocess.TimeoutExpired):
            self.serve(f'OPEN {NONCE}\npresent 112\nFINISH\n')
        self.assertEqual(list(self.home.iterdir()), [])

    def test_client_only_transmits_the_corpus_id_and_receives_protected_files(self):
        marker = dict(nonce=NONCE, port=42000, controllerSid='S-1-5-18', session=0, observers=controller.PINS)
        (self.home/'ready.json').write_text(json.dumps(marker))
        folder = self.home/TAG
        folder.mkdir()
        (folder/'output.log').write_bytes(b'READY 42 rust\r\nCOMPLETE\r\n')
        (folder/'files.etl').write_bytes(b'ETL')
        wire = Mock()
        wire.makefile.return_value = io.BytesIO(f'OPEN\nREADY\n{TAG}\nRELEASED\nCLOSED\n'.encode())
        with patch.object(client, 'SESSION', None), patch.object(client.socket, 'create_connection', return_value=wire):
            info = client.connect()
            self.assertNotIn('nonce', info)
            self.assertNotIn('port', info)
            for media in ('', MEDIA+'\\other', MEDIA+'\n', 'D'+MEDIA[1:]):
                with self.assertRaises(RuntimeError):
                    client.start('rust', 42, self.home, media)
            finish = client.start('rust', 42, self.home, MEDIA)
            self.assertEqual(finish(), folder/'files.etl')
            self.assertEqual((self.home/'files.log').read_bytes(), (folder/'output.log').read_bytes())
            client.release()
            client.close()
            self.assertEqual([call.args[0] for call in wire.sendall.call_args_list],
                             [f'OPEN {NONCE}\n'.encode(), f'rust 42 {TAG}\n'.encode(),
                              b'FINISH\n', b'RELEASE\n', b'CLOSE\n'])

    @unittest.skipUnless(os.getenv('IFW_TEST_PWSH'), 'Local PowerShell parser required')
    def test_provisioning_and_console_script_syntax(self):
        for script in ('provision.ps1', 'session.ps1'):
            code = ("$e=$null; $null=[System.Management.Automation.Language.Parser]::ParseFile("
                    "$env:IFW_ETW_PS,[ref]$null,[ref]$e); if ($e) { throw $e }")
            subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command', code],
                           env={**os.environ, 'IFW_ETW_PS': str(HERE/script)}, check=True, timeout=20)


if __name__ == '__main__':
    unittest.main()

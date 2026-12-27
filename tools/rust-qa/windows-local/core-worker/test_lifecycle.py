"""Regression tests for interrupted guest setup and job submission."""
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import cleanup
import install
import trial


class CoreLifecycleTests(unittest.TestCase):
    def test_guest_shutdown_requires_the_acknowledgement_on_its_own_port(self):
        for response, accepted in [(b'IFW-CORE SHUTDOWN RECEIVED\n', True), (b'other\n', False), (b'', False)]:
            with self.subTest(response=response), patch('install.socket.socket') as opened:
                channel = opened.return_value.__enter__.return_value
                channel.makefile.return_value = io.BytesIO(response)
                self.assertEqual(install.request_guest_shutdown(Path('/tmp/test')), accepted)
                channel.connect.assert_called_once_with('/tmp/test/finish.sock')
                channel.sendall.assert_called_once_with(b'IFW-CORE SHUTDOWN\n')

    def test_partial_installations_release_the_selected_guest(self):
        for failure in ('start', 'Monitor'):
            with self.subTest(failure=failure), patch('sys.argv', ['install.py', '/tmp/ifw-core-example', __file__, __file__]), \
                    patch('install.prepare'), patch('signal.signal'), patch('install.start') as launch, \
                    patch('install.Monitor') as monitor, patch('install.stop_remaining') as stop:
                selected = launch if failure == 'start' else monitor
                selected.side_effect = RuntimeError(failure)
                with self.assertRaisesRegex(RuntimeError, failure):
                    install.main()
                stop.assert_called_once_with(Path('/tmp/ifw-core-example'))

    def test_job_without_its_own_exit_keeps_the_dvd(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'jobs').mkdir()
            dvdsum = 'e'*64
            (root/'insert').write_text(dvdsum)
            data = b'{"revision":"example"}'
            job = hashlib.sha256(data).hexdigest()
            (root/'jobs'/(dvdsum+'.json')).write_bytes(data)
            serial = root/'serial.log'
            for content in ['', 'IFW-CORE START ' + job, 'IFW-CORE EXIT ' + job + ' 0',
                            'IFW-CORE START ' + job + '\nIFW-CORE EXIT another-job 0']:
                with self.subTest(content=content), self.assertRaises(RuntimeError):
                    serial.write_text(content)
                    trial.current_job_finished(root)
            serial.write_text('IFW-CORE START ' + job + '\nIFW-CORE EXIT ' + job + ' 1\n')
            trial.current_job_finished(root)
            with serial.open('a') as log:
                log.write('IFW-CORE START ' + job + '\n')
            with self.assertRaises(RuntimeError):
                trial.current_job_finished(root)

    def test_early_failure_releases_only_the_receipted_directory(self):
        with tempfile.TemporaryDirectory() as prepared:
            outer = Path(prepared)
            slot = outer/'.local/share/ifw-qa/server2025-x64'
            self.assertFalse(slot.exists())
            out = outer/'evidence'
            # The cleanup routine only accepts a fresh, owner-private directory under tmpfs.
            with tempfile.TemporaryDirectory(prefix='ifw-core-test-', dir='/tmp') as tmp:
                root = Path(tmp)
                install.record_installation(root, 'a'*64, 'b'*64)
                with patch('pathlib.Path.home', return_value=outer), patch('sys.argv', ['cleanup.py', str(root), str(out)]), patch('builtins.print'):
                    cleanup.main()
                result = json.loads((out/'cleanup.json').read_bytes())
                self.assertEqual(result['missingObservations'], ['qmp.jsonl','resources.jsonl','serial.log'])
                self.assertEqual(result['installation']['isoSha256'], 'a'*64)
                self.assertTrue(result['temporaryTreeRemoved'])
                self.assertFalse(root.exists())
                self.assertEqual(slot.stat().st_mode & 0o777, 0o700)
                self.assertEqual((slot/'guest-slot.lock').stat().st_mode & 0o777, 0o600)

    def test_stale_pidfile_does_not_target_another_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'qemu.pid').write_text(str(os.getpid()))
            (root/'core.qcow2').touch()
            self.assertEqual(install.owned_pidfds(root), [])


if __name__ == '__main__':
    unittest.main()

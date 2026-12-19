"""Synthetic journal and Nautilus evidence. No bus, installation or shell required."""
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import installed_logs as qa


MESSAGE = 'Upload succeeded for /test/photo.jpg (Album: , AssetId: test).'
URI = 'file:///test/log%20folder'


def example():
    def process(pid):
        return dict(editor=pid, worker=pid+1, databaseInode=17)
    record = dict(MESSAGE='Worker[9] ' + MESSAGE, PRIORITY='6', _PID='101',
                  _MACHINE_ID='1'*32, SYSLOG_IDENTIFIER=qa.IDENTIFIER)
    return dict(uploads=1,
                journal=dict(control=True, socket=True, journalDirectoryVisible=False, process=process(100),
                             reopened=process(200), machineId='1'*32, fallback=False, entries=[record],
                             activity='2026-12-15 01:02:03.456 +00:00 [Information] Worker: ' + MESSAGE),
                fileManager=dict(executable='/usr/bin/nautilus', process=process(300),
                                 expected=URI, before=[], after=[URI]))


class InstalledLogs(unittest.TestCase):
    def test_require_the_directory_descriptor_and_nautilus_uri(self):
        send = ('method call destination=org.freedesktop.portal.Desktop serial=2 '
                'interface=org.freedesktop.portal.OpenURI; member=OpenFile\n'
                '   file descriptor\n     inode: 741\n     type: directory\n')
        opened = ('method call destination=org.gnome.Nautilus serial=3 '
                  'interface=org.freedesktop.Application; member=Open\n'
                  f'    string "{URI}"\n')
        trace = send + opened
        qa.check_open(trace, 741, URI)
        reply = 'method return reply_serial=2\n   object path "/request"\n'
        signal = f'signal member=Response\n   string "{URI}"\n'
        qa.check_open(send + reply + opened + signal, 741, URI)
        for invalid in (send, opened, opened+send, trace+opened, trace.replace('741', '7410'),
                        trace.replace('directory', 'regular file'), trace.replace(URI, URI+'/other'),
                        trace.replace(URI, '/other') + signal,
                        send.replace('inode: 741', 'inode: 740') + reply + '   inode: 741\n' + opened,
                        trace.replace('Nautilus', 'Other'), trace.replace('OpenFile', 'OpenURI')):
            with self.subTest(trace=invalid), self.assertRaises(AssertionError):
                qa.check_open(invalid, 741, URI)

    def test_default_and_immediate_control_do_not_sleep(self):
        entry = {}
        with patch.object(qa.time, 'sleep') as sleep, patch.object(qa, 'locations') as locations:
            qa.observe_delay(entry, None, None)
            self.assertEqual(entry, {})
            qa.observe_delay(entry, None, 0)
            self.assertIs(entry['settled'], False)
            self.assertGreaterEqual(entry['delayNs'], 0)
            sleep.assert_not_called()
            locations.assert_not_called()

    def test_measure_delay_and_check_for_an_early_window(self):
        with patch.object(qa.time, 'sleep') as sleep, patch.object(qa, 'locations', side_effect=[[], [URI]]), \
                patch.object(qa.time, 'monotonic_ns', side_effect=[5, 2_000_000_010] * 2):
            entry = {}
            qa.observe_delay(entry, None, 2)
            self.assertEqual(entry, dict(delayNs=2_000_000_005, afterDelay=[], settled=True))
            sleep.assert_called_once_with(2)
            early = {}
            with self.assertRaisesRegex(AssertionError, 'before the delayed click'):
                qa.observe_delay(early, None, 2)
            self.assertEqual(early['afterDelay'], [URI])
            self.assertNotIn('settled', early)

    def test_reject_short_wait(self):
        with patch.object(qa.time, 'sleep'), patch.object(qa.time, 'monotonic_ns', side_effect=[1, 2_000_000_000]):
            with self.assertRaises(AssertionError):
                qa.observe_delay({}, None, 2)

    def test_reject_delay_for_other_modes_or_unreviewed_values(self):
        runner = Path(__file__).resolve().parents[1]/'gnome_trial.py'
        for mode, delay in [('installed-tray', '0'), ('installed-logs', '1')]:
            # Missing bundle also prevents a desktop launch if option validation regresses.
            result = subprocess.run([sys.executable, '-IB', runner, '--mode', mode, '--output', '/qa',
                                     '--logs-delay', delay], capture_output=True, text=True, timeout=10)
            self.assertEqual(result.returncode, 2)
            self.assertIn('--logs-delay', result.stderr.splitlines()[-1])

    def test_accept_only_the_original_worker_transfer(self):
        report = example()
        qa.validate(report, MESSAGE)
        records = report['journal']['entries']
        for field in records[0]:
            changed = deepcopy(report)
            changed['journal']['entries'][0][field] = '201'
            with self.subTest(field=field), self.assertRaises(AssertionError):
                qa.validate(changed, MESSAGE)
        for entries in ([], records*2):
            report['journal']['entries'] = entries
            with self.assertRaises(AssertionError):
                qa.validate(report, MESSAGE)

    def test_reject_fallback_or_reused_session(self):
        for key in ('control', 'socket', 'journalDirectoryVisible', 'fallback'):
            data = example()
            data['journal'][key] = not data['journal'][key]
            with self.subTest(key=key), self.assertRaises(AssertionError):
                qa.validate(data, MESSAGE)
        for key in ('worker', 'editor', 'databaseInode'):
            data = example()
            data['journal']['reopened'][key] = 18 if key == 'databaseInode' else data['journal']['process'][key]
            with self.subTest(key=key), self.assertRaises(AssertionError):
                qa.validate(data, MESSAGE)

    def test_reject_wrong_location_or_preexisting_window(self):
        for key, value in (('before', [URI]), ('after', []), ('after', [URI+'/other']),
                           ('after', [URI, URI]), ('executable', '/usr/bin/other')):
            data = example()
            data['fileManager'][key] = value
            with self.subTest(key=key, value=value), self.assertRaises(AssertionError):
                qa.validate(data, MESSAGE)


if __name__ == '__main__':
    unittest.main()

"""Synthetic journal and Nautilus evidence. No bus, installation or shell required."""
from copy import deepcopy
from pathlib import Path
import sys
import unittest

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
        for invalid in (send, opened, opened+send, trace+opened, trace.replace('741', '7410'),
                        trace.replace('directory', 'regular file'), trace.replace(URI, URI+'/other'),
                        trace.replace('Nautilus', 'Other'), trace.replace('OpenFile', 'OpenURI')):
            with self.subTest(trace=invalid), self.assertRaises(AssertionError):
                qa.check_open(invalid, 741, URI)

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

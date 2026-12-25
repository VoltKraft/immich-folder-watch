"""Cross-check the two console logins and the request seen before Windows sign-out."""
import base64
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

import install
import snapshot_batch
import test_session_end
import verify_snapshot_batch


class ConsoleChange(unittest.TestCase):
    def test_isolated_console_still_requires_a_pre_login_snapshot(self):
        with self.assertRaisesRegex(ValueError, 'pre-login snapshot'):
            install.prepare(None, None, None, None, None, 'encrypted-local', 'session-end', None)

    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.root = Path(work.name)
        self.inputs, first, self.report = test_session_end.example()
        def desktop(login):
            return dict(user='ifw-ui', sid=login['sid'], administrator=False, fs='NTFS', label='IFWDesktop',
                        explorer=login['explorer'], session=login['session'], ntBuild=26100, runtimeSha256='c'*64,
                        runtimeVersion='14', edition='Server', preparationMediumAbsent=True, logonCleanup=True)
        request = dict(user='ifw-ui', sid=first['sid'], explorer=first['explorer'], heldSha256=self.report['heldSha256'])
        self.stats = dict(desktop=desktop(first), secondDesktop=desktop(self.report['secondLogin']), reloginRequested=request)
        self.raw = base64.b64encode(json.dumps(self.report).encode())

    def collect(self, stats):
        install.write_json(self.root/'relogin-requested.json', stats['reloginRequested'])
        install.write_json(self.root/'second-desktop.json', stats['secondDesktop'])
        install.save_result(self.root, self.inputs, stats, self.raw)
        return stats['uiResultAccepted']

    def test_two_matching_native_records_required_even_during_replay(self):
        self.assertIn('session-end', snapshot_batch.STANDARD_OBSERVERS)
        self.assertTrue(self.collect(self.stats))
        for filename in ('second-desktop.json', 'relogin-requested.json'):
            path = self.root/filename
            original = path.read_bytes()
            verify_snapshot_batch.native_result(self.root, self.inputs, self.stats, self.inputs)
            path.write_text('{}')
            with self.assertRaises(ValueError):
                verify_snapshot_batch.native_result(self.root, self.inputs, self.stats, self.inputs)
            path.write_bytes(original)

    def test_reject_wrong_user_shell_and_pending_request(self):
        for section, key, wrong in [('secondDesktop', 'user', 'other'), ('secondDesktop', 'explorer', 11),
                                    ('secondDesktop', 'administrator', True), ('secondDesktop', 'session', 9),
                                    ('secondDesktop', 'runtimeSha256', 'd'*64), ('reloginRequested', 'sid', 'other'),
                                    ('reloginRequested', 'heldSha256', 'b'*64)]:
            with self.subTest(section=section, key=key):
                stats = deepcopy(self.stats)
                stats[section][key] = wrong
                self.assertFalse(self.collect(stats))
                self.assertIn('productObserverError', stats)

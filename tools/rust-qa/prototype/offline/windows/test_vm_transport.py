"""Portable guest transport transcripts and failure controls, with no network or Windows calls."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import vm_transport as t


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.out = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.hashes = ['http', 'unit', 'probe']
        self.unit = b'test trial ... ok\r\ntest result: ok. 1 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;\r\n'
        for name in ('unit', 'http-unit'):
            (self.out / (name + '.txt')).write_bytes(self.unit)
        self.access = {k: dict(redirectConnected=False, requests=[], connections=0) for k in t.ACCESS}
        self.access['http-without-opt-in']['result'] = {'refused': 'Origin'}
        self.access['untrusted-tls']['clientHello'] = 3
        self.wire = {k: dict(event=True) for k in t.WIRE}
        for k in ('windows-system-proxy-empty', 'windows-system-proxy-invalid'):
            self.wire[k] = dict(selection='SystemProxy', originConnections=0, relayConnections=0)
        (self.out / 'sessions.txt').write_text(''.join(f'Passed {k}\n' for k in sorted(self.wire)))
        (self.out / 'access-check.txt').write_text('Passed 17 access-check cases\n')

    def check(self, **changes):
        def write(name, data):
            (self.out / (name + '.json')).write_text(json.dumps(data))
        common = dict(platform='Windows', machine='AMD64', probeSha256='probe')
        write('access-check', dict(common, cases=self.access))
        data = dict(common, cases=self.wire, redirectTargetCredentials=0, redirectTargetRequests=0)
        write('sessions', dict(data, **changes))
        return t.verify('transport', self.hashes, self.out)

    def test_complete(self):
        result = self.check()
        self.assertEqual((result['sessions'], result['accessChecks']), (53, 17))

    def test_incomplete_or_failed_case(self):
        for changes in [dict(machine='arm64'), dict(probeSha256='different'), dict(failure={}),
                        dict(redirectTargetCredentials=1), dict(redirectTargetRequests=1)]:
            with self.assertRaises(ValueError):
                self.check(**changes)
        self.wire['other'] = self.wire.pop('tls')
        with self.assertRaises(ValueError):
            self.check()

    def test_wrong_access_and_proxy_refusals(self):
        for case, key in [(self.access['untrusted-tls'], 'clientHello'),
                          (self.access['nonascii-key'], 'connections'),
                          (self.wire['windows-system-proxy-empty'], 'originConnections')]:
            with patch.dict(case, {key: 1}), self.assertRaises(ValueError):
                self.check()

    def test_unit_summary_requires_each_pass(self):
        for raw in [self.unit * 2, self.unit.replace(b'1 passed', b'2 passed'),
                    self.unit.replace(b'0 filtered', b'1 filtered')]:
            with self.assertRaises(ValueError):
                t.unit_passes(raw)

    def test_supervisor_restores_after_interrupted_child(self):
        connection = Mock()
        connection.settings.side_effect = [[1, None], [3, 'localhost'], None, [1, '']]
        with self.assertRaises(TimeoutError):
            t.supervised(connection, Mock(side_effect=TimeoutError))
        connection.settings.assert_any_call([1, None])
        connection.settings.side_effect = [[1], [3], None, [3]]
        with self.assertRaisesRegex(ValueError, 'restored'):
            t.supervised(connection, Mock())

    def test_two_cleanup_reports_and_pac_required(self):
        cases = {k: dict(event=True) for k in t.SYSTEM}
        cases['pac'] = dict(selection='AutomaticProxy', originConnections=0, relayConnections=0)
        for child, supervisor, connections in [(True, True, 0), (False, True, 0), (True, False, 0), (True, True, 1)]:
            cases['pac']['relayConnections'] = connections
            system = dict(probeSha256='probe', cases=cases, settingsRestored=child)
            (self.out / 'system-proxy.json').write_text(json.dumps(system))
            (self.out / 'supervisor.json').write_text(json.dumps(dict(settingsRestored=supervisor)))
            args = ('system-proxy', ['probe'], self.out)
            if child and supervisor and not connections:
                self.assertEqual(t.verify(*args)['systemProxyCases'], 17)
            else:
                with self.assertRaises(ValueError):
                    t.verify(*args)

    def test_checked_fixture_selects_the_same_windows_cases(self):
        # Observe the real case enumeration without starting a listener or a process.
        from collections import Counter
        from contextlib import nullcontext
        import runpy
        path = Path(t.__file__).resolve().parents[3] / 'realtime/verify.py'
        main = runpy.run_path(str(path))['main']
        redirect = Mock(counts=Counter(), errors=[])
        simulated = dict(peer=lambda *_: nullcontext(redirect), make_trust=lambda *_: ({}, {}),
                         run_scenario=lambda *_: {'simulated': True})
        output = self.out / 'selection.json'
        with (patch.dict(main.__globals__, **simulated), patch('platform.system', return_value='Windows'),
              patch('platform.platform', return_value='synthetic'), patch('builtins.print'),
              patch('sys.argv', ['verify.py', '--probe', str(path), '--output', str(output)])):
            main()
        self.assertEqual(set(json.loads(output.read_bytes())['cases']), t.WIRE)

    def test_driver_prepares_only_private_child_scripts(self):
        scripts = self.out / 'fixture'
        scripts.mkdir()
        for name in ('access_check.py', 'verify.py'):
            (scripts / name).write_text(
                "import sys, pathlib\nfrom sibling import VALUE\n"
                "assert sys.argv[1] == '--probe' and sys.argv[3] == '--output'\n"
                "pathlib.Path(sys.argv[4]).write_text(VALUE)\n")
        (scripts / 'sibling.py').write_text("VALUE='private'\n")
        original = t.subprocess.run
        def fake(command, **kwargs):
            if len(command) > 1:
                return original(command, **kwargs)
        output = self.out / 'observed'
        paths = [scripts / 'verify.py'] * 3
        with patch.object(t.subprocess, 'run', side_effect=fake), patch.object(t, 'verify'):
            t.run('transport', scripts, paths, output)
        for name in ('access-check.json', 'sessions.json'):
            self.assertEqual((output / name).read_text(), 'private')

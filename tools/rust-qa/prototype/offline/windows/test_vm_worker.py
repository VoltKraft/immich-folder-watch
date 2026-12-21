"""Portable controls for the optional cross-built worker and upgrade observations."""
import json
from pathlib import Path
from subprocess import CompletedProcess
import tempfile
import unittest
from unittest.mock import patch

import vm_worker as vm


def stop_case(name, stop):
    offline, replace, edit = vm.STOP[name]
    bodies = [b.decode() for b in stop['NEW']]
    if edit:
        bodies = [chr(65 + n) * len(value) for n, value in enumerate(bodies)]
    before = [[503 if offline else 201, bodies[0]]]
    rest = bodies[3:] if replace else bodies if offline else bodies[1:]
    return dict(firstObservation=dict(uploaded=0, failed=0, unchanged=1, pending=4), atStop=dict(pending=3, failed=int(offline), uploaded=int(not offline)),
                afterRestart=dict(pending=0, failed=0), firstExit=0, secondExit=0, beforeStopReturned=before,
                afterRestartRequests=[[201, value] for value in rest + [stop['LATER'].decode()]],
                allExpectedBytesReceivedOnce=True, baselineRequests=0, laterUploadObserved=True)


def pipe_case(name, editor):
    disconnect, blocked, closed = vm.PIPES[name]

    def snapshot(names, clock):
        rows = [[index, key, editor['IDS'][key], len(editor['FILES'][key]), 0, 0]
                for index, key in enumerate(names, 1)]
        return dict(rows=rows, posts=names, clocks=[clock])

    before = snapshot(['held.png'], '2026-01-01T10:00:00Z')
    after = snapshot(['held.png', 'late.png'], '2026-01-01T10:00:01Z')
    return dict(stdoutClosed=disconnect, logBlocked=blocked, stderrClosed=closed, logDiagnostic=blocked and not closed,
                brokenPipe=False, stderrBytes=None if closed else 12, nativeWatchSources=1, stopBeforeReply='EOF', watchExit=0,
                passed=True, afterExit=before, firstRestart=after, secondRestart=after, restartUploads=[1, 0])


class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        editor, stop = vm.observers()
        self.report = self.base / 'worker.json'
        self.record = dict(workerSha256=vm.WORKER, upgradeSha256=vm.UPGRADE, sources=dict(vm.SOURCES),
                           observerSha256=vm.digest(Path(vm.__file__)),
                           stop={name: stop_case(name, stop) for name in vm.STOP},
                           pipes={name: pipe_case(name, editor) for name in vm.PIPES},
                           upgrade={name: dict(exit=1, stdout='', stderr=(
                               vm.REFUSAL if name in ('ordinary', 'rollback') else vm.USAGE) + '\n')
                                    for name in vm.CONTROL})

    def replay(self):
        self.report.write_text(json.dumps(self.record))
        return vm.verify(vm.WORKER, vm.UPGRADE, self.base)

    def test_complete_replay_without_execution(self):
        with patch('subprocess.Popen') as child:
            summary = self.replay()
        child.assert_not_called()
        self.assertEqual(summary['reportSha256'], vm.digest(self.report))
        self.assertEqual((summary['stopCases'], summary['disconnectCases'], summary['upgradeRefusals']), (4, 4, 6))

    def test_hosted_run_stops_before_reading_executables(self):
        with patch.dict(vm.os.environ, GITHUB_ACTIONS='true'), self.assertRaisesRegex(ValueError, 'Local QA'):
            vm.run(None, None, self.base / 'new')
        self.assertFalse((self.base / 'new').exists())

    def test_wrong_inputs_and_missing_case(self):
        with self.assertRaisesRegex(ValueError, 'binaries'):
            vm.verify(vm.UPGRADE, vm.WORKER, self.base)
        for group, key in [('pipes', 'allPipes'), ('stop', 'batch'), ('sources', 'worker_flow.py')]:
            section = self.record[group]
            old = section.pop(key)
            with self.assertRaisesRegex(ValueError, 'trial'):
                self.replay()
            section[key] = old

    def test_unbound_client_has_no_package_and_cannot_claim_success(self):
        client = self.base / 'fake.exe'

        def fake(command, **opts):
            self.assertEqual(command[0], client)
            self.assertEqual(opts['cwd'], self.base)
            path = str(self.base / 'inert.msi')
            if path in command:
                self.assertEqual(Path(path).read_bytes(), b'synthetic non-package')
            line = vm.REFUSAL if command[-1] == path else vm.USAGE
            return CompletedProcess(command, 1, b'', (line + '\r\n').encode())

        with patch('subprocess.run', side_effect=fake) as run:
            self.record['upgrade'] = vm._refusals(client, self.base)
            self.assertEqual(run.call_count, 6)
        self.replay()
        self.record['upgrade']['ordinary']['exit'] = 0
        with self.assertRaisesRegex(ValueError, 'refusal'):
            self.replay()

    def test_client_diagnostic_failure_stops_immediately(self):
        with patch('subprocess.run', return_value=CompletedProcess([], 1, b'', b'Wrong message')) as child:
            with self.assertRaisesRegex(ValueError, 'refusal'):
                vm._refusals(self.base / 'hidden.exe', self.base)
        self.assertEqual(child.call_count, 1)

    def test_stop_must_exit_cleanly_even_at_unavailable_peer(self):
        self.record['stop']['temporarilyUnavailable']['firstExit'] = 1
        with self.assertRaisesRegex(ValueError, 'clean stop'):
            self.replay()

    def test_old_bytes_and_duplicates_cannot_pass_summary(self):
        for key in vm.STOP:
            after = self.record['stop'][key]['afterRestartRequests']
            after.insert(0, [201, 'new while watching 0'])
            with self.assertRaisesRegex(ValueError, 'upload bytes'):
                self.replay()
            after.pop(0)

    def test_held_upload_requires_late_row_and_stable_clock(self):
        self.record['pipes']['bothPipes']['afterExit']['clocks'] = ['2026-01-01T10:00:01Z']
        with self.assertRaisesRegex(ValueError, 'durable'):
            self.replay()

    def test_restart_cannot_repeat_an_upload(self):
        self.record['pipes']['allPipes']['restartUploads'] = [1, 1]
        with self.assertRaisesRegex(ValueError, 'durable'):
            self.replay()

    def test_log_control_and_ping_closure_are_mandatory(self):
        for name, field in [('logControl', 'logDiagnostic'), ('stdinOnly', 'stopBeforeReply')]:
            record = self.record['pipes'][name]
            original = record[field]
            record[field] = False
            with self.assertRaisesRegex(ValueError, 'control'):
                self.replay()
            record[field] = original

"""Replay the COM1 evidence on any host, without native processes or network access."""
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


O = SimpleNamespace(**runpy.run_path(str(Path(__file__).with_name('observer.py'))))
POLICY = O.rules()
HZ = 10_000_000
PAIR = {O.GUI: '1' * 64, O.WORKER: '2' * 64}
INPUTS = dict(trial='product-budget', revision='3' * 40, packageSha256='4' * 64,
              files={'app/' + name: value for name, value in PAIR.items()})
DESKTOP = dict(user='ifw-ui', administrator=False, fs='NTFS', session=2)
CONSOLE = dict(windowStation='WinSta0', stationVisible=True, session=2, activeConsoleSession=2,
               wts=dict(session=2, connectionState=0, lockFlags=1), threadDesktop='Default',
               inputDesktop='Default', threadReceivesInput=True, inputObjectReceivesInput=True)


def sample(index, subject, admitted):
    start = (1000 + index * 100) * HZ
    pid = 12340 + index
    rust = subject == 'rust'
    members = {str(pid): dict(parent=99, image=O.GUI if rust else O.WPF, creation100ns=start)}
    if rust:
        members[str(pid + 10)] = dict(parent=pid, image=O.WORKER, creation100ns=start + 1)
    memory = {key: 50 * 1048576 for key in members}
    memory[str(pid)] = (50 if rust else 100) * 1048576

    def idle(offset):
        begin = start + offset * HZ
        job = [[100_000 * i, memory.copy()] for i in range(62)]
        return dict(span=[begin, begin + 15 * HZ], job=job)

    requests = []
    for i, t in enumerate([2, 3, 23, 43] + [44 + i for i in range(16)]):
        begin = start + HZ * t
        requests.append(['reopen' if i % 2 else 'close', begin, begin + HZ // 100, 987654])
    control = dict(reopenControls=[1, 3], providers=['DXGI' if rust else 'D3D9'], idleCounts=dict(visible=0, hidden=0))
    return dict(pid=pid, initialHwnd=987654, workerPid=pid + 10, watcherReady=True, reconciliations=2,
                startupQpc=[start, start + HZ], members=members, requests=requests,
                calibration=[[requests[i][1], requests[i][2] + HZ * 3 // 4] for i in (1, 3)],
                presentation=control if admitted else dict(reason='START_ERROR 5'), visible=idle(7), hidden=idle(27))


def report(admitted=True, slow=False):
    trials = {'wpf': [], 'rust': []}
    for i in range(6):
        subject = 'wpf' if i < 3 else 'rust'
        row = sample(i, subject, admitted)
        if subject == 'rust' and slow:
            row['startupQpc'][1] += HZ // 2
        row['metrics'] = O.evidence(row, subject, HZ, POLICY, admitted)
        trials[subject].append(row)
    fixed = O.freeze(trials['wpf'], POLICY)
    result = dict(standardUser=True, architecture='AMD64', sourceRevision=INPUTS['revision'],
                  packageSha256=INPUTS['packageSha256'], sha256=PAIR, reference=O.reference().observer_receipt(),
                  cleanupConfirmed=True, console=CONSOLE, returnedConsole=CONSOLE, scanUnavailable='No scan gate',
                  frequency=HZ, etw=dict(present=dict(admitted=admitted), files=dict(admitted=False)),
                  trials=trials, budget=fixed, budgetSha256=sha256(O.encoded(fixed)).hexdigest())
    result.update(O.comparison(result, POLICY))
    return json.loads(O.encoded(result))


class ObservationTests(unittest.TestCase):
    def test_only_the_rust_editor_opts_in_to_the_diagnostic(self):
        env = {'TEMP': 'private'}
        with tempfile.TemporaryDirectory() as name:
            marker = Path(name) / O.VISUAL_MARKER
            self.assertEqual(O.launch_environment(O.GUI, env, marker), env)
            marker.write_bytes(O.encoded(O.VISUAL_OVERRIDE))
            for app in (O.WPF, O.WORKER):
                self.assertEqual(O.launch_environment(app, env, marker), env)
            result = O.launch_environment(Path(name) / O.GUI, env, marker)
            self.assertEqual(result, {'TEMP': 'private', 'WGPU_DX12_PRESENTATION_SYSTEM': 'Visual'})
            self.assertEqual(env, {'TEMP': 'private'})
            with self.assertRaisesRegex(ValueError, 'inherited'):
                O.launch_environment(O.GUI, result, marker)
            marker.write_bytes(b'{}')
            with self.assertRaisesRegex(ValueError, 'Different DX12'):
                O.launch_environment(O.GUI, env, marker)

    def test_latency_override_needs_its_own_receipt(self):
        override = {O.PRESENTATION: 'Visual', O.LATENCY: 'DontWait'}
        marker = 'product_budget/' + O.VISUAL_MARKER
        with tempfile.TemporaryDirectory() as name:
            path = Path(name) / O.VISUAL_MARKER
            path.write_bytes(O.encoded(override))
            self.assertEqual(O.launch_environment(O.GUI, {}, path), override)
            self.assertEqual(O.launch_environment(O.WPF, {}, path), {})
            with self.assertRaisesRegex(ValueError, 'inherited'):
                O.launch_environment(O.GUI, {O.LATENCY: 'Wait'}, path)
            path.write_bytes(O.encoded({O.LATENCY: 'DontWait'}))
            with self.assertRaisesRegex(ValueError, 'Different DX12'):
                O.launch_environment(O.GUI, {}, path)
        inputs = dict(INPUTS, files=INPUTS['files'] | {marker: sha256(O.encoded(override)).hexdigest()})
        data = report()
        data['diagnostic'] = O.VISUAL_OVERRIDE
        with self.assertRaisesRegex(ValueError, 'Different DX12'):
            O.verify(inputs, DESKTOP, data)
        data['diagnostic'] = override
        with self.assertRaisesRegex(RuntimeError, 'Cannot qualify'):
            O.verify(inputs, DESKTOP, data)

    def test_host_replays_but_never_accepts_visual_diagnostics(self):
        data = report()
        marker = 'product_budget/' + O.VISUAL_MARKER
        files = INPUTS['files'] | {marker: sha256(O.encoded(O.VISUAL_OVERRIDE)).hexdigest()}
        inputs = dict(INPUTS, files=files)
        with self.assertRaisesRegex(ValueError, 'Different DX12'):
            O.verify(inputs, DESKTOP, data)
        data['diagnostic'] = O.VISUAL_OVERRIDE
        with self.assertRaisesRegex(ValueError, 'Unexpected DX12'):
            O.verify(INPUTS, DESKTOP, data)
        with self.assertRaisesRegex(RuntimeError, 'Cannot qualify'):
            O.verify(inputs, DESKTOP, data)
        data['trials']['rust'][0]['requests'].pop()
        with self.assertRaisesRegex(ValueError, 'responses'):
            O.verify(inputs, DESKTOP, data)

    def test_wait_for_cleanup_only_after_owned_job_exit(self):
        order = []
        api = Mock()
        api.active_job_processes.return_value = 0
        api.wait_job_empty.side_effect = lambda *_: order.append('drained') or True
        api.close.side_effect = lambda *_: order.append('closed')
        with tempfile.TemporaryDirectory() as name, patch.object(O.subprocess, 'Popen') as start, \
                patch.object(O.time, 'sleep', side_effect=order.append):
            start.return_value.wait.side_effect = lambda **_: order.append('exited')
            with ExitStack() as stack:
                O.launch(stack, api, Mock(), ['fixture'], Path(name), {})
                self.assertEqual(order, [])
        self.assertEqual(order, ['exited', 'drained', 1, 'closed'])

    def test_wait_for_one_owned_worker_after_startup(self):
        api = Mock()
        api.job_pids.return_value = [10, 11, 12, 13, 14]
        # Ignore a different child image, a different parent and a PID
        # outside this job. Never pick the first of two eligible children.
        entries = {10: (1, O.GUI), 13: (10, 'another.exe'), 14: (9, O.WORKER), 15: (10, O.WORKER)}
        watcher = {12: (10, O.WORKER.upper())}
        api.processes.side_effect = [entries, entries | watcher | {11: (10, O.WORKER)}, entries | watcher]
        self.assertIsNone(O.single_worker(api, 7, 10))
        self.assertIsNone(O.single_worker(api, 7, 10))
        self.assertEqual(O.single_worker(api, 7, 10), 12)

    def test_waits_for_a_drained_job_but_never_admits_a_visible_process(self):
        api = Mock()
        desktop = Mock()
        desktop.context.return_value = CONSOLE
        win32 = SimpleNamespace(ordinary_console=lambda c, name: c == CONSOLE)
        observation = dict(console=CONSOLE, phase='wpf-0-idle')
        previous = {964: O.WPF.lower()}
        visible = {964: (321, O.WPF)}
        def verify():
            O.check_quiet_console(api, desktop, win32, 'Test', observation, previous)
        api.processes.side_effect = [visible, {}]
        with patch.object(O.time, 'sleep'):
            verify()
        api.ensure_no_primary.assert_called_once_with('Test')
        self.assertEqual(observation['processWaits'], [
            dict(subjects=previous, phase='wpf-0-idle', gone=True, retries=1)])
        api.processes.side_effect = [visible, visible]
        with patch.object(O.time, 'monotonic', side_effect=[0, 0, 5]), patch.object(O.time, 'sleep'), \
                self.assertRaisesRegex(ValueError, 'still visible'):
            verify()
        api.processes.side_effect = [{123: (321, O.WPF)}, {964: (321, O.GUI)}]
        for _ in range(2):
            with self.assertRaisesRegex(ValueError, 'outside'):
                verify()
        desktop.context.return_value = dict(CONSOLE, session=3)
        with self.assertRaisesRegex(ValueError, 'console'):
            verify()
        api.ensure_no_primary.assert_called_once()

    def test_host_rejects_an_unrelated_pid_or_incomplete_process_wait(self):
        data = report()
        wait = dict(phase='wpf-0-idle', gone=True, retries=1, subjects={'12340': O.WPF.lower()})
        for change in (dict(gone=False), dict(retries=0), dict(subjects={'12341': O.WPF.lower()}),
                       dict(subjects={'12340': O.GUI})):
            data['processWaits'] = [dict(wait, **change)]
            with self.assertRaisesRegex(ValueError, 'Unconfirmed process disappearance'):
                O.verify(INPUTS, DESKTOP, data)

    def test_incomplete_profile_cleanup_never_counts_as_a_measurement(self):
        data = report()
        data['cleanupWaits'] = [dict(initialWin32Error=145, dispositionAccepted=False, retries=2, fileId=14)]
        with self.assertRaisesRegex(ValueError, 'Unconfirmed cleanup'):
            O.verify(INPUTS, DESKTOP, data)

    def test_cleanup_refusal_must_match_the_held_object(self):
        data = report()
        wait = dict(initialWin32Error=5, entryType='file', dispositionAccepted=True, retries=1, fileId=14)
        data['cleanupWaits'] = [wait]
        with self.assertRaisesRegex(RuntimeError, 'Product budget partial'):
            O.verify(INPUTS, DESKTOP, data)
        for change in (dict(entryType='directory'), dict(entryType='link'), dict(initialWin32Error=145),
                       dict(dispositionAccepted=False), dict(retries=0)):
            data['cleanupWaits'] = [dict(wait, **change)]
            with self.assertRaisesRegex(ValueError, 'Unconfirmed cleanup'):
                O.verify(INPUTS, DESKTOP, data)

    def test_file_etw_rejects_streaming_order_even_with_complete_totals(self):
        native = SimpleNamespace(**runpy.run_path(str(O.QA / 'windows-performance/native.py')))
        with patch.dict(sys.modules, {'native': native}):
            coverage = runpy.run_path(str(O.QA / 'windows-inventory/scan.py'))['coverage']
        lines = ['READY 23 rust', 'COUNTS 200000 200000 0 0 0 0 0 0']
        for sweep in (0, 1):
            base = 1 + sweep * HZ
            lines.extend(f'D {sweep} {i} {base + i} 1000' for i in range(100))
            for i in range(0, 100000, 32):
                lines.append(f'B {sweep} {base + 100 + i} {base + 131 + i} 32')
        lines.append('COMPLETE')
        requests = [dict(action='reopen' if i % 2 else 'close', hwnd=123,
                         issuedQpc=200 + i * 10, responseQpc=201 + i * 10) for i in range(10)]

        def replay():
            return coverage('\n'.join(lines), requests, HZ, 2 * HZ, HZ, 23, 'rust')

        self.assertEqual(len(replay()['eligibleResponses']), 10)
        # A regular-file lease before STATUS_NO_MORE_FILES increments the final counter.
        lines[1] = 'COUNTS 200000 200000 0 0 0 0 0 1'
        with self.assertRaisesRegex(ValueError, 'ambiguous native operation'):
            replay()

    def test_partial_is_transportable_and_fails_qualification(self):
        data = report()
        self.assertLess(len(O.encoded(data)), 131072)
        self.assertEqual(data['missing'], ['scan_close_p95_ms', 'scan_reopen_p95_ms'])
        self.assertEqual(data['comparison']['startup_ms'], dict(maximum=1200, candidate=1000, passed=True))
        self.assertEqual(data['comparison']['hidden_working_set_mib']['maximum'], 110)
        self.assertEqual(data['comparison']['visible_present_per_second']['maximum'], .067)
        self.assertEqual(data['comparison']['idle_close_p95_ms']['maximum'], 20)
        with self.assertRaisesRegex(RuntimeError, 'partial'):
            O.verify(INPUTS, DESKTOP, data)

    def test_denied_etw_never_becomes_zero(self):
        data = report(admitted=False)
        self.assertEqual(len(data['missing']), 4)
        self.assertIsNone(data['comparison']['visible_present_per_second']['candidate'])
        with self.assertRaisesRegex(RuntimeError, 'partial'):
            O.verify(INPUTS, DESKTOP, data)

    def test_violation_wins_over_missing(self):
        data = report(slow=True)
        self.assertEqual(data['overBudget'], ['startup_ms'])
        with self.assertRaisesRegex(RuntimeError, 'over-budget'):
            O.verify(INPUTS, DESKTOP, data)

    def test_unqualified_controls_and_wrong_subject_are_rejected(self):
        for mutate in (
            lambda row: row['calibration'].pop(),
            lambda row: row['presentation']['reopenControls'].__setitem__(1, 0),
            lambda row: row['hidden']['job'][1][1].pop(str(row['workerPid'])),
            lambda row: row['visible']['span'].__setitem__(1, row['visible']['span'][1] - 1),
            lambda row: row['requests'].pop(),
            lambda row: row['members'][str(row['workerPid'])].update(parent=0),
            lambda row: row.update(watcherReady=False),
            lambda row: row['metrics'].update(scan_close_p95_ms=0),
        ):
            data = report()
            mutate(data['trials']['rust'][0])
            with self.assertRaises(ValueError):
                O.verify(INPUTS, DESKTOP, data)

    def test_budget_and_verdict_must_match_raw_trials(self):
        data = report()
        data['budget']['maximums']['startup_ms'] += 1
        data['budgetSha256'] = sha256(O.encoded(data['budget'])).hexdigest()
        with self.assertRaisesRegex(ValueError, 'frozen WPF'):
            O.verify(INPUTS, DESKTOP, data)
        data = report()
        data.update(status='within-limits', missing=[])
        with self.assertRaisesRegex(ValueError, 'verdict'):
            O.verify(INPUTS, DESKTOP, data)


if __name__ == '__main__':
    unittest.main()

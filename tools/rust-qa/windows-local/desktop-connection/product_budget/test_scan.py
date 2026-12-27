"""Replay native streaming ledgers without a Windows installation or a real file corpus."""
from contextlib import nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


HERE = Path(__file__).resolve().parent
O = SimpleNamespace(**runpy.run_path(str(HERE / 'observer.py')))
S = O.SCANS
POLICY = O.rules()
NATIVE = SimpleNamespace(**runpy.run_path(str(O.QA / 'windows-performance/native.py')))
with patch.dict(sys.modules, {'native': NATIVE}):
    SCAN = SimpleNamespace(**runpy.run_path(str(O.QA / 'windows-inventory/scan.py')))
    coverage = SCAN.coverage


def fixture(text):
    return dict(inventoryPid=23, guiPid=22, inventoryCreation100ns=12345, unchangedWorker=True,
                etlSha256='a' * 64, etlBytes=100, startupQpc=1, rootWindowEvents=dict(show=5, hide=5),
                ledger=S.pack(text), ledgerSha256=sha256(text.encode()).hexdigest(),
                recordingSummary=['READY 23 rust', 'COUNTS 200200 601200 0 0 0 0 0 100000'],
                completedQpc=[601201, 1202401],
                requests=S.pack(''.join(f'{200+i*200} {201+i*200} 123\n' for i in range(10))))


def ledger():
    rows = ['READY 23 rust', 'COUNTS 200200 601200 0 0 0 0 0 0']
    for sweep in range(2):
        begin = 1 + 601200 * sweep
        for directory in range(100):
            start = begin + directory * 6012
            rows.extend([f'D {sweep} {directory} {start + 4} 1000', f'E {sweep} {directory} {start + 6012}'])
        for i in range(0, 100000, 32):
            def stamp(index):
                return begin + 8 + (index // 1000) * 6012 + (index % 1000) * 6 + (index % 1000 // 300) * 2
            rows.append(f'B {sweep} {stamp(i)} {stamp(i+31)} 32')
    return '\n'.join([*rows, 'COMPLETE', ''])


def replay(data):
    return S.validate(data, 'rust', 10_000_000, coverage, POLICY.p95)


class ActiveInventory(unittest.TestCase):
    def test_wpf_progress_counts_only_the_exact_complete_product_records(self):
        logs = Path(self.enterContext(tempfile.TemporaryDirectory()))
        media = Path(r'C:\ifw-ui\ifw-rw02-1234\files')
        marker = f'worker: Persistent reconciliation for uploadNew queued 0 changed file(s) from {media}.'
        log = logs/'worker.log'
        log.write_bytes(('Folder watcher started with 1 source(s).\r\n' + marker + '\r\n'
                         + marker.replace('queued 0', 'queued 1') + '\r\n'
                         + marker.replace('1234', '5678') + '\r\n' + marker).encode())
        first = S.log_diagnostics(SCAN, logs, media)
        self.assertTrue(first['watcherStarted'] and first['unterminated'])
        self.assertEqual((first['reconciliationMentions'], first['matchingReconciliations']), (4, 1))
        with log.open('ab') as stream:
            stream.write(b'\r\n')
        self.assertEqual(S.log_diagnostics(SCAN, logs, media)['matchingReconciliations'], 2)
        log.write_text('Initial scan failed for source private-folder.\n')
        failed = S.log_diagnostics(SCAN, logs, media)
        self.assertTrue(failed['scanFailed'])
        self.assertNotIn('private-folder', str(failed))
        with self.assertRaisesRegex(ValueError, 'unsuccessful reconciliation'):
            SCAN.completion_count(S.wpf_log(logs), 'wpf', media)

    def test_observation_deadline_drains_and_records_partial_progress(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        logs = root/'engine-logs'
        logs.mkdir()
        (logs/'worker.log').write_text('Folder watcher started with 1 source(s).\n')
        area = root/'scan'
        etl = root/'trace'
        etl.write_bytes(b'ETL')
        recorder = SimpleNamespace(**runpy.run_path(str(HERE/'etw_client.py')))
        order = []

        def finish():
            order.append('finish')
            (area/'files.log').write_text('READY 12 wpf\nCOUNTS 1013 3040 0 0 0 0 0 0\n'
                                          'D 0 0 50 1000\nD 0 1 124 13\nCOMPLETE\n')
            return etl

        self.enterContext(patch.dict(recorder.recording.__wrapped__.__globals__,
                                    start=lambda *args: finish, release=lambda: order.append('release')))
        window, api, rec, native = Mock(), Mock(), Mock(), Mock()
        window.visible.side_effect = [43, None]
        window.close.side_effect = lambda: order.append('window')
        api.machine.return_value = (0x8664, 0x8664)
        api.process_identity.return_value = 10
        api.job_pids.return_value = [12]
        api.clock.return_value = 100
        native.owned_wpf_profile.return_value = nullcontext(root)
        rec.await_value.side_effect = lambda callback, message: callback()
        fixture = SimpleNamespace(Windows=lambda pid: window)
        observer = Mock()
        observer.known_folders.return_value = ()
        observer.launch.return_value = (SimpleNamespace(pid=12, _handle=99), 7, 1)
        clock = Mock()
        # A first response after 120 seconds must still be recorded. Fail at the
        # original 480-second bound while the inventory has no completion line.
        clock.monotonic.side_effect = [0, 121, 480]
        report = {}
        with patch.dict(S.capture.__globals__, time=clock, other_operations=lambda *args: 3200):
            with self.assertRaisesRegex(ValueError, 'observation deadline'):
                S.capture(observer, (rec, native, fixture, SCAN), api, recorder, None, 'wpf',
                          root/'wpf', area, 'fixture', 'fixture', report)
        clock.sleep.assert_called_once_with(.025)
        self.assertEqual(order, ['finish', 'release', 'window'])
        self.assertEqual(report['phase'], 'first inventory')
        self.assertEqual(report['observationFailure']['requestCount'], 1)
        self.assertEqual(report['observationFailure']['wpf']['matchingReconciliations'], 0)
        self.assertEqual(report['diagnosticTrace']['files'], [1013, 0])
        self.assertEqual(report['diagnosticTrace']['completeDirectories'], [1, 0])
        self.assertNotIn('ledger', report)

    def test_exact_streaming_coverage(self):
        text = ledger()
        self.assertEqual(sha256(text.encode()).hexdigest(), S.SELFTEST_SHA)
        data = fixture(text)
        self.assertEqual(S.unpack(data['ledger']), text)
        metrics, result = replay(data)
        self.assertEqual(metrics, {'scan_close_p95_ms': .0001, 'scan_reopen_p95_ms': .0001})
        self.assertEqual(result['closeResponses'], 5)
        self.assertEqual(result['reopenResponses'], 5)
        self.assertEqual([p['distinctFiles'] for p in result['passes']], [100000, 100000])
        self.assertEqual(result['passes'][1]['lastDirectoryCompletedQpc'], data['completedQpc'][1])

    def test_incomplete_or_unbound_trace_never_qualifies(self):
        text = ledger()
        data = fixture(text)
        for changes in (dict(unchangedWorker=False), dict(guiPid=23), dict(inventoryPid=25),
                        dict(rootWindowEvents=dict(show=5, hide=4)), dict(startupQpc=1234567),
                        dict(recordingSummary=['READY 23 rust', 'COUNTS 200200 601200 0 0 1 0 0 100000']),
                        dict(requests=S.pack('200 210 123\n')), dict(ledgerSha256='f' * 64),
                        dict(completedQpc=[601199, 1202401])):
            with self.assertRaises(ValueError):
                replay(dict(data, **changes))
        for bad in (text.replace('E 0 0 6013\n', ''), text.replace('E 0 0 6013', 'E 0 0 6018'),
                    text.replace('D 0 0 5 1000', 'D 0 0 5 999'), text.replace('B 0 9 195 32', 'B 0 9 195 31')):
            with self.assertRaises(ValueError):
                replay(fixture(bad))

    def test_paired_controller_evidence(self):
        helpers = SimpleNamespace(**runpy.run_path(str(HERE / 'test_observer.py')))
        result = helpers.report(admitted=True)
        del result['scanUnavailable']
        decoder = O.digest(O.QA / S.SOURCE)
        desktop = dict(helpers.DESKTOP, sid='synthetic standard user')
        inputs = dict(helpers.INPUTS, etwControllerSha256='a' * 64, files=dict(helpers.INPUTS['files']))
        inputs['files']['product_budget/qa/' + S.SOURCE] = decoder
        result['controller'] = dict(controllerSid='S-1-5-18', standardSid=desktop['sid'], session=0, pid=999,
                                    controllerSha256=inputs['etwControllerSha256'],
                                    observers={k: v['sha256'] for k, v in O.reference().OBSERVER_INPUTS.items()})
        result['workload'] = dict(directories=100, files=100000, fileBytes=0,
                                   orderedPathsSha256='985d0383e6e21eed7ca61ebfccd8314b6b09d5ebb3998df8d8bbef21d39c8969')
        result['decoder'] = dict(sourceSha256=decoder, selfTestSha256=S.SELFTEST_SHA)
        for subject in ('wpf', 'rust'):
            for row in result['trials'][subject]:
                row['presentation']['acceptedPresents'] = 4
                provider = row['presentation']['providers'][0]
                times = [row['calibration'][0][0]] + [row['calibration'][1][0]] * 3
                trace = 'READY\r\n' + ''.join(f'P {provider} {i}\r\n' for i in times) + 'COMPLETE\r\n'
                row.update(trace=S.pack(trace), traceSha256=sha256(trace.encode()).hexdigest())
                base = row['requests'][-1][2]
                records = []
                for line in ledger().splitlines():
                    fields = line.split()
                    if fields[0] == 'E' and subject == 'wpf':
                        continue
                    if fields[0] in ('D', 'E', 'B'):
                        fields[3] = str(base + int(fields[3]))
                    if fields[0] == 'B':
                        fields[2] = str(base + int(fields[2]))
                    records.append(' '.join(fields).replace('23 rust', '23 ' + subject))
                data = row['scan'] = fixture('\n'.join(records) + '\n')
                if subject == 'wpf':
                    data.update(guiPid=23, reconciliations=2, recordingSummary=records[:2])
                data['startupQpc'] += base
                data['completedQpc'] = [base + n for n in data['completedQpc']]
                data['requests'] = S.pack(''.join(f'{base+200+i*200} {base+201+i*200} 123\n' for i in range(10)))
                values, data['coverage'] = S.validate(data, subject, helpers.HZ, coverage, POLICY.p95)
                data['phase'] = 'qualified'
                row['metrics'].update(values)
        result['budget'] = O.freeze(result['trials']['wpf'], POLICY)
        result['budgetSha256'] = sha256(O.encoded(result['budget'])).hexdigest()
        result.update(O.comparison(result, POLICY))
        self.assertEqual(result['status'], 'within-limits')
        self.assertLess(len(O.encoded(result)), O.REPORT_LIMIT)
        O.verify(inputs, desktop, result)
        result['controller']['session'] = 1
        with self.assertRaisesRegex(ValueError, 'controller identity'):
            O.verify(inputs, desktop, result)

    def test_native_decoder_selftest(self):
        # Direct Roslyn invocation avoids restore, third-party packages and writes to the checkout.
        exe = Path(shutil.which('dotnet') or Path.home() / '.dotnet/dotnet').resolve()
        compiler = next((exe.parent / 'sdk').glob('10.*/Roslyn/bincore/csc.dll'), None)
        refs = next((exe.parent / 'packs/Microsoft.NETCore.App.Ref').glob('*/ref/net10.0'), None)
        if not (exe.is_file() and compiler and refs):
            self.skipTest('Requires a local .NET 10 SDK')
        with tempfile.TemporaryDirectory() as name:
            directory = Path(name)
            env = dict(os.environ, DOTNET_CLI_HOME=name, DOTNET_CLI_TELEMETRY_OPTOUT='1')
            output = directory / 'StreamDecoder.dll'
            runtime = dict(tfm='net10.0', framework=dict(name='Microsoft.NETCore.App', version='10.0.0'))
            output.with_suffix('.runtimeconfig.json').write_text(json.dumps(dict(runtimeOptions=runtime)))
            subprocess.run([exe, compiler, '/nologo', '/langversion:5', '/warnaserror+', '/optimize+',
                            '/out:' + str(output), *['/r:' + str(p) for p in refs.glob('*.dll')], O.QA / S.SOURCE],
                           cwd=name, check=True, env=env, timeout=30)
            result = subprocess.run([exe, output, '--selftest'], cwd=name, env=env, stdout=subprocess.PIPE,
                                    check=True, timeout=30, text=True)
            self.assertEqual(result.stdout, ledger())
            replay(fixture(result.stdout))


if __name__ == '__main__':
    unittest.main()

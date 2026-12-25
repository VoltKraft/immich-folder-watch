"""Verify the offline SMB recipe and serial evidence without starting a guest."""
import base64
import ctypes
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from zipfile import ZipFile

import install
import smb_loopback as trial


REVISION = 'c' * 40


def workspace(path, wrong_owner=False):
    binaries, messages = {}, []
    with ZipFile(path, 'w') as archive:
        for case, library in trial.TARGETS.items():
            for kind, target in [('lib', library), ('test', case)]:
                filename = target + '-abc.exe'
                program = filename.encode()
                original = 'D:\\build\\' + filename
                owner = 'unrelated' if wrong_owner and target == 'handles' else library
                messages.append(dict(reason='compiler-artifact', profile=dict(test=True), executable=original,
                                     package_id=owner, target=dict(name=target, kind=[kind])))
                binaries[filename] = dict(package=owner, target=target, kind=[kind], original=original,
                                          sha256=hashlib.sha256(program).hexdigest())
                archive.writestr(filename, program)
        compiler = '\n'.join(map(json.dumps, messages)).encode()
        build = dict(suite='workspace', revision=REVISION, target='x86_64-pc-windows-msvc', binaries=binaries,
                     lockSha256=trial.digest(install.REPO/'rust/Cargo.lock'),
                     compilerSha256=hashlib.sha256(compiler).hexdigest())
        archive.writestr('compiler.jsonl', compiler)
        archive.writestr('build.json', json.dumps(build))
    return trial.digest(path)


def report():
    sid, nonce = 'S-1-5-21-1-2-3-1001', 'e'*32
    pair = {name: str(i)*64 for i, name in enumerate(install.PACKAGE_FILES) if name.endswith('.exe')}
    files = {'app/'+name: sha for name, sha in pair.items()}
    files.update({'smb_control.ps1': 'a'*64, 'handles.exe': 'b'*64, 'recovery_set.exe': 'c'*64})
    data = dict(nonce=nonce, controllerSha256=files['smb_control.ps1'],
                harnesses={target: dict(sha256=files[target+'.exe']) for target in trial.TARGETS})
    inputs = dict(trial='smb-loopback', revision=REVISION, packageSha256='f'*64, files=files, smbWorkspace=data)
    desktop = dict(session=2, explorer=11, fs='NTFS', label='IFWDesktop', user='ifw-ui', sid=sid,
                   administrator=False, preparationMediumAbsent=True, logonCleanup=True)
    ready = dict(nonce=nonce, sid=sid, temporary=True, encryptedShare=True, singleUser=True,
                 adaptersBefore=0, adapters=1, defaultRoutes=0, loopId=r'ROOT\NET\0000',
                 signed=True, inf='netloop.inf', provider='Microsoft', infSha256=trial.LOOPBACK_INF,
                 ipv6Listener=True, controllerSid='S-1-5-18', controllerSession=0)
    connection = dict(nonce=nonce, sid=sid, probeOpen=True, encrypted=True, dialect='3.1.1')
    observation = dict(sessionDialect='3.1.1', client='[::1]', connections=1, encryptedConnections=1,
                       sessionEncrypted=False)
    finished = dict(nonce=nonce, shareRemoved=True, signalled=True, scratchRemoved=True, observation=observation,
                    loopId=ready['loopId'], loopRemoved=True, adaptersAfter=0, removalExit=0)
    tests = {}
    for case in ('handles', *trial.RECOVERY):
        names = trial.REQUIRED if case == 'handles' else ['settings_apply_windows::'+case]
        lines = [f'test {name} ... ok' for name in names]
        if case == 'handles':
            lines.append('smb_fixture=IfwRustQa'+nonce)
            lines.extend(marker+'=true' for marker in trial.CHECKS)
        else:
            lines.append(trial.RECOVERY[case]+'=true')
        lines.append(f'test result: ok. {len(names)} passed; 0 failed; 0 ignored; 0 measured; 0 filtered out;')
        tests[case] = dict(exit=0, log='\n'.join(lines))
    result = dict(ready=ready, connection=connection, finished=finished, probeMatched=True, tests=tests,
                  probeOpenWinErrors=[0],
                  temporaryProfilesRemoved=True, sourceRevision=REVISION, packageSha256=inputs['packageSha256'],
                  sha256=pair, standardUser=True, architecture='AMD64', smbWorkspace=data)
    return inputs, desktop, result


class NativeProbe(unittest.TestCase):
    nonce = 'b'*32
    handle = 0x100000005
    invalid = ctypes.c_void_p(-1).value

    def setUp(self):
        self.kernel = mock.MagicMock()
        self.kernel.CreateFileW.return_value = self.handle
        self.kernel.ReadFile.side_effect = self.read
        self.marker = ('ifw-synthetic-' + self.nonce).encode()
        self.report = {}
        self.error = self.enterContext(mock.patch.object(ctypes, 'get_last_error', create=True))
        self.sleep = self.enterContext(mock.patch.object(trial.time, 'sleep'))

    def read(self, handle, buffer, length, count, overlapped):
        self.assertEqual(handle, self.handle)
        self.assertIsNone(overlapped)
        self.assertGreater(length, len(self.marker))
        buffer[:len(self.marker)] = self.marker
        ctypes.cast(count, ctypes.POINTER(ctypes.c_uint32))[0] = len(self.marker)
        return 1

    def test_waits_for_share_then_holds_same_read_only_probe(self):
        self.kernel.CreateFileW.side_effect = [self.invalid, self.invalid, self.handle]
        self.error.side_effect = [53, 67]
        with trial.held_probe(self.kernel, self.nonce, self.report):
            self.kernel.CloseHandle.assert_not_called()
            self.assertEqual(self.report, dict(probeOpenWinErrors=[53, 67, 0], probeMatched=True))
        self.kernel.CloseHandle.assert_called_once_with(self.handle)
        self.assertEqual(self.sleep.call_count, 2)
        path = r'\\localhost\IfwRustQa' + self.nonce + r'$\probe.txt'
        self.assertEqual(self.kernel.CreateFileW.call_args_list,
                         [mock.call(path, 0x80000000, 1, None, 3, 0x80, None)]*3)

    def test_denial_invalid_path_or_credentials_never_retried_or_disclosed(self):
        self.kernel.CreateFileW.return_value = self.invalid
        for code in (5, 64, 87, 123, 1326):
            self.error.return_value = code
            with self.subTest(code=code), self.assertRaisesRegex(RuntimeError, f'CreateFileW .*WinError {code}') as exc:
                with trial.held_probe(self.kernel, self.nonce, self.report):
                    self.fail('unexpected open')
            self.assertNotIn(self.nonce, str(exc.exception))
            self.assertEqual(self.report, dict(probeOpenWinErrors=[code]))
        self.sleep.assert_not_called()
        self.kernel.ReadFile.assert_not_called()
        self.kernel.CloseHandle.assert_not_called()

    def test_missing_share_has_attempt_and_elapsed_limits(self):
        self.kernel.CreateFileW.return_value = self.invalid
        self.error.return_value = 67
        for clock, attempts in [([0]*6, 5), ([0, 11], 1)]:
            with mock.patch.object(trial.time, 'monotonic', side_effect=clock):
                with self.assertRaisesRegex(RuntimeError, f'WinError 67, attempt {attempts}'):
                    with trial.held_probe(self.kernel, self.nonce, self.report):
                        self.fail('unexpected open')
            self.assertEqual(self.report, dict(probeOpenWinErrors=[67]*attempts))

    def test_controller_notified_even_if_probe_open_fails(self):
        self.kernel.OpenEventW.return_value = self.handle
        self.kernel.CreateFileW.return_value = self.invalid
        self.error.return_value = 87
        with mock.patch.object(ctypes, 'WinDLL', create=True, return_value=self.kernel), \
                mock.patch.object(trial, 'receipt', return_value={}) as receipt:
            with self.assertRaisesRegex(RuntimeError, 'CreateFileW .*WinError 87'):
                trial.exercise(dict(nonce=self.nonce), self.report)
        receipt.assert_called_once_with('ready', self.nonce, 180)
        for action in (self.kernel.SetEvent, self.kernel.CloseHandle):
            action.assert_called_once()
            self.assertEqual(action.call_args.args[0].value, self.handle)

    def test_read_error_and_extra_bytes_fail_without_reopening(self):
        self.marker += b'!'
        with self.assertRaisesRegex(ValueError, 'Different synthetic marker'):
            with trial.held_probe(self.kernel, self.nonce, self.report):
                self.fail('unexpected match')
        self.kernel.ReadFile.side_effect = None
        self.kernel.ReadFile.return_value = 0
        self.error.return_value = 53
        with self.assertRaisesRegex(RuntimeError, 'ReadFile .*WinError 53'):
            with trial.held_probe(self.kernel, self.nonce, self.report):
                self.fail('unexpected match')
        self.assertEqual(self.kernel.CloseHandle.call_args_list, [mock.call(self.handle)]*2)
        self.sleep.assert_not_called()
        self.assertNotIn('probeMatched', self.report)


class Readiness(unittest.TestCase):
    def setUp(self):
        self.data = {key: None for key in trial.CHANNELS | trial.SERVICES | trial.READINESS}
        self.data.update(serverService=4, clientService=4, ipv4Loopback=True, ipv6Loopback=False,
                         ipv4Listener=False, ipv6Listener=True, serverOperational=[],
                         clientConnectivity=[dict(id=30803, status=0xc00000c9), dict(id=30804, status=None)])

    def test_numeric_failure_observations_do_not_override_the_probe_error(self):
        inputs, desktop, result = report()
        result['error'] = 'RuntimeError: UNC probe CreateFileW failed (WinError 64, attempt 1)'
        result['probeOpenWinErrors'] = [64]
        result['tests'] = {}
        result['finished'].update(error=True, signalled=False, diagnostics=self.data, errorHResult=-2146233087)
        self.assertTrue(trial.safe_diagnostics(self.data))
        with tempfile.TemporaryDirectory() as name:
            output, stats = Path(name), dict(desktop=desktop)
            raw = json.dumps(result).encode()
            install.save_result(output, inputs, stats, base64.b64encode(raw))
            self.assertEqual((output/'native-com1-result.json').read_bytes(), raw)
            self.assertFalse(stats['smbAccepted'])
            with self.assertRaisesRegex(RuntimeError, 'WinError 64, attempt 1'):
                install.require_combined_checks(inputs, stats)

    def test_success_needs_no_diagnostics_and_failure_fields_never_pass(self):
        inputs, desktop, result = report()
        trial.verify(inputs, desktop, result)
        for key, value in [('diagnostics', self.data), ('diagnostics', None),
                           ('errorHResult', -1), ('cleanupHResult', 1)]:
            with self.subTest(key=key), mock.patch.dict(result['finished'], {key: value}), \
                    self.assertRaisesRegex(ValueError, 'cleanup failed'):
                trial.verify(inputs, desktop, result)

    def test_drop_unbounded_or_identifying_values_before_serialization(self):
        with tempfile.TemporaryDirectory() as name, mock.patch.object(trial, 'RUNTIME', Path(name)):
            path = Path(name)/'smb-finished.json'
            done = dict(nonce='e'*32, error=True, shareRemoved=True, scratchRemoved=True)
            for data in [self.data, None, dict(self.data, clientService=True), dict(self.data, serverService=9),
                         dict(self.data, account='forbidden'), dict(self.data, ipv4Loopback='forbidden'),
                         dict(self.data, clientSecurity=[dict(id=1, status=2)]*5),
                         dict(self.data, clientSecurity=[dict(id=1, status=2, message='forbidden')]),
                         dict(self.data, clientSecurity=[dict(id=1, status='forbidden')]),
                         dict(self.data, clientSecurity=[dict(id=True, status=0)]),
                         dict(self.data, clientSecurity=[dict(id=1, status=2**32)]),
                         dict(self.data, clientSecurity=[dict(id=65536, status=None)])]:
                with self.subTest(data=data):
                    path.write_text(json.dumps(dict(done, diagnostics=data)))
                    result = trial.receipt('finished', done['nonce'], 1)
                    self.assertEqual(result, dict(done, diagnostics=data if data is self.data else None))
            path.write_text(json.dumps(dict(done, errorLine='forbidden', errorHResult=-2146233087)))
            self.assertEqual(trial.receipt('finished', done['nonce'], 1),
                             dict(done, errorLine=None, errorHResult=-2146233087))

    @unittest.skipUnless(os.getenv('IFW_TEST_PWSH'), 'Local PowerShell parser required')
    def test_only_allowlisted_status_fields_leave_synthetic_event_xml(self):
        # Load the pure XML helper from the syntax tree. Never execute the guest controller.
        script = r"""
$ErrorActionPreference = 'Stop'
$errors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile($env:IFW_CONTROLLER,[ref]$null,[ref]$errors)
if ($errors.Count) { throw $errors[0] }
$source = $ast.Find({param($n) $n -is [Management.Automation.Language.StringConstantExpressionAst] -and
    $n.Value.StartsWith('using System;')}, $true)
# Compile the declarations only. Never register a device on the test host.
Add-Type -TypeDefinition $source.Value
$helper = $ast.Find({param($n) $n -is [Management.Automation.Language.FunctionDefinitionAst] -and
    $n.Name -eq 'Get-EventStatus'}, $true)
. ([ScriptBlock]::Create($helper.Extent.Text))
foreach ($raw in @('0xC00000C9','-1073741623','64','4294967295','4294967296','0x123456789','forbidden')) {
    $xml = [xml]('<Event xmlns="http://schemas.microsoft.com/win/2004/08/events/event"><EventData>' +
        '<Data Name="UserName">789</Data><Data Name="Path">forbidden</Data>' +
        '<Data Name="Status">' + $raw + '</Data></EventData></Event>')
    $code = Get-EventStatus $xml
    if ($null -eq $code) { 'absent' } else { $code }
}
"""
        value = subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command', script],
                               env=dict(os.environ, IFW_CONTROLLER=str(trial.HERE/'smb_control.ps1')),
                               capture_output=True, text=True, timeout=15, check=True)
        self.assertEqual(value.stdout.splitlines(), ['3221225673', '3221225673', '64', '4294967295',
                                                     'absent', 'absent', 'absent'])


class Loopback(unittest.TestCase):
    def test_selects_two_test_targets_from_matching_library_owners_and_revision(self):
        with tempfile.TemporaryDirectory() as name:
            job = Path(name)
            archive = job/'kit.zip'
            sha = workspace(archive, wrong_owner=True)
            with self.assertRaisesRegex(ValueError, 'integration test package'):
                trial.stage(job, archive, sha, REVISION, {})
            sha = workspace(archive)
            for pin, revision in [('0'*64, REVISION), (sha, 'a'*40)]:
                with self.assertRaises(ValueError):
                    trial.stage(job, archive, pin, revision, {})
            files = {}
            staged = trial.stage(job, archive, 'sha256:'+sha, REVISION, files)
            self.assertEqual(set(files), {'handles.exe', 'recovery_set.exe', 'smb_control.ps1', 'smb_loopback.py'})
            self.assertEqual(staged['controllerSha256'], files['smb_control.ps1'])
            self.assertRegex(staged['nonce'], '^[a-f0-9]{32}$')

    def test_refuses_unbound_or_networked_guests_before_preparation(self):
        for extra in [[], ['--smb-workspace', 'workspace.zip', 'a'*64]]:
            cli = subprocess.run([sys.executable, '-B', install.__file__, 'a', 'b', 'c', 'd', 'e',
                                  '--trial', 'smb-loopback', *extra], capture_output=True, text=True)
            self.assertEqual(cli.returncode, 2)
            self.assertIn('Use --smb-workspace', cli.stderr)
        for guard in ['service_rdp_guard', 'connected_service']:
            with self.assertRaisesRegex(ValueError, 'without a network adapter'):
                install.prepare(None, None, None, None, None, 'encrypted-local', 'smb-loopback', None,
                                smb_workspace=['workspace.zip', 'a'*64], **{guard: True})

    def test_require_the_loopback_client_even_for_encrypted_sessions(self):
        inputs, desktop, result = report()
        install.validate_result(inputs, desktop, result)
        result['probeOpenWinErrors'] = [53, 67, 0]
        observation = result['finished']['observation']
        observation.update(client='::1', sessionEncrypted=True)
        install.validate_result(inputs, desktop, result)
        for change in [dict(client='192.0.2.1'), dict(encryptedConnections=0),
                       dict(connections=0, encryptedConnections=0)]:
            with self.subTest(change=change), mock.patch.dict(observation, change), \
                    self.assertRaisesRegex(ValueError, 'encryption evidence'):
                install.validate_result(inputs, desktop, result)

    def test_impossible_probe_history_rejected(self):
        inputs, desktop, result = report()
        for attempts in (None, [], [5, 0], [53], [False], [0, 0], [67]*5+[0]):
            result['probeOpenWinErrors'] = attempts
            with self.subTest(attempts=attempts), self.assertRaisesRegex(ValueError, 'UNC probe open history'):
                install.validate_result(inputs, desktop, result)

    def test_incomplete_or_different_observation_fails(self):
        for phase, key, value in [
                ('ready', 'adaptersBefore', 1), ('ready', 'adapters', 2), ('ready', 'defaultRoutes', 1),
                ('ready', 'loopId', 'unknown'), ('ready', 'signed', False), ('ready', 'provider', 'other'),
                ('ready', 'inf', 'other.inf'), ('ready', 'infSha256', '0'*64), ('ready', 'ipv6Listener', False),
                ('ready', 'temporary', 1), ('ready', 'singleUser', False),
                ('ready', 'controllerSession', 1), ('ready', 'encryptedShare', False),
                ('connection', 'sid', 'S-1-5-18'), ('connection', 'probeOpen', False),
                ('connection', 'dialect', '2.0'), ('connection', 'encrypted', False),
                ('finished', 'nonce', '1'*32), ('finished', 'shareRemoved', False),
                ('finished', 'loopId', r'ROOT\NET\0001'), ('finished', 'adaptersAfter', 1),
                ('finished', 'loopRemoved', False), ('finished', 'removalExit', 1),
                ('finished', 'scratchRemoved', False), ('finished', 'signalled', False),
                ('finished', 'observation', dict(sessionDialect='3.1.1', connections=0,
                                                encryptedConnections=0, sessionEncrypted=False))]:
            inputs, desktop, result = report()
            result[phase][key] = value
            with self.subTest(phase=phase, key=key), self.assertRaises(ValueError):
                install.validate_result(inputs, desktop, result)

    def test_unrelated_or_incomplete_test_logs_rejected(self):
        for old, new in [('0 ignored', '1 ignored'), ('0 filtered', '1 filtered'),
                         ('smb_fixture=IfwRustQa', 'smb_fixture=Other'), ('smb_final_unlink_refused=true', ''),
                         ('smb_final_unlink_refused=true', 'smb_final_unlink_refused=true\nsmb_final_unlink_refused=false'),
                         ('test result:', 'test result: FAILED\ntest result:')]:
            inputs, desktop, result = report()
            record = result['tests']['handles']
            record['log'] = record['log'].replace(old, new)
            with self.subTest(change=new), self.assertRaises(ValueError):
                install.validate_result(inputs, desktop, result)

    def test_serial_failure_preserved_and_rejected_after_shutdown(self):
        inputs, desktop, result = report()
        stats = dict(desktop=desktop)
        del result['tests'][next(iter(trial.RECOVERY))]
        raw = json.dumps(result).encode()
        with tempfile.TemporaryDirectory() as name:
            install.save_result(Path(name), inputs, stats, base64.b64encode(raw))
            self.assertEqual((Path(name)/'native-com1-result.json').read_bytes(), raw)
            self.assertFalse(stats['uiResultAccepted'])
            with self.assertRaisesRegex(RuntimeError, 'Incomplete SMB trial'):
                install.require_combined_checks(inputs, stats)


if __name__ == '__main__':
    unittest.main()

"""Replay a synthetic Windows permission observation through the normal COM1 receiver."""
import base64
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import install


OBS = runpy.run_path(str(install.QA / 'shipping-handover/windows/permission_report.py'))
PHOTO = runpy.run_path(str(install.QA / 'worker_flow.py'))['PHOTO']
EDITOR = runpy.run_path(str(install.QA / 'windows_editor.py'))['EDITOR_HOST']
WINDOWS = install.QA / 'shipping-handover/windows'
REPORT = (WINDOWS / 'permission_report.ps1').read_text('ascii')


def example():
    desktop = dict(session=2, explorer=11, fs='NTFS', label='IFWDesktop', user='ifw-ui',
                   administrator=False, preparationMediumAbsent=True, logonCleanup=True)
    pair = {exe: str(i)*64 for i, exe in enumerate(install.PACKAGE_FILES) if exe.endswith('.exe')}
    inputs = dict(trial='cleanup-permissions', packageSha256='a'*64, revision='b'*40,
                  files={'app/'+exe: digest for exe, digest in pair.items()})
    result = dict(architecture='AMD64', standardUser=True, sourceRevision=inputs['revision'],
                  packageSha256=inputs['packageSha256'], sha256=pair, cases={})
    for name, (method, path, operation) in OBS['PROBES'].items():
        row = dict(rowid=1, source_path='C:/private/'+name, relative_path='optional-permission.jpg',
                   asset_id='synthetic-photo-id', direction=0, status=0, file_size=len(PHOTO),
                   last_synchronized_at_utc='2026-12-11T12:00:00Z')
        phases = {}
        for i, stage in enumerate(OBS['PHASES']):
            required = stage == 'blocked'
            phases[stage] = dict(
                sessionId=2, editorPid=7, editorStart=f'2026-12-11T12:00:0{i}Z', quitExit=0,
                history=dict(row=dict(row), clock=row['last_synchronized_at_utc'], fileId='42',
                             sha256=hashlib.sha256(PHOTO).hexdigest()),
                configSha256='c'*64, deniedHttpProbes=(2, 3, 1)[i], openedDetails=True,
                specificScopeAndCause=True, ninePassed=True, row=name+' · Failed',
                reason=operation+' is not permitted for this API key.',
                scope=('Required' if required else 'Optional')+' for these settings',
                summary='Connection check failed' if required else 'Connection check passed with warnings')
        phases['optional']['applyStatus'] = 'Configuration applied with permission warnings'
        phases['blocked'].update(keptWatcher=True, watcherPid=8, watcherStart='2026-12-11T12:00:01Z',
                                 lateScopeIgnored=True, lateKeyIgnored=True)
        result['cases'][name] = dict(
            permissionReport='fixed', optionalApplied=True, blockedDraftNotSaved=True, redactedOutput=True,
            originalTransfers=1, replacementKeyDenials=1, savedRevision='c'*64, initialRevision='d'*64,
            delayedProbes=[['GET', '/api/server/ping'], ['POST', '/api/assets'], [method, path]],
            refusedProbe=dict(method=method, path=path, status=403, count=6), phases=phases)
    before = dict(watcherPid=42, watcherStart='first', overviewUrl='http://127.0.0.1:31001/api', configSha256='1'*64)
    after = dict(watcherPid=43, watcherStart='second', overviewUrl='http://127.0.0.1:31002/api', configSha256='2'*64)
    updated = deepcopy(phases['optional']['history'])
    updated['row']['relative_path'] = 'probe.jpg'
    result['changedUrl'] = dict(
        ui=dict(sessionId=2, editorPid=44, editorStart='start', quitExit=0, before=before, refused=before.copy(),
                checked=before.copy(), applied=after, check='Connection check passed',
                refusal='Enter the API key for the new server URL on the Connection tab.',
                applyStatus='Connection verified and configuration applied'),
        savedUrl=before['overviewUrl'], appliedUrl=after['overviewUrl'], savedRevision='1'*64, appliedRevision='2'*64,
        originalChecks=1, connectionsBeforeKey=0, requestsBeforeKey=0, wrongCredentials=0,
        explicitChecks=1, applyProbes=1, originalUploads=0, replacementUploads=1, history=updated)
    return inputs, desktop, result


class CleanupPermissions(unittest.TestCase):
    def test_permission_observer_fits_windows_command_line(self):
        run = runpy.run_path(str(install.QA / 'windows_guest.py'))['run_ps']
        with patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '{}')) as call:
            run(OBS['observer_script']())
        command = subprocess.list2cmdline(call.call_args.args[0])
        self.assertLess(len(command.encode('utf-16-le')) // 2, 32767)

    @unittest.skipUnless(shutil.which('pwsh') or shutil.which('powershell.exe'), 'requires PowerShell')
    def test_waits_for_same_window_and_fresh_control_before_one_click(self):
        # Exercise the observer with in-memory UI Automation and Win32 substitutes only.
        guards = EDITOR[EDITOR.index('public static bool Foreground'):EDITOR.index('public static bool Wheel')]
        driver = REPORT[REPORT.index('function Assert-Editor'):REPORT.index('function Names')]
        self.assertNotIn('DllImport', guards + driver)
        script = r"""
$ErrorActionPreference='Stop'
Add-Type -TypeDefinition @'
using System;
namespace Windows.Automation {
    public class ElementNotAvailableException : Exception {}
    public enum TreeScope {Descendants}
    public enum Condition {TrueCondition}
    public static class AutomationElement {
        public static object Root;
        public static object FromHandle(IntPtr window) {return Root;}
    }
}
public static class PermissionWindow {
    public static bool Blocked;
    public static void SetForegroundWindow(IntPtr window) {
        if(!Blocked)NativeEditor.Focus=window;
    }
}
public static class NativeEditor {
    struct Point {public int X,Y;}
    public static IntPtr Focus,UnderCursor;
    public static int Clicks,LastX,Scroll;
    static Point Cursor;
    static uint Owner(IntPtr w) {return 7;}
    static IntPtr GetForegroundWindow() {return Focus;}
    static IntPtr WindowFromPoint(Point p) {return UnderCursor;}
    static bool SetCursorPos(int x,int y) {Cursor=new Point {X=x,Y=y};return true;}
    static bool GetCursorPos(out Point p) {p=Cursor;return true;}
    static void ClickHere() {Clicks++;LastX=Cursor.X;}
    static void mouse_event(uint a,uint b,uint c,uint d,UIntPtr e) {Scroll+=unchecked((int)d);}
""" + guards + r"""
}
'@
""" + driver + r"""
$editorWindow=[IntPtr]11
$identity=[pscustomobject]@{Id=7;HasExited=$false}
$activation=[pscustomobject]@{Requests=0;Allow=$false}
$activation | Add-Member ScriptMethod AppActivate {
    param([int]$processId)
    if($processId -ne 7){throw 'Wrong activation target'}
    $this.Requests++
    if($this.Allow){[NativeEditor]::Focus=$editorWindow}
    return $true # Even a successful request is not proof of foreground ownership.
}
$proc=[pscustomobject]@{Id=7;HasExited=$false;MainWindowHandle=$editorWindow}
$proc | Add-Member ScriptMethod Refresh {}
$node=[pscustomobject]@{Current=@{ProcessId=7;Name='Apply';IsOffscreen=$false;IsEnabled=$true
    ControlType=@{ProgrammaticName='ControlType.Button'}
    BoundingRectangle=@{Left=0;Top=10;Width=20;Height=10}}}
$root=[pscustomobject]@{Current=@{ProcessId=7;BoundingRectangle=$node.Current.BoundingRectangle}}
$root | Add-Member ScriptMethod FindAll {return $node}
[Windows.Automation.AutomationElement]::Root=$root
[NativeEditor]::UnderCursor=$editorWindow
function Start-Sleep([int]$Milliseconds){
    if($Milliseconds -ne 180){return}
    $script:aims++
    switch($script:aims){
        1 {$node.Current.BoundingRectangle=@{Left=50;Top=10;Width=20;Height=10}}
        2 {[NativeEditor]::Focus=[IntPtr]12}
        3 {[NativeEditor]::UnderCursor=[IntPtr]12}
        4 {$node.Current.Name='Apply to all'}
        5 {$identity.HasExited=$true}
    }
}
function Expect-Refusal([string]$reason){
    try {Click-Control Apply Button;throw 'Unexpected dispatch'}
    catch {if(-not $_.Exception.Message.Contains($reason)){throw}}
    if([NativeEditor]::Clicks -ne 0){throw 'Unsafe click'}
}
Expect-Refusal 'pointer'
if($aims -ne 3){throw 'Did not re-read bounds, focus and pointer ownership'}
[NativeEditor]::UnderCursor=$editorWindow
[NativeEditor]::Focus=[IntPtr]12
[PermissionWindow]::Blocked=$true
Expect-Refusal 'foreground'
if($activation.Requests -ne 1){throw 'Expected one request for activation'}
[PermissionWindow]::Blocked=$false
$node.Current.ProcessId=8
Expect-Refusal 'control'
$node.Current.ProcessId=7
$proc.MainWindowHandle=[IntPtr]12
Expect-Refusal 'window changed'
$proc.MainWindowHandle=$editorWindow
try {Click-Control Apply Button -Exact;throw 'Accepted changed label'}
catch {if(-not $_.Exception.Message.Contains('No safe Button target')){throw}}
$node.Current.Name='Apply'
Expect-Refusal 'window changed'
$identity.HasExited=$false
[NativeEditor]::Focus=[IntPtr]12
[PermissionWindow]::Blocked=$true
$activation.Allow=$true
Click-Control Apply Button -Exact
if($activation.Requests -ne 2){throw 'Did not reactivate the original editor'}
Wheel -240
if([NativeEditor]::Scroll -ne -240){throw 'Wrong scroll'}
if([NativeEditor]::Clicks -ne 1 -or [NativeEditor]::LastX -ne 60){throw 'Wrong target'}
"""
        with tempfile.TemporaryDirectory() as name:
            mock = Path(name) / 'mock.ps1'
            mock.write_text(script, encoding='ascii')
            shell = shutil.which('pwsh') or shutil.which('powershell.exe')
            result = subprocess.run([shell, '-NoProfile', '-NonInteractive', '-File', mock],
                                    capture_output=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr.decode(errors='replace'))

    def test_same_observers_on_standalone_and_combined_disc(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            files = install.observer_files(root/'single', 'cleanup-permissions', root)
            combined = install.observer_files(root/'combined', 'three-folders', root,
                                              portable_update=True, check_cleanup_permissions=True)
            self.assertTrue(files.items() <= combined.items())
            self.assertIn('tools/rust-qa/prototype/windows_live_apply.py', files)
            self.assertIn('tools/rust-qa/prototype/shipping-handover/windows/permission_report.py', files)
            self.assertIn('tools/rust-qa/prototype/shipping-handover/windows/changed_url.py', files)

    def test_separate_receipt_must_follow_sign_in_and_use_the_relocated_editor(self):
        inputs, desktop, result = example()
        inputs.update(trial='three-folders', portableUpdate=dict(checkCleanupPermissions=True))
        target = r'C:\ifw-ui\Portable Größe 50%=Fotos\immich-folder-watch.exe'
        login = b'{"previouslyVerified":"login"}'
        for variant in ('ok', 'different-folder', 'wrong-session', 'before-login', 'error', 'missing', 'changed-login'):
            with self.subTest(variant=variant), tempfile.TemporaryDirectory() as name:
                root = Path(name)
                stats = dict(desktop=desktop, portableLoginExplorer=29, portableLoginTarget=target,
                             portableLoginSession=3 if variant == 'wrong-session' else 2)
                if variant != 'before-login':
                    stats['portableLoginSha256'] = hashlib.sha256(login).hexdigest()
                editor = target.replace('Portable Größe', 'Other') if variant == 'different-folder' else target
                payload = json.dumps(dict(result, editor=editor)).encode()
                if variant == 'error':
                    install.save_cleanup_permissions(root, inputs, stats, b'CLEANUPFAILURE', base64.b64encode(b'failed'))
                elif variant != 'missing':
                    install.save_cleanup_permissions(root, inputs, stats, b'CLEANUPPERMISSIONS', base64.b64encode(payload))
                # The ordinary three-folder verifier has its own integration tests.
                final = login + (b' ' if variant == 'changed-login' else b'')
                with patch.object(install, 'validate_result'):
                    install.save_result(root, inputs, stats, base64.b64encode(final))
                self.assertEqual((root/'native-com1-result.json').read_bytes(), final)
                self.assertTrue(stats['uiResultAccepted'])
                self.assertEqual(stats['cleanupPermissionsAccepted'], variant == 'ok')
                if variant == 'ok':
                    self.assertEqual((root/'cleanup-permissions.json').read_bytes(), payload)
                    self.assertEqual(stats['cleanupPermissionsSha256'], hashlib.sha256(payload).hexdigest())
                else:
                    self.assertTrue((root/'cleanup-permissions-failure.json').exists())

    def test_url_switch_refuses_early_requests_and_changed_settings(self):
        inputs, desktop, result = example()
        for path, value in (
                ('connectionsBeforeKey', 1), ('requestsBeforeKey', 1), ('wrongCredentials', 1),
                ('explicitChecks', 0), ('applyProbes', 0), ('originalUploads', 1), ('replacementUploads', 0),
                ('ui.refusal', ''), ('ui.refused.overviewUrl', 'http://127.0.0.1:31002/api'),
                ('ui.checked.configSha256', '2'*64), ('ui.checked.watcherStart', 'reused'),
                ('ui.refused.watcherPid', 43), ('ui.applied.overviewUrl', 'http://127.0.0.1:31001/api'),
                ('ui.sessionId', 5), ('history.row.file_size', 0)):
            with self.subTest(path=path):
                changed = deepcopy(result)
                row = changed['changedUrl']
                *parents, field = path.split('.')
                for component in parents:
                    row = row[component]
                row[field] = value
                with self.assertRaises(ValueError):
                    install.validate_result(inputs, desktop, changed)
        del result['changedUrl']
        with self.assertRaises(KeyError):
            install.validate_result(inputs, desktop, result)

    def test_return_frame_and_reused_process_id(self):
        inputs, desktop, result = example()
        payload = json.dumps(result, separators=(',', ':')).encode()
        self.assertLessEqual(len(payload), 131072)
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            stats = dict(desktop=desktop)
            install.save_result(root, inputs, stats, base64.b64encode(payload))
            self.assertTrue(stats['uiResultAccepted'])
            self.assertEqual((root / 'native-com1-result.json').read_bytes(), payload)
            self.assertEqual(stats['nativeDesktopSha256'], hashlib.sha256(payload).hexdigest())

    def test_disagreeing_state_and_missing_checks_are_rejected(self):
        inputs, desktop, result = example()
        for field, value in (('keptWatcher', False), ('lateScopeIgnored', False), ('lateKeyIgnored', False),
                             ('scope', 'Optional for these settings'), ('configSha256', 'alternate'),
                             ('editorStart', '2026-12-11T12:00:00Z'), ('sessionId', 4)):
            with self.subTest(field=field), self.assertRaises(AssertionError):
                copy = deepcopy(result)
                copy['cases']['asset.download']['phases']['blocked'][field] = value
                install.validate_result(inputs, desktop, copy)
        for field, value in (('fileId', '43'), ('sha256', '0'*64), ('clock', 'later')):
            with self.subTest(field=field), self.assertRaises(AssertionError):
                copy = deepcopy(result)
                copy['cases']['asset.read']['phases']['reopened']['history'][field] = value
                install.validate_result(inputs, desktop, copy)
        result['cases']['album.update']['originalTransfers'] = 2
        with self.assertRaises(AssertionError):
            install.validate_result(inputs, desktop, result)


if __name__ == '__main__':
    unittest.main()

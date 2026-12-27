"""Synthetic COM1 and COM3 replay checks. No Windows program or server starts."""
import base64
import copy
from hashlib import sha256
import io
import json
import os
from pathlib import Path
import runpy
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch
import zipfile

import candidate_pair as pins
import folder_scope as scope
import folder_scope_peer as peer
import install
import verify_folder_scope as replay


class FolderDiagnostics(unittest.TestCase):
    marker = 'IFW_SCOPE_V1 initial inventory 271 80004005 1880 66086 1 0 2'

    def test_only_structured_folder_observations(self):
        for phase in ('initial', 'recursive', 'reopen'):
            try:
                raise RuntimeError(self.marker.replace('initial', phase) + '\r\n')
            except RuntimeError as exc:
                report = scope.failure_report(exc)
            self.assertEqual(report['frames'][-1][0], 'test_folder_scope.py')
            self.assertEqual(report['folder'], dict(phase=phase, step='inventory', scriptLine=271,
                             hresult='80004005', editorPid=1880, mainWindow=66086, editorActive=True,
                             windowForeground=False, receipts=2))
        unknown = self.marker.replace('66086 1 0 2', '0 -1 -1 -1')
        row = scope.failure_report(RuntimeError(unknown))['folder']
        for field in ('editorActive', 'windowForeground', 'receipts'):
            self.assertIsNone(row[field])

    def test_no_raw_or_ambiguous_stderr(self):
        raw = r'C:\private\example'
        for value in (raw, self.marker + ' ' + raw, raw + '\n' + self.marker, self.marker + '\n' + self.marker,
                      self.marker.replace('initial', 'arbitrary'), self.marker.replace('inventory', 'arbitrary'),
                      self.marker.replace('initial inventory', 'reopen save'), self.marker.replace('271', '0'),
                      self.marker.replace('80004005', 'untrusted'), self.marker.replace('1880', '4294967295'),
                      self.marker.replace('66086', '4294967296'), self.marker.replace('1 0 2', '2 0 2'),
                      self.marker.replace('1 0 2', '1 1 7'), self.marker.replace('271', '٢٧١')):
            self.assertEqual(scope.failure_report(RuntimeError(value)), dict(error='RuntimeError', frames=[]))
        self.assertNotIn('folder', scope.failure_report(ValueError(self.marker)))
        self.assertNotIn('folder', scope.failure_report(RuntimeError(self.marker, raw)))

    def test_combined_windows_command_length(self):
        qa = install.QA
        script = (runpy.run_path(str(qa/'windows_editor.py'))['EDITOR_HOST']
                  + (qa/'shipping-handover/windows/launch_controls.ps1').read_text('ascii')
                  + (qa/'windows_folder_default.ps1').read_text('ascii'))
        run = runpy.run_path(str(qa/'windows_guest.py'))['run_ps']
        with patch.object(subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '{}')) as call:
            run(script)
        command = subprocess.list2cmdline(call.call_args.args[0])
        self.assertLess(len(command.encode('utf-16-le')) // 2, 32767)

    @unittest.skipUnless(os.getenv('IFW_TEST_PWSH'), 'Local PowerShell required')
    def test_footer_invokes_only_the_current_foreground_button(self):
        source = (install.QA/'windows_folder_default.ps1').read_text('ascii')
        self.assertEqual(source.count("Invoke-FooterButton 'Save and apply'"), 2)
        self.assertEqual(source.count("Invoke-FooterButton 'Quit'"), 1)
        function = source[source.index('function Invoke-FooterButton'):source.index('function Read-Toggle')]
        # The Linux PowerShell runner has no Windows UI Automation assemblies.
        script = r"""
$ErrorActionPreference='Stop'
class NativeEditor {
    static [bool] Foreground([int]$id,[IntPtr]$window){return $id -eq 1880 -and $window -eq 66086}
}
$proc=[pscustomobject]@{Id=1880;MainWindowHandle=66086;HasExited=$false}
$script:count=0
function Find-Control($name,$kind) {
    if($kind -cne 'Button'){throw 'wrong kind'}
    $item=[pscustomobject]@{Current=$script:state}
    $item | Add-Member ScriptMethod GetCurrentPattern {
        if($args[0] -cne 'Invoke'){throw 'wrong pattern'}
        return $this
    }
    $item | Add-Member ScriptMethod Invoke {$script:count++}
    return $item
}
""" + function.replace('[Windows.Automation.InvokePattern]::Pattern', "'Invoke'") + r"""
foreach($name in 'Save and apply','Quit'){
    foreach($fault in 'none','process','label','role','offscreen','disabled','foreground','exit'){
        $state=@{Name=$name;ProcessId=1880;IsOffscreen=$false;IsEnabled=$true;
                 ControlType=@{ProgrammaticName='ControlType.Button'}}
        $proc.MainWindowHandle=66086
        $proc.HasExited=$false
        switch($fault){
            process {$state.ProcessId=1881}
            label {$state.Name+=' changed'}
            role {$state.ControlType.ProgrammaticName='ControlType.Text'}
            offscreen {$state.IsOffscreen=$true}
            disabled {$state.IsEnabled=$false}
            foreground {$proc.MainWindowHandle=99}
            exit {$proc.HasExited=$true}
        }
        $before=$count
        $failed=$false
        try {Invoke-FooterButton $name} catch {$failed=$true}
        if($failed -ne ($fault -ne 'none') -or $count-$before -ne [int]($fault -eq 'none')){
            throw "Unexpected invocation for $name with $fault"
        }
    }
}
"""
        subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive',
                        '-Command', script], check=True, timeout=20)

    @unittest.skipUnless(os.getenv('IFW_TEST_PWSH'), 'Local PowerShell required')
    def test_script_failure_stays_fatal_and_redacted(self):
        stubs = r"""
$ErrorActionPreference='Stop'
class NativeEditor {
    static [bool] Active([int]$id){return $true}
    static [bool] Foreground([int]$id,[IntPtr]$window){return $false}
    static [void] Restore([object]$cursor){}
    static [void] SetThreadDpiAwarenessContext([object]$prior){}
}
$proc=[pscustomobject]@{Id=1880;MainWindowHandle=[IntPtr]66086;HasExited=$true}
$identity=[IO.MemoryStream]::new()
function Click-Control {throw 'private path and UI text'}
function Find-Control {throw 'private path and UI text'}
"""
        script = stubs + (install.QA/'windows_folder_default.ps1').read_text('ascii')
        with tempfile.TemporaryDirectory() as name:
            for reopen, phase, step in [('no', 'initial', 'add'), ('yes', 'reopen', 'start')]:
                result = subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive',
                                         '-Command', script], capture_output=True, text=True, timeout=20,
                                        env=dict(os.environ, IFW_TEST_RECEIPTS=name, IFW_REOPEN_SCOPE=reopen))
                self.assertEqual(result.returncode, 1)
                self.assertEqual(result.stdout, '')
                self.assertNotIn('private', result.stderr)
                row = scope.failure_report(RuntimeError(result.stderr))['folder']
                self.assertEqual((row['phase'], row['step'], row['receipts']), (phase, step, 0))
                self.assertEqual((row['mainWindow'], row['editorActive'], row['windowForeground']),
                                 (66086, True, False))


def result(files):
    first = ['initial-root', 'initial-fence']
    nested = ['recursive-nested', 'reopened-nested']
    default = dict(initialToggle='Off', initialSavedScope=False, initialPosts=first, postedSamples=first+nested,
                   mappedFiles=sorted([n+'.jpg' for n in first] + ['Nested/'+n+'.jpg' for n in nested]),
                   reopenedMode='uploadNew', savedAlbum='', reopenedRecursive=True, savedYamlSha256='a'*64,
                   normalQuit=True, editorPid=1, watcherPids=[2, 3],
                   secondStart=dict(editorPid=4, watcherPid=5, visibleToggle='On', normalQuit=True))
    old, new = r'C:\Displayed source', r'C:\Externally saved source'
    ui = dict(baseline=dict(displayed=old, scanHeading='Last scan',
                            initial='0 uploaded  ·  0 downloaded  ·  0 unchanged  ·  0 pending  ·  0 failed'),
              stale=dict(displayed=old, afterScan=old, overviewDiagnosis='Sync error',
              outcome='Saved settings changed before the scan could start. Reload the profile.'),
              reload=dict(displayed=new), scan=dict(overviewAfterScan='Inactive', scanHeading='Last scan',
                  outcome='1 uploaded  ·  0 downloaded  ·  0 unchanged  ·  0 pending  ·  0 failed'),
              restart=dict(displayed=new, scanHeading='Last scan',
                  outcome='0 uploaded  ·  0 downloaded  ·  1 unchanged  ·  0 pending  ·  0 failed'))
    phases = {}
    for phase in scope.PHASES:
        position = 10 if phase == 'restart' else 6
        displayed = dict(ui[phase], phase='prepare' if phase == 'baseline' else phase,
                         window=position, editorPid=position)
        snapshot = dict(originals={n: dict(id=i+1, sha256=files[n]) for i, n in enumerate((scope.OLD, scope.NEW))},
                        revision='b'*64, rows=[], clock=None)
        if phase in ('scan', 'restart'):
            snapshot.update(clock='now', rows=[dict(source_path=new, relative_path=scope.NEW,
                                                    asset_id='asset', status=0, direction=0)])
        phases[phase] = dict(ui=displayed, snapshot=snapshot)
    scan = dict(displayedRevision='a'*64, externallySavedRevision='b'*64, scanCase='fixed', phases=phases)
    return dict(standardUser=True, architecture='AMD64', session=12, sourceRevision=pins.PARENT_EDIT,
                folderSessionSha256=scope.FOLDER_SESSION,
                sha256=pins.PARENT_PAIR, packageSha256=pins.PARENT_PACKAGE, profilesRemoved=True,
                folderDefaultDesktop=default, scanRevision=scan)


class FolderScope(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        job = self.root/'job'
        job.mkdir()
        files = install.observer_files(job, scope.MODE, self.root)
        self.assertEqual(files, {p.name: sha256(p.read_bytes()).hexdigest() for p in job.iterdir()})
        self.assertNotEqual(files[scope.OLD], files[scope.NEW])
        for key in ('windows_guest.py', 'windows_folder_default.py', 'scan_revision.py',
                    'real_immich_guest.py', 'folder_scope.py'):
            compile((job/key).read_bytes(), key, 'exec')
        files.update({'app/'+name: checksum for name, checksum in pins.PARENT_PAIR.items()})
        self.inputs = dict(trial=scope.MODE, files=files, revision=pins.PARENT_EDIT, packageSha256=pins.PARENT_PACKAGE,
                           folderSessionSha256=scope.FOLDER_SESSION)
        self.desktop = dict(fs='NTFS', label='IFWDesktop', user='ifw-ui', administrator=False, session=12,
                            explorer=123, preparationMediumAbsent=True, logonCleanup=True)
        self.guest = result(files)

    def test_fresh_seed_only(self):
        iso, runtime, package, receipt = (self.root/n for n in ('setup.iso', 'python.zip', 'pair.zip', 'pair.json'))
        iso.write_bytes(b'iso')
        runtime.write_bytes(b'python')
        (self.root/'OVMF_VARS_4M.qcow2').write_bytes(b'firmware')
        entries = {}
        with zipfile.ZipFile(package, 'w') as archive:
            for name in install.PACKAGE_FILES:
                body = (pins.PARENT_EDIT if name == 'REVISION.txt' else name).encode()
                archive.writestr('immich-folder-watch-windows-x64/'+name, body)
                entries[name] = sha256(body).hexdigest()
        checksum = replay.digest(package)
        install.write_json(receipt, dict(revision=pins.PARENT_EDIT, entries=entries,
                                         packageSha256=checksum, repeatSha256=checksum))
        scripts = {}

        def capture(path, label, directory):
            if label == 'IFWGUISEED':
                scripts[trial] = (directory/'session.ps1').read_bytes()
            path.write_bytes(b'fixture')

        standard = (install.HERE/'session.ps1').read_bytes()
        with (patch.multiple(install.bootstrap, FIRMWARE=self.root, ISO_SHA=replay.digest(iso),
                             PYTHON_SHA=replay.digest(runtime)),
              patch.object(install, 'make_dvd', capture),
              patch.object(install.subprocess, 'check_output', return_value='DLL Name: ucrtbase.dll'),
              patch.object(install, 'product_observer', return_value=dict(check_package=Mock(),
                           stage_session=scope.stage_session, stage=scope.stage))):
            for trial in ('connection-history', scope.MODE):
                root = self.root/trial
                root.mkdir()
                inputs = install.prepare(root, iso, runtime, package, receipt, 'encrypted-local', trial, root)
                manifest = install.manifest(inputs, inputs['files'])
                if trial == scope.MODE:
                    self.assertEqual(inputs['folderSessionSha256'], sha256(scripts[trial]).hexdigest())
                    self.assertEqual(manifest['folderSessionSha256'], replay.verify_session(inputs, self.guest))
                else:
                    self.assertNotIn('folderSessionSha256', manifest)
                    self.assertNotIn('folderSessionSha256', inputs)
        self.assertEqual(standard, scripts['connection-history'])
        self.assertEqual(standard, (install.HERE/'session.ps1').read_bytes())
        self.assertEqual(scripts[scope.MODE].count(b"'folder-scope'"), 4)
        self.assertEqual(scripts[scope.MODE], scope.session_script(standard))

    def test_unreviewed_seed_or_runtime_is_refused(self):
        script = self.root/'session.ps1'
        script.write_bytes(b'changed')
        with self.assertRaisesRegex(ValueError, 'standard session script'):
            scope.stage_session(self.root)
        self.assertEqual(script.read_bytes(), b'changed')
        for inputs, result in [(dict(self.inputs, folderSessionSha256=scope.STANDARD_SESSION), self.guest),
                               (self.inputs, dict(self.guest, folderSessionSha256=scope.STANDARD_SESSION))]:
            with self.assertRaisesRegex(ValueError, 'login script'):
                replay.verify_session(inputs, result)

    def test_guest_observation_and_pair(self):
        install.validate_result(self.inputs, self.desktop, self.guest)
        with self.assertRaises(ValueError):
            install.product_observer(scope.MODE)['check_package'](pins.PARENT_EDIT, pins.PARENT_PACKAGE, pins.BATCH_PAIR)
        with self.assertRaisesRegex(ValueError, 'standalone encrypted-local'):
            install.prepare(None, None, None, None, None, 'qcow2', scope.MODE, None)

    def test_refused_observations(self):
        for mutate in (lambda d, p: d['initialPosts'].append('initial-nested'),
                       lambda d, p: d['mappedFiles'].pop(), lambda d, p: d['secondStart'].update(normalQuit=False),
                       lambda d, p: p['stale']['snapshot'].update(rows=[{}]),
                       lambda d, p: p['reload']['ui'].update(displayed='wrong'),
                       lambda d, p: p['restart']['snapshot']['originals'][scope.NEW].update(id=7),
                       lambda d, p: p['restart']['snapshot']['rows'][0].update(asset_id='different')):
            observation = copy.deepcopy(self.guest)
            mutate(observation['folderDefaultDesktop'], observation['scanRevision']['phases'])
            stats = dict(desktop=self.desktop)
            payload = json.dumps(observation).encode()
            install.save_result(self.root, self.inputs, stats, base64.b64encode(payload))
            self.assertFalse(stats['uiResultAccepted'])
            self.assertEqual((self.root/'native-com1-result.json').read_bytes(), payload)
            with self.assertRaises(RuntimeError):
                install.require_combined_checks(self.inputs, stats)

    def test_exact_counts_below_last_scan(self):
        for phase, field, before, after in [
                ('baseline', 'scanHeading', 'Last scan', 'Activity log'),
                ('scan', 'outcome', '1 uploaded', '11 uploaded'),
                ('scan', 'outcome', '0 failed', '1 failed'),
                ('restart', 'outcome', '1 unchanged', '11 unchanged')]:
            with self.subTest(phase=phase, after=after):
                scan = copy.deepcopy(self.guest['scanRevision'])
                ui = scan['phases'][phase]['ui']
                ui[field] = ui[field].replace(before, after)
                with self.assertRaisesRegex(ValueError, 'last scan counts'):
                    scope.verify_scan(self.inputs['files'], scan)

    def run_peer(self, extra=None, wrong_bytes=False):
        attempt = self.root/'immich/attempt-1'
        attempt.mkdir(parents=True)
        photos = {n: (self.root/n).read_bytes() for n in (scope.OLD, scope.NEW)}
        for n, data in photos.items():
            (attempt/n).write_bytes(data)
        project = 'ifw-proto-'+'a'*32
        ready = dict(sourceRevision=pins.PARENT_EDIT, packageSha256=pins.PARENT_PACKAGE, composeProject=project,
                     serverImage=peer.SERVER['SERVER'], version=dict(major=3, minor=4, patch=2),
                     containerLimitsMiB=peer.SERVER['WINDOWS_FIXTURE_LIMITS_MIB'], hostAvailableBeforeStart=9*1024**3,
                     photos={n: sha256(data).hexdigest() for n, data in photos.items()})
        peer.save(attempt/'ready.json', ready)
        peer.save(attempt/'cleanup.json', dict(project=project, containers=[], volumes=[], networks=[]))
        messages = []
        scan = self.guest['scanRevision']
        for phase in scope.PHASES:
            if phase == extra:
                messages.append(dict(method='GET', path='/api/server/ping'))
            if phase == 'scan':
                messages.append(dict(method='POST', path='/api/assets'))
            messages.append(dict(check=phase, snapshot=scan['phases'][phase]['snapshot']))
        wire = io.BytesIO(b''.join(peer.PREFIX+json.dumps(m).encode()+b'\n' for m in messages))
        assets = []

        def forward(origin, key, msg, uploads):
            if msg['method'] == 'POST':
                assets.append(dict(id='asset', originalFileName=scope.NEW))
                uploads.append(dict(id='asset', status=201))
                return dict(status=201)
            return dict(status=200)

        api = Mock(url='http://127.0.0.1:1234')
        api.call.return_value = photos[scope.OLD if wrong_bytes else scope.NEW]
        with patch.object(peer, 'forward', side_effect=forward), patch.object(peer, 'inventory', return_value=assets):
            peer.exchange(Mock(), wire, api, 'fixture', attempt, ready)
        self.assertEqual(api.call.call_count, 2)
        return attempt

    def test_matching_local_and_remote_proofs(self):
        attempt = self.run_peer()
        scan = self.guest['scanRevision']
        self.assertEqual(replay.verify_server(self.root, self.inputs, scan), replay.digest(attempt/'server.json'))
        scan['phases']['scan']['snapshot']['clock'] = 'other'
        with self.assertRaisesRegex(ValueError, 'COM1 and COM3'):
            replay.verify_server(self.root, self.inputs, scan)

    def test_refusal_contact(self):
        with self.assertRaises(AssertionError):
            self.run_peer(extra='stale')

    def test_reload_contact(self):
        with self.assertRaises(AssertionError):
            self.run_peer(extra='reload')

    def test_wrong_immich_original(self):
        with self.assertRaises(AssertionError):
            self.run_peer(wrong_bytes=True)


if __name__ == '__main__':
    unittest.main()

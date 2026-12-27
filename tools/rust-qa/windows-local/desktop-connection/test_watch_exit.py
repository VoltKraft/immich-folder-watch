"""Host-only checks. No program, Windows observer, VM or network is started."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import runpy
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import candidate_pair as pins
import install
import verify_snapshot_batch as replay
import watch_exit as trial


class WatchExit(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        job = self.root/'job'
        job.mkdir()
        files = install.observer_files(job, trial.MODE, self.root)
        self.assertEqual(files, {p.name: trial.digest(p) for p in job.iterdir()})
        self.assertEqual(set(files), {'watch_exit.py','watch_exit.ps1','worker_flow.py',
                                      'windows_editor.py','windows_guest.py','candidate_pair.py'})
        files.update({'app/'+name: checksum for name, checksum in pins.RUST_2862_PAIR.items()})
        files['app/REVISION.txt'] = sha256(pins.RUST_2862.encode()).hexdigest()
        self.inputs = dict(trial=trial.MODE, files=files, revision=pins.RUST_2862,
                           packageSha256=pins.RUST_2862_PACKAGE, watchExitSessionSha256=trial.SESSION,
                           pythonSha256=install.bootstrap.PYTHON_SHA)
        manifest = install.manifest(self.inputs, files)
        self.inputs['manifestSha256'] = sha256((json.dumps(manifest,indent=2)+'\n').encode()).hexdigest()
        self.desktop = dict(session=7, explorer=11, fs='NTFS', label='IFWDesktop', user='ifw-ui',
                            administrator=False, preparationMediumAbsent=True, logonCleanup=True)
        editor = dict(pid=10, created=12, session=7, hwnd=411)
        child = dict(parent=10, session=7, sha256=pins.RUST_2862_PAIR[trial.WORKER],
                     exactProfile=True, verb='watch', revision='a'*64)
        ui = dict(editor=editor, atError=editor.copy(), afterRestart=editor.copy(), explorer=11,
                  first=dict(child,pid=20,created=15), second=dict(child,pid=22,created=21),
                  unexpectedExit=0xffffffff, errorTitle='Sync error', diagnostic='Worker exited with exit code: 0xffffffff',
                  start='Start watching', stop='Stop watching', errorCleared=True, noAutomaticRestart=True,
                  watchExit=0, editorExit=0)
        rows = [[1,'first.jpg','synthetic-photo-id',0],[2,'next.jpg','after-restart-id',0]]
        self.result = dict(sourceRevision=pins.RUST_2862, packageSha256=pins.RUST_2862_PACKAGE,
                           watchExitSessionSha256=trial.SESSION, sha256=pins.RUST_2862_PAIR,
                           standardUser=True, architecture='AMD64', profilesRemoved=True, ui=ui,
                           committed=rows, beforeExit=deepcopy(rows[:1]), afterQuit=deepcopy(rows),
                           uploaded=[sha256(b).hexdigest() for b in trial.PHOTOS.values()],
                           committedClock='2026-01-02T00:00:00Z', afterQuitClock='2026-01-02T00:00:00Z',
                           beforeClock='2026-01-01T00:00:00Z', watchStarts=2, watchStops=1,
                           yamlBefore='a'*64, yamlAfter='a'*64)

    def test_exit_and_restart_are_bound_to_the_same_editor_and_profile(self):
        install.validate_result(self.inputs, self.desktop, self.result)
        for key, wrong in [('ui.first.pid',22), ('ui.first.parent',13), ('ui.first.sha256','b'*64),
                           ('ui.first.verb','check'), ('ui.first.exactProfile',False), ('ui.second.revision','b'*64),
                           ('ui.second.created',15), ('ui.second.session',3), ('ui.atError.hwnd',423),
                           ('ui.afterRestart.pid',4), ('ui.explorer',45), ('ui.unexpectedExit',0),
                           ('ui.unexpectedExit',259), ('ui.errorTitle',''), ('ui.diagnostic','Worker exited with exit code: 1'),
                           ('ui.start','Restart'), ('ui.noAutomaticRestart',False), ('ui.stop','Start watching'),
                           ('ui.errorCleared',False), ('ui.editorExit',1), ('ui.watchExit',2),
                           ('beforeExit',[]), ('afterQuit',[]), ('committedClock',self.result['beforeClock']),
                           ('watchStarts',3), ('watchStops',2), ('uploaded',self.result['uploaded'] * 2),
                           ('profilesRemoved',False), ('yamlAfter','b'*64), ('watchExitSessionSha256',trial.STANDARD)]:
            bad = deepcopy(self.result)
            fields = key.split('.')
            node = bad
            for field in fields[:-1]:
                node = node[field]
            node[fields[-1]] = wrong
            with self.subTest(key=key), self.assertRaises(ValueError):
                trial.verify(self.inputs, self.desktop, bad)
        for name in self.inputs['files']:
            if name == 'app/REVISION.txt':
                continue
            bad = deepcopy(self.inputs)
            bad['files'][name] = 'b'*64
            with self.subTest(name=name), self.assertRaises(ValueError):
                trial.verify(bad, self.desktop, self.result)

    def test_host_replay_binds_native_bytes_and_manifest(self):
        native = self.root/'native-com1-result.json'
        install.write_json(native, self.result)
        install.write_json(self.root/'result.json', self.result)
        stats = dict(seedEjected=True, productObserverAccepted=True, uiResultAccepted=True, desktop=self.desktop,
                     nativeDesktopSha256=trial.digest(native))
        install.write_json(self.root/'installation.json', stats)
        pin = {key:self.inputs[key] for key in ('revision','packageSha256')}
        entries = {name:self.inputs['files']['app/'+name] for name in install.PACKAGE_FILES}
        with (patch.object(replay, 'package', return_value=(pin, entries)),
              patch.object(replay, 'boot', return_value=(self.inputs,stats))):
            self.assertEqual(trial.replay(self.root,None,None,3072)['watchers'], [20,22])
            native.write_bytes(native.read_bytes()+b'\n')
            with self.assertRaises(ValueError):
                trial.replay(self.root,None,None,3072)

    def test_no_snapshot_no_rdp_no_plain_disk(self):
        for storage, kwargs in [('qcow2',{}),('encrypted-local',{'snapshot_files':{}}),
                                ('encrypted-local',{'console_login':True}),('encrypted-local',{'connected_service':True}),
                                ('encrypted-local',{'service_rdp_guard':True})]:
            with self.subTest(storage=storage, kwargs=kwargs), self.assertRaises(ValueError):
                install.prepare(self.root,None,None,None,None,storage,trial.MODE,self.root,**kwargs)
        with self.assertRaises(ValueError):
            trial.guest(self.root/trial.GUI,self.root/'result-1.json')

    def test_only_opt_in_changes_the_login(self):
        iso, runtime, kit, receipt = [self.root/n for n in ('setup.iso','python.zip','pair.zip','pair.json')]
        iso.write_bytes(b'iso')
        runtime.write_bytes(b'python')
        (self.root/'OVMF_VARS_4M.qcow2').write_bytes(b'firmware')
        entries = {}
        with zipfile.ZipFile(kit,'w') as archive:
            for name in install.PACKAGE_FILES:
                data = (pins.RUST_2862 if name == 'REVISION.txt' else name).encode()
                archive.writestr('immich-folder-watch-windows-x64/'+name,data)
                entries[name] = sha256(data).hexdigest()
        checksum = trial.digest(kit)
        install.write_json(receipt,dict(revision=pins.RUST_2862,entries=entries,packageSha256=checksum,repeatSha256=checksum))
        def capture(path,label,directory):
            if label == 'IFWGUISEED':
                logins.append((directory/'session.ps1').read_bytes())
            path.write_bytes(b'fixture')
        logins = []
        observer = install.product_observer(trial.MODE)
        with (patch.multiple(install.bootstrap,FIRMWARE=self.root,ISO_SHA=trial.digest(iso),PYTHON_SHA=trial.digest(runtime)),
              patch.object(install,'make_dvd',capture),
              patch.object(install.subprocess,'check_output',return_value='DLL Name: ucrtbase.dll'),
              patch.object(install,'product_observer',return_value=dict(observer,check_package=lambda *a:None))):
            for mode in ('connection-history',trial.MODE):
                root = self.root/mode
                root.mkdir()
                inputs = install.prepare(root,iso,runtime,kit,receipt,'encrypted-local',mode,root)
                manifest = install.manifest(inputs,inputs['files'])
                self.assertEqual(manifest.get('watchExitSessionSha256'),trial.SESSION if mode == trial.MODE else None)
        self.assertEqual(logins[0],(install.HERE/'session.ps1').read_bytes())
        self.assertEqual(sha256(logins[1]).hexdigest(),trial.SESSION)
        self.assertEqual(logins[1].count(b"'watch-exit'"),4)
        (self.root/'session.ps1').write_bytes(logins[0]+b'\n')
        with self.assertRaises(ValueError):
            trial.stage_session(self.root)

    def test_sqlite_readback_requires_one_account_clock(self):
        active = self.root/'active'
        active.mkdir()
        db = sqlite3.connect(active/'sync-state.db')
        self.addCleanup(db.close)
        db.executescript("""
            CREATE TABLE sync_entries(relative_path TEXT, asset_id TEXT, status INTEGER);
            INSERT INTO sync_entries VALUES ('first.jpg','synthetic-photo-id',0);
            CREATE TABLE sync_account_status(last_successful_sync_utc TEXT);
            INSERT INTO sync_account_status VALUES ('time');
        """)
        self.assertEqual(trial.snapshot(self.root),([(1,'first.jpg','synthetic-photo-id',0)],'time'))
        db.execute("INSERT INTO sync_account_status VALUES ('other')")
        db.commit()
        with self.assertRaises(ValueError):
            trial.snapshot(self.root)

    @unittest.skipUnless(os.getenv('IFW_TEST_PWSH'), 'Local PowerShell parser required')
    def test_parser_and_unique_child_without_real_processes(self):
        shutil.copyfile(install.HERE/'session.ps1',self.root/'session.ps1')
        trial.stage_session(self.root)
        host = runpy.run_path(str(install.QA/'windows_editor.py'))['EDITOR_HOST']
        body = (install.HERE/'watch_exit.ps1').read_text('ascii')
        (self.root/'observe.ps1').write_text(host+body)
        # Exercise only the command and child filters with synthetic rows, never the process actions.
        function = body[body.index('function Test-WatchCommand'):body.index('function Confirm-Watch')]
        command = function + r"""
$ErrorActionPreference='Stop'
foreach($name in 'session.ps1','observe.ps1'){
    $issues=$null
    $null=[Management.Automation.Language.Parser]::ParseFile((Join-Path $PWD $name),[ref]$null,[ref]$issues)
    if($issues){throw ($issues | Out-String)}
}
$image='C:\ifw-ui\app\immich-folder-watch-worker.exe'
$profilePath='C:\ifw-ui\watch-exit-01_x9b3z\profile'
$revision='b'*64
$line='"'+$image+'" --profile '+$profilePath+' watch --progress --connection-status --connection-details --expect-revision '+$revision
if(-not (Test-WatchCommand $line $image $profilePath $revision)){throw 'Rejected exact match'}
foreach($wrong in @($line.Replace(' watch ',' check '),$line.Replace('watch-exit','wrong'),
    $line.Replace('app','alt'),$line.Replace($revision,'f'*64),($line+' --follow'),($line+' watch'),
    $line.Replace(' watch ',' --expect-profile default watch '))){
    if(Test-WatchCommand $wrong $image $profilePath $revision){throw 'Accepted non-matching child'}
}
$proc=[pscustomobject]@{Id=800}
$worker=$image
$session=1
$env:IFW_EDITOR_PROFILE=$profilePath
$env:IFW_REVISION=$revision
function Get-CimInstance($class,$Filter) {
    if($class -cne 'Win32_Process' -or $Filter -cne 'ParentProcessId=800'){throw 'Missing parent filter'}
    $script:rows
}
$watch=[pscustomobject]@{Name='immich-folder-watch-worker.exe';CommandLine=$line;ExecutablePath=$image
    ParentProcessId=800;ProcessId=900;SessionId=1}
$check=$watch.PSObject.Copy()
$check.CommandLine=$line.Replace(' watch ',' check ')
$script:rows=@($watch,$check)
if((Find-Watch).ProcessId -ne 900){throw 'Missed unique watcher'}
$script:rows=@($check)
if(Find-Watch){throw 'Selected checker'}
foreach($fault in 'duplicate','wrong-session','wrong-parent','unreadable','wrong-image') {
    $other=$watch.PSObject.Copy()
    $script:rows=@($other)
    switch($fault){
        'duplicate' {$script:rows+=@($watch)}
        'wrong-session' {$other.SessionId=2}
        'wrong-parent' {$other.ParentProcessId=123}
        'unreadable' {$other.CommandLine=$null}
        'wrong-image' {$other.ExecutablePath='other'}
    }
    $failed=$false
    try {$null=Find-Watch} catch {$failed=$true}
    if(-not $failed){throw "Accepted $fault"}
}
"""
        subprocess.run([os.environ['IFW_TEST_PWSH'],'-NoProfile','-NonInteractive','-Command',command],
                       cwd=self.root,env=dict(os.environ, HOME=str(self.root), DOTNET_CLI_HOME=str(self.root),
                                              POWERSHELL_TELEMETRY_OPTOUT='1'),check=True,timeout=25)


if __name__ == '__main__':
    unittest.main()

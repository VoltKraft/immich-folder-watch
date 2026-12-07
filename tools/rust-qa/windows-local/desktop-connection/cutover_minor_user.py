"""Follow the original user's registered copy through a 3.0.5 to 3.0.6 MSI transaction."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time


BODY = b'\xff\xd8new original after the installed Rust minor update\xff\xd9'


def hidden_worker(editor, dest, stage, clock, desktop, wpf):
    script = """
        $ErrorActionPreference='Stop'
        $app=Get-Process -Id ([int]$env:IFW_MINOR_PID)
        $until=[DateTime]::UtcNow.AddSeconds(35)
        do {
            $app.Refresh()
            $watch=@(Get-CimInstance Win32_Process -Filter ('ParentProcessId='+$app.Id) | Where-Object {
                $_.Name -ieq 'immich-folder-watch-worker.exe' -and $_.CommandLine.Contains($env:IFW_MINOR_PROFILE) -and
                    $_.CommandLine -match '\\s"?watch"?(?:\\s|$)'
            })
            if($watch.Count -eq 1){break}
            Start-Sleep -Milliseconds 200
        } until([DateTime]::UtcNow -gt $until)
        if($watch.Count -ne 1 -or $app.MainWindowHandle -ne 0){throw 'Expected one hidden editor and watcher.'}
        $sharing=0
        try {
            $file=[IO.File]::Open($watch[0].ExecutablePath,'Open','Read','None')
            $file.Dispose()
        } catch { $sharing=$_.Exception.GetBaseException().HResult -band 65535 }
        if($sharing -ne 32){throw "Expected sharing violation 32 on the installed running worker, got $sharing."}
        @{editorPid=$app.Id;workerPid=$watch[0].ProcessId;worker=$watch[0].ExecutablePath;hidden=$true;
          exclusiveReadError=$sharing}|ConvertTo-Json -Compress
    """
    with subprocess.Popen([editor,'--background'],cwd=editor.parent) as proc:
        try:
            env = dict(os.environ,IFW_MINOR_PID=str(proc.pid),IFW_MINOR_PROFILE=str(dest))
            before = wpf['WINDOWS']['run_ps'](script,env=env)
            assert Path(before['worker']) == editor.with_name('immich-folder-watch-worker.exe')
            refused = stage('minor-active')
            after = wpf['WINDOWS']['run_ps'](script,env=env)
            assert after == before and refused['exitCode'] == 1603
            subprocess.run([editor],cwd=editor.parent,check=True,timeout=25)
            quit_result = desktop['powershell']('quit',editor,dest,proc.pid,clock=clock,unchanged=2)
            assert quit_result['workerPid'] == before['workerPid'] and proc.wait(timeout=20) == 0
            observed = wpf['WINDOWS']['run_ps'](
                "$f=[IO.File]::Open($env:IFW_MINOR_FILE,'Open','Read','None'); $f.Dispose(); @{exclusiveReadError=0}|ConvertTo-Json -Compress",
                env=dict(os.environ,IFW_MINOR_FILE=before['worker']))
            assert observed['exclusiveReadError'] == 0
            return dict(before=before,after=after,quit=quit_result,afterQuit=observed)
        finally:
            if proc.poll() is None:
                proc.terminate()


def apply(editor, dest, stage, clock, desktop, wpf, guided, server, rows):
    active = dest/'active'
    db = active/'sync-state.db'
    claim = guided['CLAIM']
    initial = dict(claimBefore=wpf['digest'](claim),profileIdBefore=dest.stat().st_ino,databaseIdBefore=db.stat().st_ino)
    original_uploads = list(server.uploads)
    hidden = hidden_worker(editor,dest,stage,clock,desktop,wpf)
    assert wpf['rows'](active,stopped=True) == rows
    rollback = stage('minor-rollback')
    assert rollback['exitCode'] == 1603 and wpf['rows'](active,stopped=True) == rows
    update = stage('minor-update')
    assert update['exitCode'] == 0
    restored = wpf['rows'](active,stopped=True)
    identity = dict(claimAfter=wpf['digest'](claim),profileIdAfter=dest.stat().st_ino,databaseIdAfter=db.stat().st_ino)
    assert all(identity[k+'After'] == initial[k+'Before'] for k in ('claim','profileId','databaseId'))
    assert rows == restored
    committed = dict(**initial, **identity, hidden=hidden, before=rows, after=restored)
    checkpoint = Path('C:/ifw-ui/verified-minor-install.json')
    with checkpoint.open('x', encoding='utf-8') as receipt:
        json.dump(committed, receipt)
    script = r"""
        $key=[Microsoft.Win32.Registry]::LocalMachine.OpenSubKey('SYSTEM\CurrentControlSet\Control\Session Manager')
        if($null -eq $key){throw 'Cannot read the Session Manager registry key.'}
        try {$paths=@($key.GetValue('PendingFileRenameOperations',$null))} finally {$key.Dispose()}
        $relevant=@($paths | Where-Object {$_ -and $_.IndexOf($env:IFW_MINOR_DIR,[StringComparison]::OrdinalIgnoreCase) -ge 0})
        @{queuedInstalledPaths=$relevant}|ConvertTo-Json -Compress
    """
    deferred = wpf['WINDOWS']['run_ps'](script,env=dict(os.environ,IFW_MINOR_DIR=str(editor.parent)))
    assert deferred['queuedInstalledPaths'] == []
    photo = wpf['MEDIA']/'after-minor.jpg'
    server.upload_receipt = {'id':'after-minor-id'}
    visits = []
    for fresh in (True,False):
        opened = desktop['powershell']('open',editor,dest,clock=clock,unchanged=2 if fresh else 3)
        pid = opened['editorPid']
        try:
            hashes = {k+'Sha256':wpf['digest'](Path(opened[k])) for k in ('editor','worker')}
            for key, name in [('editorSha256','immich-folder-watch.exe'),('workerSha256','immich-folder-watch-worker.exe')]:
                assert hashes[key] == update['files'][name]
            if fresh:
                assert server.uploads == original_uploads
                with photo.open('xb') as stream:
                    stream.write(BODY)
                until = time.monotonic()+70
                while time.monotonic() < until:
                    current = wpf['rows'](active,stopped=False)
                    entries = current['sync_entries']
                    if entries[:-1] == rows['sync_entries'] and entries[-1]['asset_id'] == 'after-minor-id':
                        break
                    time.sleep(.25)
                else:
                    raise RuntimeError('The installed updated watcher did not commit the next photo.')
                clock = current['sync_account_status'][0]['last_successful_sync_utc']
            quit_result=desktop['powershell']('quit',editor,dest,pid,clock=clock,unchanged=None if fresh else 3)
            assert opened['workerPid'] == quit_result['workerPid']
            visits.append(dict(quit_result,**hashes))
        except BaseException:
            subprocess.run(['taskkill','/pid',str(pid),'/t','/f'],capture_output=True)
            raise
        snapshot=wpf['rows'](active,stopped=True)
        if fresh: transferred = snapshot
        else: assert snapshot == transferred
        assert server.uploads == [*original_uploads,BODY]
    return dict(**committed,pendingRename=deferred,afterTransfer=transferred,restart=snapshot,
                photo=guided['photo'](photo),uploads=[hashlib.sha256(BODY).hexdigest()],sessions=visits)

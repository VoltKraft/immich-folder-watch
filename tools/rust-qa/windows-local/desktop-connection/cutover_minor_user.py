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


def inspect_late_editor(editor, dest, wpf):
    """Open the installed editor in the current user's console and close its own window."""
    try:
        process = subprocess.Popen([editor], cwd=editor.parent)
    except OSError as error:
        if error.winerror != 32:
            raise
        outcome = wpf['WINDOWS']['run_ps']("@{session=(Get-Process -Id $PID).SessionId}|ConvertTo-Json -Compress")
        return dict(outcome, createError=32)
    with process as proc:
        try:
            outcome = wpf['WINDOWS']['run_ps'](r"""
                $ErrorActionPreference='Stop'
                $p=Get-Process -Id ([int]$env:IFW_LATE_PID)
                $session=$p.SessionId
                Add-Type -AssemblyName UIAutomationClient
                . (Join-Path $env:IFW_LATE_TOOLS 'launch_controls.ps1')
                $gui=$env:IFW_LATE_GUI
                $label=Wait-LabelText $p @('os error 32','Overview','Übersicht')
                $p.Refresh()
                $title=$p.MainWindowTitle
                $window=$p.MainWindowHandle.ToInt64()
                $until=[DateTime]::UtcNow.AddSeconds(45)
                while(![IO.File]::Exists('C:\ifw-runtime\msi-state\minor-bound-ended.ready')){
                    if([DateTime]::UtcNow -gt $until){throw 'Installer did not return while the editor was open.'}
                    Start-Sleep -Milliseconds 80
                }
                $normalWatcher=$false
                if(!$label.Contains('os error 32')){
                    $w=@(Watcher $p)
                    if($w.Count -ne 1 -or !$w[0].CommandLine.Contains($env:IFW_LATE_PROFILE)){
                        throw 'Expected the original imported profile after the refused update.'
                    }
                    $normalWatcher=$true
                }
                Quit-Editor $p
                @{pid=$p.Id;session=$session;hwnd=$window;title=$title;label=$label;
                  normalWatcher=$normalWatcher}|ConvertTo-Json -Compress
            """, env=dict(os.environ,IFW_LATE_PID=str(proc.pid),IFW_LATE_TOOLS=str(Path(__file__).parent),
                          IFW_LATE_GUI=str(editor),IFW_LATE_PROFILE=str(dest)))
            outcome['exit'] = proc.wait(timeout=15)
            return outcome
        finally:
            if proc.poll() is None:
                proc.terminate()


def bound_overlap(stage, editor, dest, rows, wpf, server):
    from concurrent.futures import ThreadPoolExecutor
    state = Path('C:/ifw-runtime/msi-state')
    work = Path('C:/ifw-ui')
    baseline = list(server.uploads)
    supplemental = state/'minor-bound-observation.json'
    with ThreadPoolExecutor(max_workers=1) as tasks:
        installation = tasks.submit(stage,'minor-rollback')
        while not (state/'minor-bound-start.ready').is_file():
            if supplemental.is_file():
                return installation.result(), json.loads(supplemental.read_bytes())
            if installation.done():
                installation.result()
                raise ValueError('The bound client did not report its reservation.')
            time.sleep(.005)
        desktop = {}
        try:
            desktop = inspect_late_editor(editor, dest, wpf)
        except (RuntimeError, ValueError, OSError, subprocess.SubprocessError) as error:
            desktop['error'] = str(error)[-1200:]
        finally:
            (work/'minor-editor-closed').touch(exist_ok=False)
        outcome = installation.result()
    observation = json.loads(supplemental.read_bytes())
    answer = work/'minor-batch-answer.json'
    if answer.is_file():
        observation['batch'] = json.loads(answer.read_bytes())
    observation['desktop'] = desktop
    assert wpf['rows'](dest/'active',stopped=True) == rows and server.uploads == baseline
    return outcome, observation



def stage_with_worker_probes(stage, name, editor, dest, rows, wpf, server):
    """Run the standard user's real scan only when the protected controller has acquired its directory."""
    from concurrent.futures import ThreadPoolExecutor
    reports = []
    worker = editor.with_name('immich-folder-watch-worker.exe')
    baseline = list(server.uploads)
    with ThreadPoolExecutor(max_workers=1) as tasks:
        installation = tasks.submit(stage, name)
        for phase in ('before', 'after'):
            label = name + '-directory-probe-' + phase
            ready = Path('C:/ifw-runtime/msi-state') / (label + '.ready')
            while not ready.exists() and not installation.done():
                time.sleep(.1)
            if not ready.exists():
                break
            result = subprocess.run([worker, '--profile', dest, 'scan'], capture_output=True, timeout=25)
            assert result.returncode != 0 and not result.stdout
            error = json.loads(result.stderr.splitlines()[-1])['error']
            assert '32' in error, error
            assert wpf['rows'](dest/'active', stopped=True) == rows and server.uploads == baseline
            reports.append(dict(stage=name, phase=phase, workerSha256=wpf['digest'](worker),
                                exit=result.returncode, error=error))
            (Path('C:/ifw-ui')/(label+'.answer')).touch(exist_ok=False)
        return installation.result(), reports

def stage_with_shortcut(name, stage, editor, dest, desktop):
    """Keep the ordinary shell observer ready before requesting the normal installer operation."""
    from concurrent.futures import ThreadPoolExecutor
    ready = Path('C:/ifw-ui')/(name+'-shortcut-ready')
    with ThreadPoolExecutor(max_workers=1) as tasks:
        opened = tasks.submit(desktop['powershell'], name, editor, dest)
        deadline = time.monotonic() + 40
        while not ready.is_file():
            if opened.done():
                opened.result()
                raise RuntimeError('The desktop observer did not report readiness.')
            if time.monotonic() >= deadline:
                raise TimeoutError('The installed shortcut observer did not become ready.')
            time.sleep(.1)
        operation = stage(name)
        return operation, opened.result()


def apply(editor, dest, stage, clock, desktop, wpf, guided, server, rows):
    active = dest/'active'
    db = active/'sync-state.db'
    claim = guided['CLAIM']
    initial = dict(claimBefore=wpf['digest'](claim),profileIdBefore=dest.stat().st_ino,databaseIdBefore=db.stat().st_ino)
    original_uploads = list(server.uploads)
    hidden = hidden_worker(editor,dest,stage,clock,desktop,wpf)
    assert wpf['rows'](active,stopped=True) == rows
    overlap = None
    shortcut_starts = {}
    observe_shortcut = Path('C:/ifw-runtime/prototype-msi/observe-shortcut').is_file()
    if observe_shortcut:
        rollback, shortcut_starts['minor-rollback'] = stage_with_shortcut('minor-rollback', stage, editor, dest, desktop)
        probes = []
    elif Path('C:/ifw-runtime/prototype-msi/cutover_bound_minor.py').is_file():
        rollback, overlap = bound_overlap(stage, editor, dest, rows, wpf, server)
        probes = []
    else:
        rollback, probes = stage_with_worker_probes(stage,'minor-rollback',editor,dest,rows,wpf,server)
    assert rollback['exitCode'] == 1603 and wpf['rows'](active,stopped=True) == rows
    if observe_shortcut:
        update, shortcut_starts['minor-update'] = stage_with_shortcut('minor-update', stage, editor, dest, desktop)
    else:
        update, update_probes = stage_with_worker_probes(stage,'minor-update',editor,dest,rows,wpf,server)
        probes.extend(update_probes)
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
    result = dict(**committed,pendingRename=deferred,directoryProbes=probes,boundOverlap=overlap,
                  afterTransfer=transferred,restart=snapshot,photo=guided['photo'](photo),
                  uploads=[hashlib.sha256(BODY).hexdigest()],sessions=visits)
    if observe_shortcut:
        result['shortcutStarts'] = shortcut_starts
    return result

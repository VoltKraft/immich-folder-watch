$area=$env:IFW_RESTART_AREA
$before=[ProductTray]::SetThreadDpiAwarenessContext([IntPtr](-4))
if($before -eq [IntPtr]::Zero){throw 'Cannot observe the console in physical pixels'}
$savedPoint=[ProductTray+Pt]::new()
if(-not [ProductTray]::GetCursorPos([ref]$savedPoint)){throw 'Cannot save cursor position'}
function Find-Child([string]$verb) {
    $worker=Join-Path (Split-Path $env:IFW_EDITOR_EXE) 'immich-folder-watch-worker.exe'
    $expression='\s"?'+$verb+'"?(?:\s|$)'
    $rows=@(Get-CimInstance Win32_Process -Filter ('ParentProcessId='+$proc.Id) | Where-Object {
        $_.ExecutablePath -ieq $worker -and $_.CommandLine.Contains($env:IFW_EDITOR_PROFILE) -and $_.CommandLine -match $expression})
    if($rows.Count -gt 1){throw "Multiple $verb workers on the selected profile"}
    if($rows.Count -eq 1){return (Get-Process -Id $rows[0].ProcessId -ErrorAction SilentlyContinue)}
}
function Wait-Marker([string]$name) {
    $null=Until {[IO.File]::Exists((Join-Path $area $name))} $name 25
}
function Release-Marker([string]$name) {
    [IO.File]::WriteAllText((Join-Path $area $name),'')
}
function Press([string]$name) {
    $node=Find-Control $name
    $invoke=$null
    if($node.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$invoke)){
        $invoke.Invoke()
    }else{
        $null=(New-Object -ComObject WScript.Shell).AppActivate($proc.Id)
        Click-Control $name
    }
}
try {
    $null=Find-Control 'Folders'
    $window=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $wp=$null
    if($window.TryGetCurrentPattern([Windows.Automation.WindowPattern]::Pattern,[ref]$wp) -and $wp.Current.CanMaximize){
        $wp.SetWindowVisualState([Windows.Automation.WindowVisualState]::Maximized)
    }
    $null=(New-Object -ComObject WScript.Shell).AppActivate($proc.Id)
    $bar=[ProductTray]::FindWindow('Shell_TrayWnd',$null)
    $explorer=[ProductTray]::Pid($bar)
    if(-not $explorer -or (Get-Process -Id $explorer).ProcessName -ine 'explorer'){throw 'Missing the native console shell'}
    $receiver=Until {$h=[ProductTray]::Owned($proc.Id,'ImmichFolderWatch.Prototype.Tray');if($h.ToInt64()){return $h}} 'product tray receiver'
    Wait-Marker 'check-entered'
    $old=Until {Find-Child 'watch'} 'initial saved watcher'
    $checker=Until {Find-Child 'check'} 'saved connection checker'
    $null=$old.Handle
    $null=$checker.Handle
    $session=$old.SessionId
    Press 'Folders'
    Click-Control 'Immich album' 'Edit'
    [NativeEditor]::Replace($proc.Id,'edited')
    $null=Find-Control 'Unsaved changes'
    Copy-Item (Join-Path $area 'photo-input') (Join-Path $area 'photos\sample.jpg')
    Wait-Marker 'upload-entered'
    Select-Tray 2
    Select-Tray 2
    $null=Find-Control 'Waiting for the current scan to finish'
    if($old.HasExited -or $checker.HasExited){throw 'A blocked operation ended before the two native Restart clicks'}
    Release-Marker 'upload-release'
    if(-not $old.WaitForExit(20000)){throw 'The original watcher ignored the native Restart'}
    $new=Until {$watch=Find-Child 'watch';if($watch -and $watch.Id -ne $old.Id){return $watch}} 'replacement during permission check' 18
    $null=$new.Handle
    if($checker.HasExited -or (Find-Child 'check').Id -ne $checker.Id){throw 'Restart waited until after the permission check'}
    $field=Find-Control 'Immich album' 'Edit'
    $draft=$field.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).Current.Value
    if($draft -cne 'edited'){throw 'The restart changed the unsaved folder draft'}
    Copy-Item (Join-Path $area 'second-photo-input') (Join-Path $area 'photos\next.jpg')
    Wait-Marker 'second-assigned'
    Press 'Overview'
    Press 'Stop watching'
    if(-not $new.WaitForExit(20000)){throw 'Stop did not pause the replacement watcher'}
    Release-Marker 'check-release'
    if(-not $checker.WaitForExit(20000)){throw 'The original permission check did not finish'}
    $null=Find-Control 'Start watching'
    if(Find-Child 'watch'){throw 'The permission result restarted a paused watcher'}
    Press 'Quit'
    Press 'Discard and quit'
    $code=[NativeEditor]::ExitCode($heldProcess,15000)
    if($code -ne 0){throw "The original editor did not quit cleanly ($code)"}
    @{editorPid=$proc.Id;explorerPid=$explorer;sessionId=$session;initialWatcher=$old.Id;
      replacementWatcher=$new.Id;checker=$checker.Id;restartClicks=2;menuLabel='Restart';draft=$draft;
      savedCheckStillRunning=$true;pausedAfterCheck=$true;quitExit=$code} | ConvertTo-Json -Compress
} finally {
    Release-Marker 'upload-release'
    Release-Marker 'check-release'
    if(-not $proc.HasExited){Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue}
    [ProductTray]::Restore($savedPoint)
    $null=[ProductTray]::SetThreadDpiAwarenessContext($before)
}

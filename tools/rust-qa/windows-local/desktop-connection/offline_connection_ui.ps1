$gui=$env:IFW_EDITOR_EXE
$profile=$env:IFW_EDITOR_PROFILE
$area=$env:IFW_OFFLINE_AREA
$mode=$env:IFW_OFFLINE_PHASE
$source=$env:IFW_OFFLINE_SOURCE
$proc=Start-Editor $profile
$identity=Get-Process -Id $proc.Id
$handle=$identity.Handle
function Read-Watcher {
    $until=(Get-Date).AddSeconds(25)
    do {
        $children=@(Watcher $proc)
        if($children.Count -eq 1){return Get-Process -Id $children[0].ProcessId}
        if($children.Count -gt 1){throw 'More than one watcher for the test editor'}
        Start-Sleep -Milliseconds 120
    } until((Get-Date) -ge $until)
    throw 'The packaged watcher did not start'
}
function Mark([string]$name){[IO.File]::WriteAllText((Join-Path $area $name),'')}
function Change-Media([string]$name){
    Mark ($name+'.request')
    $reply=Join-Path $area ($name+'.done')
    $until=(Get-Date).AddSeconds(30)
    while(-not [IO.File]::Exists($reply)){
        if((Get-Date) -ge $until){throw "The test drive did not finish $name"}
        Start-Sleep -Milliseconds 100
    }
}
$child=$null
try {
    $null=Wait-Label $proc @('Overview') -Exact
    $window=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $wp=$null
    if($window.TryGetCurrentPattern([Windows.Automation.WindowPattern]::Pattern,[ref]$wp) -and $wp.Current.CanMaximize){
        $wp.SetWindowVisualState([Windows.Automation.WindowVisualState]::Maximized)
    }
    $null=(New-Object -ComObject WScript.Shell).AppActivate($proc.Id)
    $child=Read-Watcher
    $null=$child.Handle
    $result=@{editorPid=$proc.Id;hwnd=$proc.MainWindowHandle.ToInt64();watcherPid=$child.Id}
    if($mode -ceq 'check'){
        $null=Wait-Label $proc @('0 failed')
        Click-Label $proc @('Connection')
        $null=Wait-Label $proc @('Check saved connection') -Exact
        Change-Media 'detach'
        try {
            Mark 'valid-key'
            Click-Label $proc @('Check saved connection')
            $result.success=Wait-LabelText $proc @('Connection check passed') -Exact
            Mark 'revoked-key'
            Click-Label $proc @('Check saved connection')
            $result.denied=Wait-LabelText $proc @('Connection check failed') -Exact
            if([IO.Directory]::Exists($source) -or $child.HasExited){throw 'The original watcher or detached-folder state changed'}
            $result.detachedDuringChecks=$true
        } finally {
            Mark 'reattached'
            Change-Media 'attach'
        }
        [IO.File]::Copy((Join-Path $area 'expected-photo'),(Join-Path $source 'returned.jpg'))
        Click-Label $proc @('Overview')
        $result.overview=Wait-LabelText $proc @('1 uploaded','1 unchanged')
    } else {
        $result.overview=Wait-LabelText $proc @('1 unchanged')
    }
    if($child.HasExited -or (@(Watcher $proc))[0].ProcessId -ne $child.Id){throw 'The original watcher ended before Quit'}
    Quit-Editor $proc
    $result.exit=[NativeEditor]::ExitCode($handle,12000)
    if($result.exit -ne 0 -or -not $child.WaitForExit(12000)){throw 'Ordinary Quit did not stop the editor and watcher'}
    $result | ConvertTo-Json -Compress
} finally {
    if($child){$child.Dispose()}
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    $identity.Dispose()
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}

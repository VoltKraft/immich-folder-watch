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
function Assert-Detached {
    $present=[IO.Directory]::Exists($source)
    $active=@(Watcher $proc | ForEach-Object {$_.ProcessId})
    if($present -or $child.HasExited -or $active.Count -ne 1 -or $active[0] -ne $child.Id){
        $code=if($child.HasExited){$child.ExitCode}else{'running'}
        throw "Detached source present=$present original=$($child.Id) status=$code active=$active"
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
        $null=Wait-Scan $proc @{uploaded=0;failed=0}
        Change-Media 'detach'
        try {
            $scan=Wait-Scan $proc @{uploaded=0;downloaded=0;pending=0;failed=1}
            Assert-Detached
            $result.detachedScan=$scan.counts
            Click-Label $proc @('Connection')
            $null=Wait-Label $proc @('Check saved connection') -Exact
            Mark 'valid-key'
            Click-Label $proc @('Check saved connection')
            $result.success=Wait-LabelText $proc @('Connection check passed') -Exact
            Assert-Detached
            Mark 'revoked-key'
            Click-Label $proc @('Check saved connection')
            $result.denied=Wait-LabelText $proc @('Connection check failed') -Exact
            Assert-Detached
            $result.detachedDuringChecks=$true
        } catch {
            # Preserve the process failure if no new scan ever reached Overview.
            Assert-Detached
            throw
        } finally {
            Mark 'reattached'
            Change-Media 'attach'
        }
        [IO.File]::Copy((Join-Path $area 'expected-photo'),(Join-Path $source 'returned.jpg'))
        Click-Label $proc @('Overview')
    }
    $result.overview=(Wait-Scan $proc @{uploaded=0;unchanged=1;failed=0}).canonical
    $active=@(Watcher $proc)
    if($child.HasExited -or $active.Count -ne 1 -or $active[0].ProcessId -ne $child.Id){throw 'The original watcher ended before Quit'}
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

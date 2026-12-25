$gui=$env:IFW_EDITOR_EXE
$mode=$env:IFW_SCAN_PHASE
$app=Get-Process -Id ([int]$env:IFW_EDITOR_PID)
if ($app.Path -ine $gui) {throw 'Expected the packaged editor'}
function Show-Source([string]$path){
    Click-Label $app @('Folders')
    $actual=(Wait-Label $app @($path) -Exact).Current.Name
    Click-Label $app @('Overview')
    return $actual
}
function Require-Idle {
    $null=Wait-Label $app @('Start watching') -Exact
    $end=(Get-Date).AddSeconds(18)
    do {
        $children=@(Get-CimInstance Win32_Process -Filter ('ParentProcessId = '+$app.Id) | Where-Object {
            $_.ExecutablePath -ieq (Join-Path ([IO.Path]::GetDirectoryName($gui)) 'immich-folder-watch-worker.exe')
        })
        if(-not $children.Count){return}
        Start-Sleep -Milliseconds 180
    } until((Get-Date) -ge $end)
    throw 'The worker was still active after the editor reported idle'
}
try {
    $result=@{editorPid=$app.Id;phase=$mode}
    if ($mode -eq 'prepare'){
        $null=Wait-Label $app @('Stop watching') -Exact
        $scan=Wait-Scan $app @{uploaded=0;downloaded=0;unchanged=0;pending=0;failed=0}
        $result.initial=$scan.visible
        $result.scanHeading=$scan.heading
        Click-Label $app @('Stop watching')
        Require-Idle
        $result.displayed=Show-Source $env:IFW_SCAN_A
    }elseif($mode -eq 'stale'){
        $result.displayed=Show-Source $env:IFW_SCAN_A
        Click-Label $app @('Scan once')
        if ($env:IFW_SCAN_CASE -eq 'fixed'){
            $result.outcome=(Wait-Label $app @('Saved settings changed before the scan could start. Reload the profile.')).Current.Name
            $result.overviewDiagnosis=(Wait-Label $app @('Sync error') -Exact).Current.Name
            $null=Wait-Label $app @('Reload saved profile') -Exact
        }else{
            $scan=Wait-Scan $app @{uploaded=1;downloaded=0;unchanged=0;pending=0;failed=0}
            $result.outcome=$scan.visible
            $result.scanHeading=$scan.heading
        }
        Require-Idle
        $result.afterScan=Show-Source $env:IFW_SCAN_A
    }elseif($mode -eq 'reload'){
        Click-Label $app @('Reload saved profile')
        $result.displayed=Show-Source $env:IFW_SCAN_B
        Require-Idle
    }elseif($mode -eq 'scan'){
        Click-Label $app @('Scan once')
        $scan=Wait-Scan $app @{uploaded=1;downloaded=0;unchanged=0;pending=0;failed=0}
        $result.outcome=$scan.visible
        $result.scanHeading=$scan.heading
        $result.overviewAfterScan=(Wait-Label $app @('Inactive') -Exact).Current.Name
        Require-Idle
    }elseif($mode -eq 'restart'){
        $null=Wait-Label $app @('Stop watching') -Exact
        $scan=Wait-Scan $app @{uploaded=0;downloaded=0;unchanged=1;pending=0;failed=0}
        $result.outcome=$scan.visible
        $result.scanHeading=$scan.heading
        $result.displayed=Show-Source $env:IFW_SCAN_B
    }elseif($mode -eq 'quit'){
        $heldHandle=$app.Handle
        $button=Wait-Label $app @('Quit') -Exact
        $button.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
        $result.exit=[NativeEditor]::ExitCode($heldHandle,12000)
        if($result.exit -ne 0){throw "Ordinary editor Quit returned $($result.exit)"}
    }else{throw 'Unknown scan trial phase'}
    if ($mode -ne 'quit') {
        $app.Refresh()
        $result.window=$app.MainWindowHandle.ToInt64()
        if ($result.window -eq 0) {throw 'Expected the visible editor window'}
    }
    $result | ConvertTo-Json -Compress
}finally{
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}

$phase=$env:IFW_HISTORY_PHASE
$area=$env:IFW_HISTORY_AREA
$success='[Information] Worker: Immich connectivity verified using endpoint server/ping.'
$firstWarning='[Warning] Worker: Ping check failed for endpoint server/ping with HTTP 503.'
$secondWarning='[Warning] Worker: Ping check failed for endpoint server-info/ping with HTTP 503.'
$failure='[Error] Worker: Immich fallback connectivity check failed for endpoint server-info with HTTP 503.'
$timestamp='^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3} \+00:00 '

function Get-Watcher {
    $worker=Join-Path (Split-Path -Parent $env:IFW_EDITOR_EXE) 'immich-folder-watch-worker.exe'
    $end=(Get-Date).AddSeconds(25)
    do {
        $found=@(Get-CimInstance Win32_Process -Filter ("ParentProcessId = "+$proc.Id) | Where-Object {
            $_.ExecutablePath -ieq $worker -and $_.CommandLine -and
            $_.CommandLine.IndexOf($env:IFW_EDITOR_PROFILE,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and
            $_.CommandLine -match '\s"?watch"?(?:\s|$)' -and $_.CommandLine.Contains('--connection-status')
        })
        if($found.Count -eq 1){return (Get-Process -Id $found[0].ProcessId -ErrorAction Stop)}
        if($proc.HasExited){throw 'Editor closed while identifying its watcher'}
        Start-Sleep -Milliseconds 200
    } until((Get-Date) -ge $end)
    throw 'Missing monitoring child of the packaged editor'
}

function Wait-Row([string]$message,[string]$after='',[switch]$exact) {
    $end=(Get-Date).AddSeconds(50)
    $tree=[Windows.Automation.TreeScope]::Descendants
    $query=[Windows.Automation.Condition]::TrueCondition
    if($exact){
        $query=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$message)
    }
    do {
        $proc.Refresh()
        if($proc.HasExited){throw 'Editor exited while reading connection history'}
        $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
        $matches=@(foreach($node in $root.FindAll($tree,$query)){
            try {
                $state=$node.Current
                $line=$state.Name
                if($state.ProcessId -ne $proc.Id -or $line -notmatch $timestamp){continue}
                if(-not $line.Contains($message) -or ($exact -and $line -cne $message)){continue}
                if($after -and [string]::CompareOrdinal($line.Substring(0,23),$after.Substring(0,23)) -le 0){continue}
                if($state.IsOffscreen){
                    $scroll=$null
                    if($exact -and $node.TryGetCurrentPattern([Windows.Automation.ScrollItemPattern]::Pattern,[ref]$scroll)){
                        $scroll.ScrollIntoView()
                    }
                    continue
                }
                $line
            } catch [Windows.Automation.ElementNotAvailableException] {continue}
        })
        if($exact -and $matches.Count -gt 1){throw "Duplicate original row in the reopened session log: $message"}
        if($matches.Count){return $matches[-1]}
        Start-Sleep -Milliseconds 200
    } until((Get-Date) -ge $end)
    throw "Missing timestamped UIA row during $phase session: $message"
}

$watcher=$null
try {
    $null=Find-Control 'Connection'
    $shell=New-Object -ComObject WScript.Shell
    $end=(Get-Date).AddSeconds(8)
    while(-not [NativeEditor]::Active($proc.Id) -and (Get-Date) -lt $end){
        $null=$shell.AppActivate($proc.Id)
        Start-Sleep -Milliseconds 160
    }
    $watcher=Get-Watcher
    $null=$watcher.Handle
    Click-Control 'Connection'
    Click-Control 'Open logs' 'Button'
    $null=Find-Control 'Close log' 'Button'
    if($phase -eq 'live'){
        $initial=Wait-Row $success
        [IO.File]::WriteAllText((Join-Path $area 'outage'),'')
        $failed=Wait-Row $failure
        [IO.File]::WriteAllText((Join-Path $area 'recovered'),'')
        $warnings=@((Wait-Row $firstWarning),(Wait-Row $secondWarning))
        $restored=Wait-Row $success $failed
        $entries=@($initial)+$warnings+@($failed,$restored)
        $times=@($entries | ForEach-Object {$_.Substring(0,23)})
        if(($times -join ',') -cne (($times | Sort-Object) -join ',') -or $times[0] -eq $times[1]){
            throw 'The displayed connection checks did not follow the observed outage and recovery'
        }
    } else {
        $originals=Get-Content -Raw -LiteralPath (Join-Path $area 'originals.json') | ConvertFrom-Json
        $null=Wait-Row $success $originals[-1]
        $entries=@(foreach($row in $originals){Wait-Row $row -exact})
    }
    if($watcher.HasExited){throw 'The original editor watcher stopped during its session'}
    Click-Control 'Close log' 'Button'
    $result=@{editorPid=$proc.Id;watcherPid=$watcher.Id;hwnd=$proc.MainWindowHandle.ToInt64()
              sessionId=$proc.SessionId;entries=$entries}
    Click-Control 'Quit' 'Button'
    $result.quitExit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($result.quitExit -ne 0 -or -not $watcher.WaitForExit(12000)){throw 'Ordinary Quit did not stop the editor and watcher'}
    $result | ConvertTo-Json -Depth 4 -Compress
} finally {
    if($watcher){$watcher.Dispose()}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    $identity.Dispose()
}

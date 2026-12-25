function Read-Overview([bool]$reachable) {
    $tree=[Windows.Automation.TreeScope]::Descendants
    $query=[Windows.Automation.Condition]::TrueCondition
    $status=if($reachable){'Server reachable'}else{'Server unreachable'}
    $end=(Get-Date).AddSeconds(50)
    do {
        $names=@(foreach($node in $window.FindAll($tree,$query)){
            try {
                $state=$node.Current
                $box=$state.BoundingRectangle
                if($state.ProcessId -eq $proc.Id -and -not $state.IsOffscreen -and $box.Width -gt 0 -and $box.Height -gt 0){
                    [string]$state.Name
                }
            } catch [Windows.Automation.ElementNotAvailableException] {continue}
        })
        if($names | Where-Object {$_.Contains($env:IFW_TEST_KEY) -or $_.Contains($env:IFW_PRIVATE_RESPONSE)}){
            throw 'The Overview exposed private connection data'
        }
        $clocks=@($names | Where-Object {$_ -cmatch '^Last checked: \d\d:\d\d:\d\d$'} | Select-Object -Unique)
        $errors=@($names | Where-Object {$_ -clike 'server-info: *'} | Select-Object -Unique)
        if($names -ccontains $status -and $clocks.Count -eq 1 -and
           (($reachable -and $errors.Count -eq 0) -or
            (-not $reachable -and $errors.Count -eq 1 -and $errors[0] -ceq 'server-info: HTTP 503'))){
            return @{status=$status;checked=$clocks[0].Substring('Last checked: '.Length);errors=$errors}
        }
        Start-Sleep -Milliseconds 250
    } until((Get-Date) -ge $end)
    throw "Missing $status, check time or current diagnosis in the ordinary Overview"
}

Use-Control 'Overview'
$failure=Read-Overview $false
[IO.File]::WriteAllText((Join-Path $area 'recovered'),'')
$recovery=Read-Overview $true
if($watcher.HasExited -or (Get-Watcher).Id -ne $watcher.Id){throw 'The original watcher stopped during recovery'}
$report=@{editorPid=$proc.Id;watcherPid=$watcher.Id;sessionId=$proc.SessionId;outage=$failure;recovery=$recovery}
Use-Control 'Quit' 'Button'
$report.quitExit=[NativeEditor]::ExitCode($heldProcess,12000)
if($report.quitExit -ne 0 -or -not $watcher.WaitForExit(12000)){throw 'Ordinary Quit did not stop the editor and watcher'}
$report | ConvertTo-Json -Depth 5 -Compress

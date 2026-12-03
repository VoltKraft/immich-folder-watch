$gui=$env:IFW_EDITOR_EXE
$mode=$env:IFW_ALBUM_PHASE
function Wait-OverviewSummary {
    $deadline=(Get-Date).AddSeconds(60)
    $last=@()
    $transferred=$null
    do {
        $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
        $labels=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
        foreach($label in $labels){
            try{
                $current=$label.Current
                if($current.ProcessId -ne $proc.Id -or $current.IsOffscreen){continue}
                $name=$current.Name
                if($name -cnotmatch '^([0-9]+) uploaded\s+\u00b7\s+([0-9]+) downloaded\s+\u00b7\s+([0-9]+) unchanged\s+\u00b7\s+([0-9]+) pending(?:\s+\u00b7\s+[0-9]+ deleted)?\s+\u00b7\s+([0-9]+) failed$'){continue}
                $last=@($matches[1],$matches[2],$matches[3],$matches[4],$matches[5])
                $errors=if($mode -eq 'reserved'){1}else{0}
                if($last[0] -ne '0' -or [int]$last[4] -ne $errors){continue}
                if($last[1] -eq $env:IFW_ALBUM_COUNT){$transferred=$name}
                if($null -eq $transferred -or $last[3] -ne '0'){continue}
                if($mode -eq 'restart' -and ($last[1] -ne '0' -or $last[2] -ne '3')){continue}
                if($mode -eq 'restored' -and ([int]$last[1] + [int]$last[2] -ne 3)){continue}
                return @{transfer=$transferred;settled=$name}
            }catch [Windows.Automation.ElementNotAvailableException]{}
        }
        Start-Sleep -Milliseconds 100
    } until((Get-Date) -ge $deadline)
    throw "No settled Overview summary in $mode (transfer=$transferred, last uploaded/downloaded/unchanged/pending/failed=$($last -join '/'))"
}
try {
    $null=Wait-Label $proc @('Stop watching') -Exact
    $observed=Wait-OverviewSummary
    $watch=@(Watcher $proc)
    if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){throw 'Missing the private watcher'}
    Click-Control 'Quit' 'Button'
    $exit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($exit -ne 0){throw 'The Windows mirror did not quit normally'}
    @{summary=$observed.settled;transferSummary=$observed.transfer;editorPid=$proc.Id;workerPid=$watch[0].ProcessId;exit=$exit}|ConvertTo-Json -Compress
} finally {
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    $identity.Dispose()
}

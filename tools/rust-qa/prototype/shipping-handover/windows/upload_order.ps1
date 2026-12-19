$gui=$env:IFW_EDITOR_EXE
$mode='Windows upload queue'
$legacy=$env:IFW_QUEUE_PREVIOUS -eq '1' -or (Test-LegacyScan $gui)
$app=Start-Editor $env:IFW_EDITOR_PROFILE
$held=$app.Handle
$watcherPid=0
$last=''
try {
    $null=Wait-Label $app @('Stop watching',([char]0x00dc+'berwachung stoppen')) -Exact
    $root=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
    $textOnly=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ControlTypeProperty,[Windows.Automation.ControlType]::Text)
    do {
        if(-not $watcherPid){
            $children=@(Watcher $app)
            if($children.Count -eq 1 -and $children[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){
                $watcherPid=$children[0].ProcessId
            }
        }
        $app.Refresh()
        if($app.HasExited){throw 'Editor closed while observing its upload queue'}
        $stale=$false
        $labels=@(foreach($node in $root.FindAll([Windows.Automation.TreeScope]::Descendants,$textOnly)){
            try{
                $state=$node.Current
                if(-not $state.IsOffscreen -and $state.ProcessId -eq $app.Id -and $state.Name){
                    $state.Name
                }
            }catch [Windows.Automation.ElementNotAvailableException]{$stale=$true;break}
        })
        if($stale){Start-Sleep -Milliseconds 65;continue}
        $header=[array]::IndexOf($labels,'Last scan')
        if($header -lt 0){$header=[array]::IndexOf($labels,'Letzter Durchlauf')}
        $observation=[ordered]@{editorPid=$app.Id;watcherPid=$watcherPid;window=$app.MainWindowHandle.ToInt64();operation=$null}
        $above=if($header -gt 0){@($labels[0..($header-1)])}else{@()}
        $counter=@($above | Where-Object {$_ -match '^\(\d+ (of|von) \d+\)$'})
        if($counter.Count -eq 1 -and ($counter[0] -match '^\((\d+) (?:of|von) (\d+)\)$')){
            $observation.operation=@{direction='upload';processed=[int]$matches[1];total=[int]$matches[2]}
            $observation.visibleCounter=$counter[0]
        }
        if($header -ge 0 -and $header+1 -lt $labels.Count){
            $summary=$labels[$header+1]
            $scan=Read-OverviewScan $labels[$header] $summary $legacy
            if($scan -and $scan.counts.ContainsKey('uploaded')){
                $observation.visibleSummary=$summary
                $observation.scanHeading=$scan.heading
                foreach($key in $scan.counts.Keys){
                    $observation[$key]=$scan.counts[$key]
                }
            }
        }
        $payload=$observation | ConvertTo-Json -Compress -Depth 4
        if($watcherPid -and $payload -cne $last){
            [Console]::WriteLine($payload)
            [Console]::Out.Flush()
            $last=$payload
        }
        Start-Sleep -Milliseconds 65
    } until(Test-Path -LiteralPath $env:IFW_QUEUE_STOP)
    $hwnd=$app.MainWindowHandle.ToInt64()
    $quit=Wait-Label $app @('Quit','Beenden') -Exact
    $quit.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
    $code=[NativeEditor]::ExitCode($held,15000)
    if($code -ne 0){throw "Editor Quit returned $code"}
    @{quit=$code;editorPid=$app.Id;watcherPid=$watcherPid;window=$hwnd} | ConvertTo-Json -Compress
} finally {
    if(-not $app.HasExited){$app.Kill();$null=$app.WaitForExit(15000)}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}

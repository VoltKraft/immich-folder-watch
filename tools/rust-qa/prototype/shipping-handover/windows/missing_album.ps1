$gui=$env:IFW_EDITOR_EXE
$mode=$env:IFW_ALBUM_EXPECT
$app=Get-Process -Id ([int]$env:IFW_EDITOR_PID)
if($app.Path -ine $gui){throw 'Unexpected desktop executable'}
try {
    if($mode -eq 'quit'){
        $handle=$app.Handle
        $button=Wait-Label $app @('Quit','Beenden') -Exact
        $button.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
        $exit=[NativeEditor]::ExitCode($handle,12000)
        if($exit -ne 0){throw "Editor Quit returned $exit"}
        @{editorPid=$app.Id;exit=$exit} | ConvertTo-Json -Compress
        return
    }
    $headings=@('Last scan','Letzter Durchlauf')
    if($env:IFW_ALBUM_LANGUAGE){$headings=@($headings[[int]($env:IFW_ALBUM_LANGUAGE -ceq 'de')])}
    $legacy=$env:IFW_ALBUM_PREVIOUS -eq '1' -or (Test-LegacyScan $gui)
    $expected=@{failed=[int]($mode -eq 'hint')}
    if($env:IFW_ALBUM_REPORT){
        if($env:IFW_ALBUM_REPORT -cnotmatch '\A([0-9]+) (pending|unchanged)\z'){throw 'Invalid requested scan count'}
        $expected[$Matches[2]]=[int]$Matches[1]
    }
    $null=Wait-Label $app $headings -Exact
    $limit=(Get-Date).AddSeconds(35)
    do {
        $root=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
        $all=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
        $stale=$false
        $labels=@(foreach($node in $all){
            try {
                $item=$node.Current
                if($item.ProcessId -eq $app.Id -and -not $item.IsOffscreen -and $item.Name){
                    [pscustomobject]@{name=$item.Name;top=$item.BoundingRectangle.Top;bottom=$item.BoundingRectangle.Bottom}
                }
            }catch [Windows.Automation.ElementNotAvailableException]{$stale=$true;break}
        })
        $report=@($labels | Where-Object {$_.name -cin $headings})
        if(-not $stale -and $report.Count -eq 1){
            $heading=$report[0].name
            $status=@($labels | Where-Object {$_.bottom -le $report[0].top} | ForEach-Object {$_.name})
            $hint=@($status | Where-Object {$_.Contains($env:IFW_ALBUM_TITLE)})
            $next=[array]::IndexOf($labels,$report[0])+1
            $summary=if($next -lt $labels.Count){Read-OverviewScan $heading $labels[$next].name $legacy}
            $quiet=$status -ccontains 'Inactive' -or $status -ccontains 'Inaktiv'
            if($summary -and $summary.counts.ContainsKey('uploaded') -and (Test-ScanCounts $summary.counts $expected) -and
               (($mode -eq 'hint' -and $hint.Count -eq 1) -or ($mode -eq 'quiet' -and $quiet -and -not $hint.Count))){
                $watchers=@(Watcher $app)
                if($watchers.Count -eq 1 -and $watchers[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){
                    @{editorPid=$app.Id;window=$app.MainWindowHandle.ToInt64();watcherPid=$watchers[0].ProcessId;
                      hint=($hint -join '');quiet=$quiet;report=$summary.canonical;scanHeading=$heading;
                      visibleReport=$summary.visible;counts=$summary.counts} | ConvertTo-Json -Compress
                    return
                }
            }
        }
        Start-Sleep -Milliseconds 180
    } until((Get-Date) -ge $limit)
    throw "Missing Overview state '$mode', last visible labels: $($labels.name -join ' / ')"
} finally {
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}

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
    $null=Wait-Label $app @('Last scan','Letzter Durchlauf') -Exact
    $limit=(Get-Date).AddSeconds(35)
    do {
        $root=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
        $all=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
        $labels=@(foreach($node in $all){
            try {
                $item=$node.Current
                if($item.ProcessId -eq $app.Id -and -not $item.IsOffscreen -and $item.Name){
                    [pscustomobject]@{name=$item.Name;top=$item.BoundingRectangle.Top;bottom=$item.BoundingRectangle.Bottom}
                }
            }catch [Windows.Automation.ElementNotAvailableException]{}
        })
        $report=@($labels | Where-Object {$_.name -cin @('Last scan','Letzter Durchlauf')})
        if($report.Count -eq 1){
            $status=@($labels | Where-Object {$_.bottom -le $report[0].top} | ForEach-Object {$_.name})
            $hint=@($status | Where-Object {$_.Contains($env:IFW_ALBUM_TITLE)})
            $summary=@($labels | Where-Object {$_.top -ge $report[0].bottom -and $_.name -match '^\d+ uploaded.*\d+ failed'} | Select-Object -First 1)
            $quiet=$status -ccontains 'Inactive' -or $status -ccontains 'Inaktiv'
            $failed=if($mode -eq 'hint'){'1 failed'}else{'0 failed'}
            if($summary.Count -eq 1 -and $summary[0].name.EndsWith($failed) -and $summary[0].name.Contains([string]$env:IFW_ALBUM_REPORT) -and
               (($mode -eq 'hint' -and $hint.Count -eq 1) -or ($mode -eq 'quiet' -and $quiet -and -not $hint.Count))){
                $watchers=@(Watcher $app)
                if($watchers.Count -eq 1 -and $watchers[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){
                    @{editorPid=$app.Id;window=$app.MainWindowHandle.ToInt64();watcherPid=$watchers[0].ProcessId;
                      hint=($hint -join '');quiet=$quiet;report=$summary[0].name} | ConvertTo-Json -Compress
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

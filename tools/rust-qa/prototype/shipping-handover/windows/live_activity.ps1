function Get-LogRowCount([string]$name) {
    $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $query=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$name)
    $nodes=$root.FindAll([Windows.Automation.TreeScope]::Descendants,$query)
    return @($nodes | Where-Object {-not $_.Current.IsOffscreen -and $_.Current.ProcessId -eq $proc.Id}).Count
}
function Get-FollowReaders {
    $expected=Join-Path (Split-Path $env:IFW_EDITOR_EXE -Parent) 'immich-folder-watch-worker.exe'
    return @(Get-CimInstance Win32_Process -Filter ("ParentProcessId = "+$proc.Id) | Where-Object {
        $_.ExecutablePath -ieq $expected -and $_.CommandLine.Contains($env:IFW_EDITOR_PROFILE) -and
            $_.CommandLine -match '\s"?logs"?\s+"?--follow"?(?:\s|$)'
    })
}
function Wait-FollowReaders([int]$count) {
    $deadline=(Get-Date).AddSeconds(8)
    do {
        $children=@(Get-FollowReaders)
        if($children.Count -eq $count){return @($children | ForEach-Object {$_.ProcessId})}
        Start-Sleep -Milliseconds 180
    } until((Get-Date) -ge $deadline)
    throw "Expected $count session-log reader, found $($children.Count)"
}
function Read-LiveActivity($result) {
    if(Test-Path -LiteralPath $env:IFW_TRIAL_PHOTO){throw 'Expected an empty inbox at viewer open'}
    Click-Control $env:IFW_OPEN_NAME 'Button'
    $null=Find-Control $env:IFW_CLOSE_LOG 'Button'
    $result.initialReaders=@(Wait-FollowReaders ([int]($phase -eq 'live-fixed')))
    [IO.File]::Copy($env:IFW_TRIAL_SAMPLE,$env:IFW_TRIAL_PHOTO,$false)
    $needle='[Information] Worker: Upload succeeded for '+$env:IFW_TRIAL_PHOTO+' (Album: Windows Camera, AssetId: '
    $deadline=(Get-Date).AddSeconds(65)
    do {
        $lines=@(Get-ChildItem -LiteralPath $env:IFW_PRIVATE_ACTIVITY -Filter '*.log' | ForEach-Object {
            [IO.File]::ReadAllLines($_.FullName) | Where-Object {$_.Contains($needle)}
        })
        if($lines.Count -gt 0){break}
        Start-Sleep -Milliseconds 140
    } until((Get-Date) -ge $deadline)
    if($lines.Count -ne 1){throw "Expected one new saved upload line, found $($lines.Count)"}
    $name=$lines[0]
    $timer=[Diagnostics.Stopwatch]::StartNew()
    $deadline=(Get-Date).AddSeconds(9)
    $visible=$false
    do {
        $count=Get-LogRowCount $name
        if($count -gt 1){throw 'Duplicate transfer in the open session log'}
        if($count -eq 1){$visible=$true;break}
        Start-Sleep -Milliseconds 160
    } until((Get-Date) -ge $deadline)
    $query="import pathlib,sqlite3,sys; p=pathlib.Path(sys.argv[1])/'active/sync-state.db'; c=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True); [(asset,)]=c.execute('select asset_id from sync_entries'); print(asset)"
    $result.mappedIdWhileOpen=(& $env:IFW_LIVE_PYTHON -I -B -c $query $env:IFW_EDITOR_PROFILE)
    if($LASTEXITCODE -ne 0 -or -not $name.Contains("AssetId: $($result.mappedIdWhileOpen)).")){throw 'Open viewer and SQLite mapping differ'}
    $result.whileOpen=$visible
    $result.observeMilliseconds=$timer.ElapsedMilliseconds
    if($visible -ne ($phase -eq 'live-fixed')){throw "New saved transfer visible with viewer still open: $visible ($phase)"}
    Click-Control $env:IFW_CLOSE_LOG 'Button'
    $null=Wait-FollowReaders 0
    if((Get-LogRowCount $name) -ne 0){throw 'Transfer remained visible on the Connection page'}
    Click-Control $env:IFW_OPEN_NAME 'Button'
    $null=Find-Control $env:IFW_CLOSE_LOG 'Button'
    $row=Find-Control $name
    $reopened=$row.Current.Name
    if($reopened -cne $name -or (Get-LogRowCount $name) -ne 1){throw 'Reopened session log did not show the exact saved line once'}
    $result.observedLine=$name
    $result.reopenedLine=$reopened
    $result.afterReopen=$true
    $result.reopenedReaders=@(Wait-FollowReaders ([int]($phase -eq 'live-fixed')))
    if($phase -eq 'live-fixed' -and $result.initialReaders[0] -eq $result.reopenedReaders[0]){throw 'Reopened viewer retained a stopped reader'}
    Click-Control $env:IFW_CLOSE_LOG 'Button'
}
function Open-EventChannel($result) {
    $baseline=@(Get-Process mmc -ErrorAction SilentlyContinue | ForEach-Object {$_.Id})
    $records=@(Get-WinEvent -FilterHashtable @{LogName='Immich Folder Watch';ProviderName='Immich Folder Watch'} -MaxEvents 12)
    if(-not @($records | Where-Object {$_.ToXml().Contains('Settings saved.')})){throw 'Missing the saved settings record in the registered event channel'}
    Click-Control $env:IFW_OPEN_NAME 'Button'
    $deadline=(Get-Date).AddSeconds(75)
    do {
        $apps=@(Get-CimInstance Win32_Process -Filter "Name = 'mmc.exe'" | Where-Object {
            $baseline -notcontains $_.ProcessId -and $_.SessionId -eq $proc.SessionId -and $_.CommandLine -match 'eventvwr'
        })
        if($apps.Count -eq 1){
            $app=Get-Process -Id $apps[0].ProcessId
            if($app.MainWindowHandle -ne 0 -and $app.MainWindowTitle -match 'Ereignisanzeige|Event Viewer'){break}
        }
        if((Get-LogRowCount $env:IFW_CLOSE_LOG) -eq 1){
            throw 'The available registered event channel unexpectedly opened the internal viewer'
        }
        Start-Sleep -Milliseconds 200
    } until((Get-Date) -ge $deadline)
    if(-not $app -or $app.MainWindowHandle -eq 0 -or $app.MainWindowTitle -notmatch 'Ereignisanzeige|Event Viewer'){
        throw "The Event Viewer console did not finish loading: $($app.MainWindowTitle)"
    }
    $result.target='eventLog'
    $result.channelArgument=$apps[0].CommandLine.Contains('Immich Folder Watch')
    if(-not $result.channelArgument){throw 'Event Viewer command line lost the selected application channel'}
    $result.eventViewerPid=$app.Id
    $result.eventViewerHwnd=$app.MainWindowHandle.ToInt64()
    $result.eventViewerTitle=$app.MainWindowTitle
    $result.savedRecordPresent=$true
    # The initial MMC splash also has a window handle. Close only the loaded Event Viewer.
    $null=$app.CloseMainWindow()
    $result.closedNormally=$app.WaitForExit(12000)
    $app.Dispose()
    Activate-Editor
}

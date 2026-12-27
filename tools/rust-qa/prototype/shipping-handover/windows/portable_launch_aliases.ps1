# Exercise the packaged entry points after the previous watcher has exited.
param([string]$Editor,[string]$SelectedProfile,[string]$LaunchFlag,[int]$SessionId,[switch]$UseStarter)
$ErrorActionPreference='Stop'
$entry=$Editor
if($UseStarter){$entry=Join-Path (Split-Path $Editor -Parent) 'Start-Immich-Folder-Watch.exe'}
$arguments='--profile "'+$SelectedProfile+'" '+$LaunchFlag
if($UseStarter){$arguments=$LaunchFlag+' --profile "'+$SelectedProfile+'"'}
$launch=Start-Process -FilePath $entry -ArgumentList $arguments -PassThru
try {
    if($UseStarter -and (-not $launch.WaitForExit(20000) -or $launch.ExitCode -ne 0)){throw "Starter failed for $LaunchFlag."}
    $until=[datetime]::UtcNow.AddSeconds(40)
    do {
        $app=@(Get-CimInstance Win32_Process -Filter "Name='immich-folder-watch.exe'" | Where-Object {
            $_.SessionId -eq $SessionId -and $_.ExecutablePath -ieq $Editor -and $_.CommandLine.Contains($arguments)
        })
        if($app.Count -eq 1){
            $child=@(Get-CimInstance Win32_Process -Filter ('ParentProcessId='+$app[0].ProcessId) | Where-Object {
                $_.ExecutablePath -ieq (Join-Path (Split-Path $Editor -Parent) 'immich-folder-watch-worker.exe') -and
                $_.CommandLine.Contains($SelectedProfile) -and $_.CommandLine -match '\s"?watch"?(?:\s|$)'
            })
            if($child.Count -eq 1){break}
        }
        Start-Sleep -Milliseconds 150
    } until([datetime]::UtcNow -gt $until)
    if($app.Count -ne 1 -or $child.Count -ne 1){throw "No matching editor and watcher for $LaunchFlag."}
    $running=Get-Process -Id $app[0].ProcessId
    $watch=Get-Process -Id $child[0].ProcessId
    try {
        $null=$running.Handle
        $null=$watch.Handle
        $condition=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ProcessIdProperty,$running.Id)
        $counts=@(foreach($sample in 1..2){
            $running.Refresh()
            $windows=[Windows.Automation.AutomationElement]::RootElement.FindAll([Windows.Automation.TreeScope]::Children,$condition)
            $count=@($windows | Where-Object {-not $_.Current.IsOffscreen -and $_.Current.ControlType -eq [Windows.Automation.ControlType]::Window}).Count
            if($count -ne 0 -or $running.MainWindowHandle -ne 0 -or $watch.HasExited){throw "Expected a hidden editor with a live watcher for $LaunchFlag."}
            $count
            Start-Sleep -Milliseconds 350
        })
        $activation=Start-Editor $SelectedProfile
        try{
            if(-not $activation.WaitForExit(20000) -or $activation.ExitCode -ne 0){throw "Foreground activation failed for $LaunchFlag."}
            $null=Wait-Label $running @('Beenden','Quit') -Exact
            $running.Refresh()
            $visible=$running.MainWindowHandle.ToInt64()
            if($visible -eq 0 -or $watch.HasExited){throw "Expected the original editor window and watcher for $LaunchFlag."}
            Quit-Editor $running
            if(-not $watch.WaitForExit(18000)){throw "Watcher remained after Quit for $LaunchFlag."}
        } finally {$activation.Dispose()}
        return @{
            alias=$LaunchFlag;entry=$entry;entryPid=$launch.Id;session=$SessionId;profile=$SelectedProfile
            editor=$app[0].ExecutablePath;editorPid=$running.Id;editorCommand=$app[0].CommandLine
            worker=$child[0].ExecutablePath;workerPid=$watch.Id;workerCommand=$child[0].CommandLine
            hiddenWindowCounts=$counts;openedWindow=$visible;activatedSameWorker=$true;quit=$true
        }
    } finally {$running.Dispose();$watch.Dispose()}
} finally {$launch.Dispose()}

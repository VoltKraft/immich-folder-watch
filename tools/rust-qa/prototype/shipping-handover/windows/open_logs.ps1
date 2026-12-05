$ErrorActionPreference='Stop'
$phase=$env:IFW_LOG_CASE
$shell=New-Object -ComObject Shell.Application
$focus=New-Object -ComObject WScript.Shell
function Activate-Editor {
    $end=(Get-Date).AddSeconds(10)
    do {
        if([NativeEditor]::Active($proc.Id)){return}
        $null=$focus.AppActivate($proc.Id)
        Start-Sleep -Milliseconds 180
    } until((Get-Date) -ge $end)
    throw 'Editor did not regain the foreground'
}
function Find-Explorer {
    foreach($window in $shell.Windows()){
        try {
            if($window.Visible -and [int64]$window.HWND -ne 0 -and
               [IO.Path]::GetFileName($window.FullName) -ieq 'explorer.exe' -and
               $window.Document.Folder.Self.Path -ieq $env:IFW_LOG_DIRECTORY){return $window}
        } catch [System.Runtime.InteropServices.COMException] {}
    }
}
function Visible-Line {
    $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $query=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$env:IFW_LOG_LINE)
    $nodes=$root.FindAll([Windows.Automation.TreeScope]::Descendants,$query)
    foreach($node in $nodes){if(-not $node.Current.IsOffscreen -and $node.Current.ProcessId -eq $proc.Id){return $true}}
    return $false
}
function Select-Watcher {
    $expected=Join-Path (Split-Path $env:IFW_EDITOR_EXE -Parent) 'immich-folder-watch-worker.exe'
    $end=(Get-Date).AddSeconds(20)
    do {
        $children=@(Get-CimInstance Win32_Process -Filter ("ParentProcessId = "+$proc.Id) | Where-Object {
            $_.ExecutablePath -ieq $expected -and $_.CommandLine -and
                $_.CommandLine.IndexOf($env:IFW_EDITOR_PROFILE,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and
                $_.CommandLine -match '\s"?(watch)"?(?:\s|$)'
        })
        if($children.Count -eq 1){return (Get-Process -Id $children[0].ProcessId -ErrorAction Stop)}
        Start-Sleep -Milliseconds 180
    } until((Get-Date) -ge $end)
    throw 'Could not identify the ordinary monitoring worker of this editor'
}
$watcher=$null
$window=$null
try {
    $null=Find-Control $env:IFW_NAV_NAME
    Activate-Editor
    Click-Control $env:IFW_NAV_NAME
    $watcher=Select-Watcher
    $null=$watcher.Handle
    $editorHwnd=$proc.MainWindowHandle.ToInt64()
    $result=@{pid=$proc.Id;hwnd=$editorHwnd;watcher=$watcher.Id}
    if($phase -eq 'history'){
        if(Visible-Line){throw 'Historical line already visible on the connection page'}
        Click-Control $env:IFW_OPEN_NAME 'Button'
        $null=Find-Control $env:IFW_CLOSE_LOG 'Button'
        $line=Find-Control $env:IFW_LOG_LINE
        if($line.Current.Name -cne $env:IFW_LOG_LINE){throw 'Displayed activity differs from the prior process'}
        $result.previousSessionLine=$line.Current.Name
        Click-Control $env:IFW_CLOSE_LOG 'Button'
        if(Visible-Line){throw 'Historical line remained visible after closing the session log'}
    } elseif($phase -in @('live-control','live-fixed')) {
        Read-LiveActivity $result
    } elseif($phase -eq 'event') {
        Open-EventChannel $result
    } elseif($phase -eq 'explorer') {
        if(Find-Explorer){throw 'Private log directory already open'}
        Click-Control $env:IFW_OPEN_NAME 'Button'
        $limit=(Get-Date).AddSeconds(20)
        do {$window=Find-Explorer;if(-not $window){Start-Sleep -Milliseconds 160}} until($window -or (Get-Date) -ge $limit)
        if(-not $window -or -not $window.Visible -or [int64]$window.HWND -eq 0){throw 'Private log directory did not open in Explorer'}
        $result.explorerHwnd=[int64]$window.HWND
        $result.directory=$window.Document.Folder.Self.Path
        $window.Quit()
        $window=$null
        Activate-Editor
    } else {throw 'Unknown log observer mode'}
    if($env:IFW_LIVE_PYTHON -and $phase -in @('explorer','event')){
        $null=Wait-FollowReaders 0
        $result.externalReaderCount=0
    }
    if($watcher.HasExited -or (Select-Watcher).Id -ne $watcher.Id){throw 'Open logs displaced the monitoring worker'}
    $result.watcherPreserved=$true
    Click-Control $env:IFW_QUIT_NAME 'Button'
    $result.quitExit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($result.quitExit -ne 0){throw 'Ordinary editor Quit failed'}
    $result | ConvertTo-Json -Compress
} finally {
    if($window){$window.Quit()}
    if($watcher){$watcher.Dispose()}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    $identity.Dispose()
}

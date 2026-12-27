# Loaded after the standard editor, settings and Explorer observers.
function Read-PausedScan([string[]]$labels, [bool]$german) {
    $errorTitle=if($german){'Synchronisationsfehler'}else{'Sync error'}
    $title=if($german){'Letzter Durchlauf'}else{'Last scan'}
    $diagnostic=if($german){'Der Scan endete mit ausstehenden oder fehlgeschlagenen Dateiübertragungen.'}else{'scan ended with pending or failed files'}
    $reason=$null
    for($i=0;$i -lt $labels.Count;$i++){
        $name=$labels[$i]
        if($name -cin @('Activity log','Aktivitätsprotokoll')){return}
        if($name -cin @('Sync error','Synchronisationsfehler')){
            if($reason -or $name -cne $errorTitle -or $labels[$i+1] -cne $diagnostic){return}
            $reason=$labels[$i+1]
        }
        if($name -cin @('Last scan','Letzter Durchlauf')){
            if(-not $reason -or $name -cne $title){return}
            $row=Read-OverviewScan $name $labels[$i+1] $false
            $expected=@{uploaded=0;downloaded=0;unchanged=0;pending=1;failed=0}
            if($row -and $row.counts.Count -eq 5 -and (Test-ScanCounts $row.counts $expected)){
                return @{errorHeading=$errorTitle;reason=$reason;heading=$name;summary=$row.visible}
            }
            return
        }
    }
}

function Wait-PausedScan([bool]$german){
    $end=(Get-Date).AddSeconds(16)
    do {
        try {
            $root=[Windows.Automation.AutomationElement]::FromHandle($hwnd)
            $all=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
            $labels=@(foreach($node in $all){
                $item=$node.Current
                if($item.ProcessId -eq $app.Id -and -not $item.IsOffscreen -and $item.Name){$item.Name}
            })
            $row=Read-PausedScan $labels $german
            if($row){return $row}
        }catch [Windows.Automation.ElementNotAvailableException]{
            # A new layout invalidates the entire previous traversal.
        }catch [Runtime.InteropServices.COMException]{
            if($_.Exception.HResult -ne 0x80004005){throw}
        }
        Start-Sleep -Milliseconds 120
    }until((Get-Date) -ge $end)
    throw "No matching paused diagnostic and current Last scan in $mode (German=$german)"
}

function Confirm-Idle {
    $end=(Get-Date).AddSeconds(12)
    do {
        $children=@(Get-CimInstance Win32_Process -Filter ('ParentProcessId = '+$app.Id) | Where-Object {
            $_.ExecutablePath -ieq (Join-Path ([IO.Path]::GetDirectoryName($gui)) 'immich-folder-watch-worker.exe')
        })
        if($app.HasExited -or $app.MainWindowHandle -ne $hwnd){throw "Lost original editor during $mode"}
        if($children.Count -eq 0){return $children.Count}
        Start-Sleep -Milliseconds 120
    }until((Get-Date) -ge $end)
    throw "Worker still active in $mode"
}

function Wait-LanguageState($language,$expected){
    $end=(Get-Date).AddSeconds(6)
    do{
        $node=Find-Control $language 'ComboBox'
        if($node){
            $pattern=$node.GetCurrentPattern([Windows.Automation.ExpandCollapsePattern]::Pattern)
            $current=[string]$pattern.Current.ExpandCollapseState
            if($current -ceq $expected){return $current}
        }
        Start-Sleep -Milliseconds 100
    }until((Get-Date) -ge $end)
    throw "Expected $language to be $expected, saw $current"
}

function Switch-Draft($settings,$language,$choice,$overview){
    Use-SettingsControl (Wait-Label $app @($settings) -Exact) 'Select'
    $null=Scroll-To $language 'ComboBox'
    Wait-LanguageState $language 'Collapsed'
    foreach($action in 'Expand','Collapse','Expand'){
        Use-SettingsControl (Scroll-To $language 'ComboBox') $action
        if($action -eq 'Expand'){
            Wait-LanguageState $language 'Expanded'
            $null=Wait-Label $app @($choice) -Exact
        }else{
            Wait-LanguageState $language 'Collapsed'
        }
    }
    Use-SettingsControl (Wait-Label $app @($choice) -Exact) 'Select'
    Use-SettingsControl (Wait-Label $app @($overview) -Exact) 'Select'
}

function Get-ScanShellOwners([int]$session){
    Get-Process explorer,ShellExperienceHost,ShellHost -ErrorAction SilentlyContinue |
        Where-Object SessionId -eq $session | Select-Object -ExpandProperty Id
}

function Wait-ScanPopup([string]$expect){
    $end=(Get-Date).AddSeconds(32)
    $initial=@($owners)
    $sweeps=0
    $pointer=[ProductTray+Pt]::new()
    if(-not [ProductTray]::GetCursorPos([ref]$pointer)){throw 'Cannot record cursor position'}
    try {
        do{
            # ShellExperienceHost may start only when Explorer posts the first toast.
            $current=@(Get-ScanShellOwners $app.SessionId)
            $sweeps++
            $popup=Find-Popup ([NoticeSurface]::Visible([int[]]$current))
            if($popup){
                return @{message=$popup.message;pid=$popup.pid;hwnd=$popup.hwnd;surface=$popup.surface
                         initialOwners=$initial;observedOwners=$current;sweeps=$sweeps}
            }
            Start-Sleep -Milliseconds 90
        }until((Get-Date) -ge $end)
        throw "Expected a visible Explorer banner during $mode after $sweeps sweeps (initial $initial, last $current)"
    }finally{
        # Leaving the pointer over a banner can block the next one.
        [ProductTray]::Restore($pointer)
    }
}

$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$mode=$env:IFW_SCAN_PHASE
$app=Get-Process -Id ([int]$env:IFW_EDITOR_PID)
if($app.Path -ine $gui -or $app.SessionId -ne (Get-Process -Id $PID).SessionId){throw 'Wrong packaged desktop or session'}
if($mode -eq 'prepare'){
    $null=Wait-Label $app @('Stop watching') -Exact
    $window=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
    $pattern=$null
    if($window.TryGetCurrentPattern([Windows.Automation.WindowPattern]::Pattern,[ref]$pattern) -and $pattern.Current.CanMaximize){
        $pattern.SetWindowVisualState([Windows.Automation.WindowVisualState]::Maximized)
    }
}
$hwnd=$app.MainWindowHandle
if($hwnd -eq 0){throw "No visible editor during $mode"}
$result=@{editorPid=$app.Id;editor=$app.Path;window=$hwnd.ToInt64();session=$app.SessionId}
switch($mode){
    'prepare' {
        $result.summary=(Wait-Label $app @('Last scan') -Scan @{uploaded=0;pending=0;failed=0}).visible
        $watchers=@(Watcher $app)
        if($watchers.Count -ne 1){throw 'Missing the original watcher'}
        $result.watcherPid=$watchers[0].ProcessId
        Click-Label $app @('Stop watching')
        $null=Wait-Label $app @('Watching stopped') -Exact
    }
    'pending' {
        Click-Label $app @('Scan once')
        $result.popup=Wait-ScanPopup 'Synchronization needs attention. Open Overview for details.'
        $result.overview=Wait-PausedScan $false
    }
    'languages' {
        $null=Confirm-Idle
        $result.toGerman=@(Switch-Draft 'Settings' 'Language' 'Deutsch' 'Übersicht')
        $result.german=Wait-PausedScan $true
        $null=Confirm-Idle
        $result.toEnglish=@(Switch-Draft 'Einstellungen' 'Sprache' 'English' 'Overview')
        $result.englishAgain=Wait-PausedScan $false
        $null=Confirm-Idle
        Click-Label $app @('Reload saved profile')
        Click-Label $app @('Reload saved settings')
        $null=Wait-Label $app @('Profile opened') -Exact
        $null=Scroll-To 'Scan once' 'Button'
        $result.reloadedWhilePaused=$true
    }
    'retry' {
        Click-Label $app @('Scan once')
        $result.popup=Wait-ScanPopup 'Your requested scan has finished.'
        $result.summary=(Wait-Label $app @('Last scan') -Scan @{uploaded=1;pending=0;failed=0}).visible
    }
    default {throw 'Unexpected scan phase'}
}
$null=Wait-Label $app @('Start watching') -Exact
$result.workerCount=Confirm-Idle
if($mode -eq 'retry'){
    Use-SettingsControl (Scroll-To 'Quit' 'Button') 'Invoke'
}
$result | ConvertTo-Json -Compress -Depth 5

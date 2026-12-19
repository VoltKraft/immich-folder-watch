# The script block is decoded explicitly because Windows PowerShell 5.1 otherwise
# reads BOM-less UTF-8 scripts using the locale code page.
. ([scriptblock]::Create([IO.File]::ReadAllText($env:IFW_FIRST_CONTROLS,[Text.Encoding]::UTF8)))
$labels.addNext=@('Add folder','Ordner hinzufügen')
$mode="Three folders ($phase)"
$area=$env:IFW_MODE_AREA
$clocks=@{}
$workers=[Collections.Generic.List[int]]::new()
$workerTimes=[Collections.Generic.List[string]]::new()
$runtimeImages=[Collections.Generic.List[object]]::new()
$portableLaunch=$null

function Record-Runtime([Diagnostics.Process]$process) {
    if (-not $env:IFW_PORTABLE_LAUNCHER) {return}
    $dll=if ($env:IFW_SYSTEM_UCRT -eq '1') {'ucrtbase.dll'} else {'vcruntime140.dll'}
    $image=@($process.Modules | Where-Object ModuleName -ieq $dll)
    if ($env:IFW_SYSTEM_UCRT -eq '1' -and -not $env:IFW_PORTABLE_UPDATE -and
        ($process.Modules | Where-Object ModuleName -like 'vcruntime*.dll')) {
        throw "Unexpected Visual C++ runtime for process $($process.Id)"
    }
    if ($image.Count -ne 1 -or $image[0].FileName -ine (Join-Path $env:SystemRoot ('System32\' + $dll))) {
        throw "Unexpected runtime for process $($process.Id): $($image.FileName)"
    }
    $runtimeImages.Add(@{pid=$process.Id;exe=$process.Path;runtime=$image[0].FileName})
}

function Press-ModeNode($node,[bool]$expand) {
    $label=$node.Current.Name
    $p=$null
    if($expand -and $node.TryGetCurrentPattern([Windows.Automation.ExpandCollapsePattern]::Pattern,[ref]$p)){
        try{$p.Expand();$actions.Add(@{label=$label;method='UIA Expand'});return}catch [System.InvalidOperationException]{}
    }
    if(-not $expand -and $node.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern,[ref]$p)){
        try{$p.Select();$actions.Add(@{label=$label;method='UIA Select'});return}catch [System.InvalidOperationException]{}
    }
    if($node.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$p)){
        $p.Invoke();$actions.Add(@{label=$label;method='UIA Invoke'});return
    }
    if($node.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$p)){
        $p.Toggle();$actions.Add(@{label=$label;method='UIA Toggle'});return
    }
    $shell=New-Object -ComObject WScript.Shell
    $until=(Get-Date).AddSeconds(8)
    while(-not [NativeEditor]::Active($proc.Id) -and (Get-Date) -lt $until){
        $null=$shell.AppActivate($proc.Id)
        try{$node.SetFocus()}catch [System.InvalidOperationException]{}
        Start-Sleep -Milliseconds 120
    }
    $rect=$node.Current.BoundingRectangle
    [NativeEditor]::Click($proc.Id,[int]($rect.Left+$rect.Width/2),[int]($rect.Top+$rect.Height/2))
    $actions.Add(@{label=$label;method='Foreground click'})
}
function Select-Mode([string[]]$names){
    $window=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $query=[Windows.Automation.PropertyCondition]::new(
        [Windows.Automation.AutomationElement]::ControlTypeProperty,[Windows.Automation.ControlType]::ComboBox)
    $visible=@($window.FindAll([Windows.Automation.TreeScope]::Descendants,$query) |
        Where-Object {$_.Current.IsEnabled -and -not $_.Current.IsOffscreen})
    if($visible.Count -ne 1){throw "Expected one folder mode combo, found $($visible.Count)"}
    Press-ModeNode $visible[0] $true
    $pick=Wait-Label $proc $names -Exact
    Press-ModeNode $pick $false
}
function Capture-Worker {
    $null=Get-Control 'stop' 'Button'
    $until=(Get-Date).AddSeconds(20)
    do{
        $found=@(Watcher $proc)
        if($found.Count -eq 1 -and $found[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){
            $child=Get-Process -Id $found[0].ProcessId -ErrorAction Stop
            $null=$child.Handle
            $workers.Add($child.Id)
            $workerTimes.Add($child.StartTime.ToUniversalTime().ToString('o'))
            Record-Runtime $child
            return $child
        }
        Start-Sleep -Milliseconds 150
    }until((Get-Date) -ge $until)
    throw 'Missing watcher for the selected profile'
}
function Observe([string]$stage){
    $request=Join-Path $area ($stage+'.request')
    $reply=Join-Path $area ($stage+'.json')
    [IO.File]::WriteAllText($request,'')
    $until=(Get-Date).AddSeconds(180)
    while(-not [IO.File]::Exists($reply)){
        if((Get-Date) -gt $until){throw "No host and database confirmation for $stage"}
        Start-Sleep -Milliseconds 150
    }
    $ack=[IO.File]::ReadAllText($reply) | ConvertFrom-Json
    $clocks[$stage]=Wait-LabelText $proc @($ack.clock)
}

$relocation=$null
if ($env:IFW_PORTABLE_UPDATE) {
    . ([scriptblock]::Create([IO.File]::ReadAllText($env:IFW_PORTABLE_UPDATE,[Text.Encoding]::UTF8)))
}
if ($env:IFW_PORTABLE_UPDATE -and $phase -in 'login','restart') {
    $proc=Start-LoginEntry
} elseif ($env:IFW_PORTABLE_LAUNCHER) {
    $startInfo=[Diagnostics.ProcessStartInfo]::new($env:IFW_PORTABLE_LAUNCHER)
    $startInfo.WorkingDirectory=$area
    $startInfo.UseShellExecute=$true
    if ($phase -eq 'configure') {$startInfo.Arguments='--profile "'+$env:IFW_EDITOR_PROFILE+'"'}
    $starter=[Diagnostics.Process]::Start($startInfo)
    if (-not $starter.WaitForExit(20000) -or $starter.ExitCode -ne 0) {throw 'The portable launcher failed to start the editor.'}
    $until=(Get-Date).AddSeconds(20)
    do{
        $found=@(Get-CimInstance Win32_Process -Filter "Name='immich-folder-watch.exe'" | Where-Object {
            $_.ParentProcessId -eq $starter.Id -and $_.ExecutablePath -ieq $gui
        })
        if ($found.Count -eq 1) {break}
        Start-Sleep -Milliseconds 100
    }until((Get-Date) -ge $until)
    if ($found.Count -ne 1) {throw 'No packaged editor owned by this successful launcher invocation.'}
    $hasProfile=$found[0].CommandLine.Contains(('--profile "'+$env:IFW_EDITOR_PROFILE+'"'))
    if ($hasProfile -ne ($phase -eq 'configure')) {throw 'The child command line does not match the requested profile.'}
    $proc=Get-Process -Id $found[0].ProcessId -ErrorAction Stop
    $portableLaunch=@{pid=$starter.Id;exit=$starter.ExitCode;editor=$found[0].ExecutablePath
        commandLine=$found[0].CommandLine;explicitProfile=$hasProfile}
    $starter.Dispose()
}else{$proc=Start-Editor}
$identity=Get-Process -Id $proc.Id
$handle=$identity.Handle
$editorStart=$identity.StartTime.ToUniversalTime().ToString('o')
$child=$null
$overview=$null
try{
    $null=Wait-Label $proc $labels.overview -Exact
    Record-Runtime $proc
    $window=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $wp=$null
    if($window.TryGetCurrentPattern([Windows.Automation.WindowPattern]::Pattern,[ref]$wp) -and $wp.Current.CanMaximize){
        $wp.SetWindowVisualState([Windows.Automation.WindowVisualState]::Maximized)
    }
    $null=(New-Object -ComObject WScript.Shell).AppActivate($proc.Id)
    if($phase -eq 'configure'){
        Use-Control 'add'
        Set-Field 'path' $env:IFW_MODE_ALL
        Select-Mode @('Upload all files','Alle Dateien hochladen')
        Set-Field 'album' 'QA All'
        Use-Control 'addNext'
        Set-Field 'path' $env:IFW_MODE_NEW
        Set-Field 'album' 'QA New'
        Use-Control 'addNext'
        Set-Field 'path' $env:IFW_MODE_MIRROR
        Select-Mode @('Bidirectional sync','In beide Richtungen synchronisieren')
        Set-Field 'album' 'QA Mirror'
        Use-Control 'connection'
        Set-Field 'url' $env:IFW_TRIAL_URL
        Set-Field 'key' $env:IFW_TRIAL_KEY
        Use-Control 'http' 'CheckBox'
        Use-Control 'apply'
        $null=Wait-Label $proc $labels.applied
        Use-Control 'overview'
        $current=Wait-LabelText $proc ($labels.start+$labels.stop) -Exact
        if($labels.start -ccontains $current){Use-Control 'start'}
        $child=Capture-Worker
        Observe 'initial'
        Use-Control 'stop'
        if(-not $child.WaitForExit(20000)){throw 'Stop watching left its worker running'}
        $child.Dispose();$child=$null
        $null=Get-Control 'start' 'Button'
        Observe 'stopped'
        Observe 'paused'
        if(@(Watcher $proc).Count){throw 'A watcher was running during the pause'}
        Use-Control 'start'
        $child=Capture-Worker
        Observe 'resumed'
        if ($env:IFW_PORTABLE_UPDATE) {$relocation=Move-WhileOpen} else {Observe 'live'}
    }else{
        $child=Capture-Worker
        # Six existing photos settle before the live arrival, seven after it.
        # The first inventory also reports zero transfers while those files are pending.
        $unchanged=if ($phase -eq 'restart') {7} else {6}
        $scan=Wait-Scan $proc @{uploaded=0;downloaded=0;unchanged=$unchanged;pending=0;failed=0}
        $overview=$scan.visible
        if ($env:IFW_PORTABLE_UPDATE) {
            $relocation=Read-UpdatedEntry
            if ($phase -eq 'login') {Observe 'live'}
            if ($phase -eq 'restart') {Observe 'restart'}
        }else{Observe 'restart'}
    }
    Use-Control 'quit'
    $exit=[NativeEditor]::ExitCode($handle,16000)
    if($exit -ne 0 -or -not $child.WaitForExit(16000)){throw 'Ordinary editor Quit failed'}
    $report=@{editorPid=$proc.Id;editorStart=$editorStart;workerPids=$workers.ToArray();workerStarts=$workerTimes.ToArray();
      exit=$exit;overview=$overview;visibleClocks=$clocks;
      actions=$actions.ToArray();uiCulture=[Globalization.CultureInfo]::CurrentUICulture.Name}
    if ($phase -ne 'configure') {$report.scanHeading=$scan.heading}
    if ($portableLaunch) {$report.portableLaunch=$portableLaunch;$report.runtimeImages=$runtimeImages.ToArray()}
    if ($env:IFW_PORTABLE_UPDATE) {
        if ($phase -eq 'configure') {Restore-WithMissingDonor}
        $report.relocation=$relocation
        $report.runtimeImages=$runtimeImages.ToArray()
    }
    $report | ConvertTo-Json -Depth 6 -Compress
}finally{
    if($child){$child.Dispose()}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(10000)}
    $identity.Dispose()
}

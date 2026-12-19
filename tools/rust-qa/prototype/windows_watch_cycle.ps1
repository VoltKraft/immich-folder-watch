$gui=$env:IFW_LARGE_GUI
$mode=$env:IFW_LARGE_MODE
if(-not $mode){$mode='large album'}
$counts=if($env:IFW_LARGE_COUNTS){$env:IFW_LARGE_COUNTS.Split(',')}else{@(256,257,256)}
$app=Start-Editor $env:IFW_LARGE_PROFILE
$held=@()
function Wait-Observer {
    $limit=(Get-Date).AddSeconds(180)
    while(-not [IO.File]::Exists((Join-Path $env:IFW_LARGE_ROOT 'ready'))){
        if([IO.File]::Exists((Join-Path $env:IFW_LARGE_ROOT 'cancel')) -or (Get-Date) -ge $limit){throw 'Missing initial confirmed files'}
        Start-Sleep -Milliseconds 100
    }
}
function Signal([string]$name){[IO.File]::WriteAllText((Join-Path $env:IFW_LARGE_ROOT $name),'ready')}
function Wait-Inventory([string]$name){
    $deadline=(Get-Date).AddSeconds(90)
    while(-not [IO.File]::Exists((Join-Path $env:IFW_LARGE_ROOT $name))){
        if([IO.File]::Exists((Join-Path $env:IFW_LARGE_ROOT 'cancel')) -or (Get-Date) -ge $deadline){throw "Missing $name inventory"}
        Start-Sleep -Milliseconds 100
    }
}
function Get-Scan([int]$count,[int]$failed){
    $sep='  '+[char]183+'  '
    $label=('0 uploaded','0 downloaded',"$count unchanged",'0 pending',"$failed failed") -join $sep
    $limit=(Get-Date).AddSeconds(50)
    do{
        # A newly displayed sync error moves both sections while the observer waits.
        $start=(Wait-Label $app @('Last scan') -Exact).Current.BoundingRectangle.Bottom
        $end=(Wait-Label $app @('Activity log') -Exact).Current.BoundingRectangle.Top
        $root=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
        $condition=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$label)
        $matches=$root.FindAll([Windows.Automation.TreeScope]::Descendants,$condition)
        foreach($candidate in $matches){
            try{
                $current=$candidate.Current
                $box=$current.BoundingRectangle
                if(-not $current.IsOffscreen -and $box.Top -ge $start -and $box.Bottom -le $end){return $current.Name}
            }catch [Windows.Automation.ElementNotAvailableException]{}
        }
        Start-Sleep -Milliseconds 100
    }until((Get-Date) -ge $limit)
    throw "Last scan did not display $label"
}
function Get-Watcher {
    $limit=(Get-Date).AddSeconds(10)
    do{
        $watch=@(Watcher $app)
        if($watch.Count){break}
        Start-Sleep -Milliseconds 100
    }until((Get-Date) -ge $limit)
    if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($env:IFW_LARGE_PROFILE)){throw 'Missing unique watcher on the selected profile'}
    $heldWatch=Get-Process -Id $watch[0].ProcessId -ErrorAction Stop
    $null=$heldWatch.Handle
    return $heldWatch
}
try {
    Wait-Observer
    $start=Get-Scan ([int]$counts[0]) 0
    $first=Get-Watcher
    $held+=@($first)
    Signal 'add'
    $initial=Get-Scan ([int]$counts[1]) ([int]$env:IFW_LARGE_MIDDLE_FAILURES)
    Signal 'remove'
    Wait-Inventory 'observed'
    $last=Get-Scan ([int]$counts[2]) ([int]$env:IFW_LARGE_FAILURES)
    Click-Label $app @('Stop watching')
    if(-not $first.WaitForExit(15000)){throw 'Stop did not drain the original watcher'}
    $null=Wait-Label $app @('Watching stopped') -Exact
    Click-Label $app @('Start watching')
    $null=Wait-Label $app @('Stop watching') -Exact
    $second=Get-Watcher
    $held+=@($second)
    if($first.Id -eq $second.Id){throw 'Start did not open a new watcher'}
    Signal 'restarted'
    Wait-Inventory 'restart-observed'
    $restart=Get-Scan ([int]$counts[2]) ([int]$env:IFW_LARGE_FAILURES)
    if($env:IFW_RESOLVED_COUNT){
        Signal 'resolve'
        Wait-Inventory 'resolved'
        $resolved=Get-Scan ([int]$env:IFW_RESOLVED_COUNT) 0
    }
    Quit-Editor $app
    if(-not $second.WaitForExit(15000)){throw 'Quit did not drain the restarted watcher'}
    $result=@{editorPid=$app.Id;watchers=@($first.Id,$second.Id);initial=$start;before=$initial;after=$last;
              restart=$restart;normalQuit=$true}
    if($env:IFW_RESOLVED_COUNT){$result.resolved=$resolved}
    $result|ConvertTo-Json -Compress
} finally {
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit(8000)|Out-Null}
    foreach($child in $held){$child.Dispose()}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}

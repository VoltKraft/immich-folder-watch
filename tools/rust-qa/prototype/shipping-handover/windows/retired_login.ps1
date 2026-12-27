$gui=$env:IFW_LAUNCH_GUI
$mode='retired-login'
$startup=[Environment]::GetFolderPath('Startup')
$entry=$env:IFW_REPEAT_LOGIN_PATH
$scratch=$env:IFW_REPEAT_SCRATCH
$archive=$env:IFW_REPEAT_LOGIN_ARCHIVE
$token=$env:IFW_REPEAT_SELECTION
$currentArgs='--autostart --profile "'+$env:IFW_REPEAT_DEST+'" --expect-profile '+$token
$labels=@('Start in background at login','Bei Anmeldung im Hintergrund starten')
$previousAction=@('Remove previous login entry',$env:IFW_REPEAT_ACTION_DE)
$confirm=@('Remove login entry','Autostarteintrag entfernen')
$retry=@('Check login startup again',$env:IFW_REPEAT_RETRY_DE)
$shell=New-Object -ComObject WScript.Shell
function Press([string[]]$names){
    $end=(Get-Date).AddSeconds(12)
    do{
        $node=Wait-Label $app $names -Exact
        if($node.Current.IsEnabled){
            $node.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
            return
        }
        Start-Sleep -Milliseconds 100
    }until((Get-Date) -ge $end)
    throw "Unavailable action: $names"
}
function Toggle-Control([string[]]$names,[bool]$wasOn){
    $node=Wait-Label $app $names -Exact
    $pattern=$node.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern)
    if(-not $node.Current.IsEnabled -or ($pattern.Current.ToggleState -eq [Windows.Automation.ToggleState]::On) -ne $wasOn){
        throw "Unexpected state for $names"
    }
    $pattern.Toggle()
}
function Open-Prompt{
    Press $previousAction
    $null=Wait-LabelText $app @('Remove login entry for the previous profile?',$env:IFW_REPEAT_HEADING_DE) -Exact
    $null=Wait-LabelText $app @($env:IFW_REPEAT_PREVIOUS) -Exact
}
function Has-VisibleControl([string[]]$names){
    $tree=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
    $visible=$tree.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
    foreach($n in $visible){
        if(-not $n.Current.IsOffscreen -and $n.Current.Name -cin $names){return $true}
    }
    return $false
}
function Signature([string]$path){
    $id=& $env:IFW_REPEAT_PYTHON -IB -c 'import os,sys; print(os.stat(sys.argv[1]).st_ino)' $path
    if($LASTEXITCODE -ne 0 -or -not $id){throw "No NTFS identity for $path"}
    return ($id+':'+(Get-FileHash -LiteralPath $path).Hash.ToLowerInvariant())
}
function Keep-Signature([string]$path,[string]$expected){
    if((Signature $path) -cne $expected){throw "The expected login file changed: $path"}
}
function Links{
    Get-ChildItem -LiteralPath $startup -Filter 'Immich Folder Watch Prototype *.lnk'
}
function Wait-ForEntry([string]$path,[bool]$exists){
    $end=(Get-Date).AddSeconds(10)
    while([IO.File]::Exists($path) -ne $exists){
        if((Get-Date) -ge $end){throw "Unexpected presence of $path"}
        Start-Sleep -Milliseconds 100
    }
}
function Check-Watcher{
    $end=(Get-Date).AddSeconds(15)
    do{
        $found=@(Watcher $app)
        if($found.Count -eq 1 -and $found[0].CommandLine.Contains($env:IFW_REPEAT_DEST) -and $found[0].CommandLine.Contains($token)){
            return $found[0]
        }
        Start-Sleep -Milliseconds 150
    }until((Get-Date) -ge $end)
    throw 'The login did not start a watcher for the selected import'
}
function Close-Editor{
    Quit-Editor $app
    $app.Dispose()
    Set-Variable -Name app -Value $null -Scope 1
}
$app=$null
$current=$null
$testFiles=@{}
try{
    if([IO.Path]::GetDirectoryName($entry) -ine $startup -or @(Links).Count){throw 'Expected empty prototype login slots in the test account'}
    [IO.File]::Copy($archive,$entry)
    $testFiles[$entry]=$true
    $r=@{previous=$env:IFW_REPEAT_PREVIOUS;cancelled=Signature $entry;former=$entry}
    $app=Start-Editor ''
    Toggle-Control @('Settings','Einstellungen') $false
    Open-Prompt
    $keep=@('Keep login entry','Autostarteintrag behalten')
    Press $keep
    $end=(Get-Date).AddSeconds(8)
    while(Has-VisibleControl $keep){
        if((Get-Date) -ge $end){throw 'Cancelling did not dismiss the previous-login confirmation'}
        Start-Sleep -Milliseconds 100
    }
    Keep-Signature $entry $r.cancelled
    Toggle-Control $labels $false
    $end=(Get-Date).AddSeconds(10)
    do{
        $new=@(Links | Where-Object {$_.FullName -ine $entry})
        if($new.Count -eq 1){break}
        Start-Sleep -Milliseconds 120
    }until((Get-Date) -ge $end)
    if($new.Count -ne 1){throw 'Current import failed to register its own startup shortcut'}
    $current=$new[0].FullName
    $actual=$shell.CreateShortcut($current)
    if($actual.TargetPath -ine $gui -or $actual.Arguments -cne $currentArgs){throw 'Wrong current login command'}
    $testFiles[$current]=$true
    $r.current=Signature $current
    $r.currentPath=$current
    $r.currentTarget=$actual.TargetPath
    $r.currentArguments=$actual.Arguments
    Keep-Signature $entry $r.cancelled
    Open-Prompt
    [IO.File]::Move($entry,(Join-Path $scratch 'held-original.lnk'))
    [IO.File]::Copy($archive,$entry)
    $r.refusedIdenticalCopy=Signature $entry
    if($r.refusedIdenticalCopy -ceq $r.cancelled){throw 'Identical replacement reused the pinned NTFS file ID'}
    Press $confirm
    Press $retry
    Keep-Signature $entry $r.refusedIdenticalCopy
    Open-Prompt
    [IO.File]::Move($entry,(Join-Path $scratch 'held-copy.lnk'))
    $foreign=$shell.CreateShortcut($entry)
    $foreign.TargetPath=Join-Path $env:SystemRoot 'System32\whoami.exe'
    $foreign.Arguments=$env:IFW_REPEAT_LOGIN_ARGS
    $foreign.Description='Immich Folder Watch Rust prototype autostart'
    $foreign.Save()
    $r.refusedReplacement=Signature $entry
    Press $confirm
    $null=Wait-LabelText $app $retry -Exact
    Keep-Signature $entry $r.refusedReplacement
    Keep-Signature $current $r.current
    Close-Editor
    $app=Start-Editor ''
    Toggle-Control @('Settings','Einstellungen') $false
    $node=Wait-Label $app $labels -Exact
    if($node.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern).Current.ToggleState -ne [Windows.Automation.ToggleState]::On){
        throw 'Current login setting was disabled by a foreign predecessor shortcut'
    }
    if(Has-VisibleControl $previousAction){throw 'Settings offered to remove a foreign shortcut'}
    Keep-Signature $entry $r.refusedReplacement
    $r.sameEditorRecheckPid=$app.Id
    [IO.File]::Move($entry,(Join-Path $scratch 'foreign.lnk'))
    [IO.File]::Copy($archive,$entry)
    $r.reconfirmed=Signature $entry
    Toggle-Control @('Overview',$env:IFW_REPEAT_OVERVIEW_DE) $false
    $null=Wait-Scan $app @{unchanged=4}
    Toggle-Control @('Settings','Einstellungen') $false
    Open-Prompt
    Press $confirm
    Wait-ForEntry $entry $false
    Keep-Signature $current $r.current
    Close-Editor
    $app=Start-Process -FilePath $actual.TargetPath -ArgumentList $actual.Arguments -PassThru
    $watch=Check-Watcher
    $activation=Start-Editor ''
    try{
        if(-not $activation.WaitForExit(15000) -or $activation.ExitCode -ne 0){throw 'Ordinary foreground activation failed'}
    }finally{$activation.Dispose()}
    $scan=Wait-Scan $app @{uploaded=0;unchanged=4}
    $r.scan=$scan.canonical
    $r.visibleScan=$scan.visible
    $r.scanHeading=$scan.heading
    if((Check-Watcher).ProcessId -ne $watch.ProcessId){throw 'Current login replaced its watcher'}
    $r.watcherCommand=$watch.CommandLine
    $r.watcherPid=$watch.ProcessId
    Toggle-Control @('Settings','Einstellungen') $false
    Keep-Signature $current $r.current
    Toggle-Control $labels $true
    Wait-ForEntry $current $false
    Close-Editor
    $app=$null
    $r|ConvertTo-Json -Compress
}finally{
    if($app){try{if(-not $app.HasExited){$app.Kill();$null=$app.WaitForExit(10000)}}finally{$app.Dispose()}}
    # Preserve the temporary desktop's observed files outside Startup on a failed visit.
    foreach($path in $testFiles.Keys){
        if([IO.File]::Exists($path)){[IO.File]::Move($path,(Join-Path $scratch ([IO.Path]::GetFileName($path))))}
    }
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}

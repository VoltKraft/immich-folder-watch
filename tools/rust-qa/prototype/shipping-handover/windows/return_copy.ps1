$ErrorActionPreference='Stop'
$mode='desktop return to .NET'
$gui=$env:IFW_LAUNCH_GUI
$profile=$env:IFW_RETURN_PROFILE
$gates=$env:IFW_RETURN_GATES
$de=$env:IFW_RETURN_DE | ConvertFrom-Json
function Press-ReturnControl([Diagnostics.Process]$app,[string[]]$names) {
    $end=(Get-Date).AddSeconds(10)
    do {
        $item=Wait-Label $app $names -Exact
        if($item.Current.IsEnabled){break}
        Start-Sleep -Milliseconds 100
    } until((Get-Date) -ge $end)
    if(-not $item.Current.IsEnabled){throw ('Disabled control: '+($names -join '/'))}
    $pattern=$null
    if($item.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$pattern)){$pattern.Invoke();return}
    if($item.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$pattern)){$pattern.Toggle();return}
    Click-Label $app $names
}
function Open-ReturnPrompt([Diagnostics.Process]$app){
    Press-ReturnControl $app @('Prepare return to .NET',$de.prepare)
    return Wait-LabelText $app @('Prepare a verified copy for .NET?',$de.prompt) -Exact
}
function Wait-Gate([string]$name) {
    $path=Join-Path $gates $name
    $end=(Get-Date).AddSeconds(35)
    while(-not [IO.File]::Exists($path)){
        if((Get-Date) -ge $end){throw ('Missing test observation: '+$name)}
        Start-Sleep -Milliseconds 100
    }
}
$app=Start-Editor ''
try {
    $baseline=Wait-LabelText $app @('2 unchanged')
    if(-not $baseline.Contains('0 uploaded')){throw 'The initial scan repeated a mapped upload'}
    $watch=@(Watcher $app)
    if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($profile)){throw 'Invalid imported watcher'}
    $hwnd=$app.MainWindowHandle.ToInt64()
    Press-ReturnControl $app @('Settings','Einstellungen')
    $prompt=Open-ReturnPrompt $app
    $scope=Wait-LabelText $app @('The final scan covers only selected files. Back up edits to excluded files and inactive folders separately. Cleanup checksums stay in the Rust profile.',$de.scope) -Exact
    Press-ReturnControl $app @('Cancel','Abbrechen')
    $null=Wait-LabelText $app @('Prepare return to .NET',$de.prepare) -Exact
    $same=@(Watcher $app)
    if($same.Count -ne 1 -or $same[0].ProcessId -ne $watch[0].ProcessId){throw 'Cancel changed the running watcher'}
    $pending=[IO.File]::Open($env:IFW_RETURN_FILE,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
    try { $bytes=[Convert]::FromBase64String($env:IFW_RETURN_BODY);$pending.Write($bytes,0,$bytes.Length);$pending.Flush($true) }
    finally {$pending.Dispose()}
    Wait-Gate 'received-refused'
    $null=Open-ReturnPrompt $app
    Press-ReturnControl $app @('Run final scan and prepare copy',$de.confirm)
    $refusal=Wait-LabelText $app @('Could not prepare the return copy',$de.refused)
    $reason=Wait-LabelText $app @('scan ended with pending or failed files',$de.reason)
    if(@(Watcher $app).Count -ne 0){throw 'Return refusal unexpectedly resumed the watcher'}
    if(@(Get-ChildItem -LiteralPath $profile -Filter 'ifw-restored-*' -Directory).Count){throw 'Refused export published a copy'}
    [IO.File]::WriteAllText((Join-Path $gates 'ui-refused'),'')
    Wait-Gate 'allow-upload'
    $null=Open-ReturnPrompt $app
    Press-ReturnControl $app @('Run final scan and prepare copy',$de.confirm)
    $success=Wait-LabelText $app @('Verified copy for .NET',$de.ready)
    $copies=@(Get-ChildItem -LiteralPath $profile -Filter 'ifw-restored-*' -Directory)
    if($copies.Count -ne 1){throw 'Expected exactly one newly published return copy'}
    $directory=Wait-LabelText $app @($copies[0].FullName) -Exact
    $app.Refresh()
    if($app.MainWindowHandle.ToInt64() -ne $hwnd -or @(Watcher $app).Count){throw 'Return replaced the editor or resumed the watcher'}
    Quit-Editor $app
    @{editorPid=$app.Id;hwnd=$hwnd;watcherPid=$watch[0].ProcessId;cancelledWatcherPid=$same[0].ProcessId;
      prompt=$prompt;scanWarning=$scope;baseline=$baseline;refusal=$refusal;reason=$reason;success=$success;directory=$directory;exit=$app.ExitCode} | ConvertTo-Json -Compress
} finally {
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit()}
    $app.Dispose()
}

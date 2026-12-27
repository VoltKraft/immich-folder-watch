$gui=$env:IFW_EDITOR_EXE
$mode='NTFS cleanup retry'
try {
    $null=Wait-Label $proc @('Stop watching') -Exact
    $watch=@(Watcher $proc)
    if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){throw 'Missing the private watcher'}
    [IO.File]::WriteAllText($env:IFW_READY,'watching')
    $null=Wait-Label $proc @('Sync error') -Exact
    $failure=(Wait-Label $proc @(($env:IFW_PHOTO+': '))).Current.Name
    $failedSummary=(Wait-Label $proc @('1 failed')).Current.Name
    $firstClock=(Wait-Label $proc @('Last successful sync: ')).Current.Name
    [IO.File]::WriteAllText($env:IFW_OBSERVED,'refused')
    $end=(Get-Date).AddSeconds(35)
    while(-not [IO.File]::Exists($env:IFW_RECOVERED)){
        if((Get-Date) -ge $end){throw 'Timed out waiting for the recovered NTFS file'}
        Start-Sleep -Milliseconds 80
    }
    $expected='Last successful sync: '+[IO.File]::ReadAllText($env:IFW_RECOVERED)
    $lastClock=(Wait-Label $proc @($expected) -Exact).Current.Name
    $null=Wait-Label $proc @('Inactive') -Exact
    $cleanSummary=(Wait-Label $proc @('0 failed')).Current.Name
    $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $selector=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,'Sync error')
    $errors=@($root.FindAll([Windows.Automation.TreeScope]::Descendants,$selector) | Where-Object {-not $_.Current.IsOffscreen})
    if($errors.Count -ne 0){throw 'The Overview still shows an active file error'}
    if(@(Watcher $proc)[0].ProcessId -ne $watch[0].ProcessId){throw 'The monitoring worker changed'}
    Click-Control 'Quit' 'Button'
    $exit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($exit -ne 0){throw 'Editor did not quit normally'}
    @{editorPid=$proc.Id;watcherPid=$watch[0].ProcessId;fileError=$failure;failedSummary=$failedSummary;
      initialClock=$firstClock;finalClock=$lastClock;cleanSummary=$cleanSummary;activeErrors=$errors.Count;quit=$exit} |
        ConvertTo-Json -Compress
} finally {
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $proc.HasExited){$proc.Kill();$proc.WaitForExit()}
    $identity.Dispose()
}

$gui=$env:IFW_EDITOR_EXE
$mode=$env:IFW_ALBUM_PHASE
try {
    $null=Wait-Label $proc @('Stop watching') -Exact
    $want=if($mode -eq 'restart'){'3 unchanged'}else{$env:IFW_ALBUM_COUNT+' downloaded'}
    $expected='0 uploaded  '+[char]0xb7+'  '+$env:IFW_ALBUM_COUNT+' downloaded'
    $name=(Wait-Label $proc @($want)).Current.Name
    if(-not $name.StartsWith($expected) -or -not $name.Contains('0 pending')){throw 'Wrong counters on Windows Overview'}
    $failed=if($mode -eq 'reserved'){'1 failed'}else{'0 failed'}
    if(-not $name.EndsWith($failed)){throw 'Unexpected failed count on Windows Overview'}
    $watch=@(Watcher $proc)
    if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){throw 'Missing the private watcher'}
    Click-Control 'Quit' 'Button'
    $exit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($exit -ne 0){throw 'The Windows mirror did not quit normally'}
    @{summary=$name;editorPid=$proc.Id;workerPid=$watch[0].ProcessId;exit=$exit}|ConvertTo-Json -Compress
} finally {
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    $identity.Dispose()
}

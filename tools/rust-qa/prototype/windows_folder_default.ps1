$gui=$env:IFW_EDITOR_EXE
$mode='new watch folder'
$folder=$env:IFW_TEST_FOLDER
$profile=$env:IFW_EDITOR_PROFILE
$receipts=$env:IFW_TEST_RECEIPTS
$held=@()
function Read-Toggle {
    $box=Find-Control 'Include subfolders' 'CheckBox'
    $pattern=$box.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern)
    return $pattern.Current.ToggleState.ToString()
}
function Wait-Settled([int]$count) {
    $sep='  '+[char]183+'  '
    $text=('0 uploaded','0 downloaded',"$count unchanged",'0 pending','0 failed') -join $sep
    $null=Wait-Label $proc @($text) -Exact
}
function Applied-Worker([int]$initialCount) {
    $null=Find-Control 'Connection verified and configuration applied'
    Click-Control 'Overview'
    $start=Wait-Label $proc @('Start watching','Stop watching') -Exact
    if($start.Current.Name -ceq 'Start watching'){Click-Control 'Start watching' 'Button'}
    $null=Find-Control 'Stop watching' 'Button'
    Wait-Settled $initialCount
    $watch=@(Watcher $proc)
    if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($profile)){throw 'Missing applied watcher on the selected profile'}
    $running=Get-Process -Id $watch[0].ProcessId -ErrorAction Stop
    $null=$running.Handle
    return $running
}
function Read-Source {
    $worker=Join-Path ([IO.Path]::GetDirectoryName($gui)) 'immich-folder-watch-worker.exe'
    $summary=(& $worker --profile $profile describe | ConvertFrom-Json)
    if($LASTEXITCODE -ne 0 -or $summary.sources.Count -ne 1 -or $summary.sources[0].path -cne $folder -or
       $summary.sources[0].mode -cne 'uploadNew' -or $summary.sources[0].albumName -cne ''){throw 'The library-only upload source changed on reload'}
    return $summary.sources[0]
}
function Emit-Photo([string]$name,[switch]$Child){
    $base=if($Child){Join-Path $folder 'Nested'}else{$folder}
    [IO.File]::WriteAllBytes((Join-Path $base ($name+'.jpg')),[Text.Encoding]::ASCII.GetBytes($name))
}
function Await-Post([string]$name){
    $end=(Get-Date).AddSeconds(24)
    do {
        if([IO.File]::Exists((Join-Path $receipts $name))){return}
        Start-Sleep -Milliseconds 120
    } while((Get-Date) -lt $end)
    throw "Missing upload of $name"
}
function Quit-Checked {
    Click-Control 'Quit' 'Button'
    $exit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($exit -ne 0){throw "The ordinary editor returned $exit after Quit in $phase"}
    foreach($child in $held){if(-not $child.WaitForExit(12000)){throw 'Watcher failed to exit on quit'}}
}
try {
    if($env:IFW_REOPEN_SCOPE -eq 'yes'){
        $phase='reopen the opted-in folder'
        $null=Find-Control 'Stop watching' 'Button'
        Wait-Settled 4
        $watch=@(Watcher $proc)
        if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($profile)){throw 'Missing reopened watcher on this profile'}
        $reopened=Get-Process -Id $watch[0].ProcessId -ErrorAction Stop
        $null=$reopened.Handle
        $held+=@($reopened)
        Click-Control 'Folders'
        Click-Control $folder
        $checked=Read-Toggle
        if($checked -cne 'On' -or -not (Read-Source).includeSubdirectories){throw 'Recursive scope did not survive the desktop restart'}
        Click-Control 'Overview'
        Emit-Photo 'reopened-nested' -Child
        Await-Post 'reopened-nested'
        Wait-Settled 5
        Quit-Checked
        @{editorPid=$proc.Id;watcherPid=$reopened.Id;visibleToggle=$checked;normalQuit=$true} | ConvertTo-Json -Compress
        return
    }
    $phase='add the first watched folder'
    Click-Control 'Add watched folder' 'Button'
    $initial=Read-Toggle
    $expected=if($env:IFW_TEST_DEFAULT -eq 'old'){'On'}else{'Off'}
    if($initial -cne $expected){throw "New folder recursion was $initial, expected $expected"}
    Click-Control 'Local folder' 'Edit'
    Add-Type -AssemblyName System.Windows.Forms
    [Windows.Forms.Clipboard]::SetText($folder)
    [NativeEditor]::Paste($proc.Id)
    # This trial isolates recursion in a library-only source. Clear any folder-based album suggestion.
    Click-Control 'Immich album' 'Edit'
    [NativeEditor]::Replace($proc.Id,'')
    Click-Control 'Save and apply' 'Button'
    $running=Applied-Worker 0
    $held+=@($running)
    $first=Read-Source
    if([bool]$first.includeSubdirectories -ne ($initial -ceq 'On')){throw 'The checkbox and saved source scope differ'}
    Emit-Photo 'initial-nested' -Child
    Emit-Photo 'initial-root'
    Await-Post 'initial-root'
    Emit-Photo 'initial-fence'
    Await-Post 'initial-fence'
    if($initial -ceq 'On'){Await-Post 'initial-nested'}
    Wait-Settled $(if($initial -ceq 'On'){3}else{2})
    Click-Control 'Stop watching' 'Button'
    if(-not $running.WaitForExit(12000)){throw 'Initial watcher failed to drain'}
    $null=Find-Control 'Watching stopped'
    $before=@([IO.Directory]::GetFiles($receipts) | ForEach-Object {[IO.Path]::GetFileName($_)})
    if($env:IFW_TEST_DEFAULT -eq 'fixed'){
        $phase='explicitly include nested folders'
        Click-Control 'Folders'
        Click-Control $folder
        if((Read-Toggle) -cne 'Off'){throw 'Saved shallow scope was not reopened in the editor'}
        Click-Control 'Include subfolders' 'CheckBox'
        if((Read-Toggle) -cne 'On'){throw 'Editor did not enable recursion'}
        Click-Control 'Save and apply' 'Button'
        $enabled=Applied-Worker 3
        $second=Read-Source
        if(-not $second.includeSubdirectories){throw 'Explicitly selected recursive scope did not persist'}
        if($enabled.Id -eq $running.Id){throw 'Missing new watcher after enabling recursion'}
        $held+=@($enabled)
        Emit-Photo 'recursive-nested' -Child
        Await-Post 'recursive-nested'
        Wait-Settled 4
    }
    Quit-Checked
    @{initialToggle=$initial;initialSavedScope=$first.includeSubdirectories;initialPosts=$before;
      editorPid=$proc.Id;watcherPids=@($held | ForEach-Object {$_.Id});normalQuit=$true} | ConvertTo-Json -Compress
} finally {
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    foreach($child in $held){$child.Dispose()}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    $identity.Dispose()
}

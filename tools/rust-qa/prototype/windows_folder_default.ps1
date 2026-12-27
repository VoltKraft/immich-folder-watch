$gui=$env:IFW_EDITOR_EXE
$mode='new watch folder'
$folder=$env:IFW_TEST_FOLDER
$profile=$env:IFW_EDITOR_PROFILE
$receipts=$env:IFW_TEST_RECEIPTS
$held=@()
function Invoke-FooterButton([string]$name) {
    # Use the editor's accessible action. The button centre may fall outside the guest work area.
    $button=Find-Control $name 'Button'
    $window=$proc.MainWindowHandle
    $action=$button.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern)
    $state=$button.Current
    if($proc.HasExited -or $state.ProcessId -ne $proc.Id -or $state.IsOffscreen -or
       -not $state.IsEnabled -or $state.Name -cne $name -or
       $state.ControlType.ProgrammaticName -cne 'ControlType.Button' -or
       -not [NativeEditor]::Foreground($proc.Id,$window)){
        throw 'The requested footer button is unavailable in the foreground editor'
    }
    $action.Invoke()
}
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
    $script:scopeStep='applied'
    $null=Find-Control 'Connection verified and configuration applied'
    $script:scopeStep='overview'
    Click-Control 'Overview'
    $script:scopeStep='start'
    $start=Wait-Label $proc @('Start watching','Stop watching') -Exact
    if($start.Current.Name -ceq 'Start watching'){Click-Control 'Start watching' 'Button'}
    $null=Find-Control 'Stop watching' 'Button'
    $script:scopeStep='inventory'
    Wait-Settled $initialCount
    $script:scopeStep='watcher'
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
    Invoke-FooterButton 'Quit'
    $exit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($exit -ne 0){throw "The ordinary editor returned $exit after Quit in $phase"}
    foreach($child in $held){if(-not $child.WaitForExit(12000)){throw 'Watcher failed to exit on quit'}}
}
try {
    if($env:IFW_REOPEN_SCOPE -eq 'yes'){
        $phase='reopen'
        $script:scopeStep='start'
        $null=Find-Control 'Stop watching' 'Button'
        $script:scopeStep='inventory'
        Wait-Settled 4
        $script:scopeStep='watcher'
        $watch=@(Watcher $proc)
        if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($profile)){throw 'Missing reopened watcher on this profile'}
        $reopened=Get-Process -Id $watch[0].ProcessId -ErrorAction Stop
        $null=$reopened.Handle
        $held+=@($reopened)
        $script:scopeStep='select'
        Click-Control 'Folders'
        Click-Control $folder
        $script:scopeStep='toggle'
        $checked=Read-Toggle
        if($checked -cne 'On' -or -not (Read-Source).includeSubdirectories){throw 'Recursive scope did not survive the desktop restart'}
        $script:scopeStep='overview'
        Click-Control 'Overview'
        $script:scopeStep='child'
        Emit-Photo 'reopened-nested' -Child
        Await-Post 'reopened-nested'
        $script:scopeStep='settled'
        Wait-Settled 5
        $script:scopeStep='quit'
        Quit-Checked
        @{editorPid=$proc.Id;watcherPid=$reopened.Id;visibleToggle=$checked;normalQuit=$true} | ConvertTo-Json -Compress
        return
    }
    $phase='initial'
    $script:scopeStep='add'
    Click-Control 'Add watched folder' 'Button'
    $script:scopeStep='toggle'
    $initial=Read-Toggle
    $expected=if($env:IFW_TEST_DEFAULT -eq 'old'){'On'}else{'Off'}
    if($initial -cne $expected){throw "New folder recursion was $initial, expected $expected"}
    $script:scopeStep='path'
    Click-Control 'Local folder' 'Edit'
    Add-Type -AssemblyName System.Windows.Forms
    [Windows.Forms.Clipboard]::SetText($folder)
    [NativeEditor]::Paste($proc.Id)
    # This trial isolates recursion in a library-only source. Clear any folder-based album suggestion.
    $script:scopeStep='album'
    Click-Control 'Immich album' 'Edit'
    [NativeEditor]::Replace($proc.Id,'')
    $script:scopeStep='save'
    Invoke-FooterButton 'Save and apply'
    $running=Applied-Worker 0
    $held+=@($running)
    $script:scopeStep='source'
    $first=Read-Source
    if([bool]$first.includeSubdirectories -ne ($initial -ceq 'On')){throw 'The checkbox and saved source scope differ'}
    $script:scopeStep='root'
    Emit-Photo 'initial-nested' -Child
    Emit-Photo 'initial-root'
    Await-Post 'initial-root'
    $script:scopeStep='fence'
    Emit-Photo 'initial-fence'
    Await-Post 'initial-fence'
    if($initial -ceq 'On'){Await-Post 'initial-nested'}
    $script:scopeStep='settled'
    Wait-Settled $(if($initial -ceq 'On'){3}else{2})
    $script:scopeStep='stop'
    Click-Control 'Stop watching' 'Button'
    if(-not $running.WaitForExit(12000)){throw 'Initial watcher failed to drain'}
    $null=Find-Control 'Watching stopped'
    $before=@([IO.Directory]::GetFiles($receipts) | ForEach-Object {[IO.Path]::GetFileName($_)})
    if($env:IFW_TEST_DEFAULT -eq 'fixed'){
        $phase='recursive'
        $script:scopeStep='select'
        Click-Control 'Folders'
        Click-Control $folder
        $script:scopeStep='toggle'
        if((Read-Toggle) -cne 'Off'){throw 'Saved shallow scope was not reopened in the editor'}
        Click-Control 'Include subfolders' 'CheckBox'
        if((Read-Toggle) -cne 'On'){throw 'Editor did not enable recursion'}
        $script:scopeStep='save'
        Invoke-FooterButton 'Save and apply'
        $enabled=Applied-Worker 3
        $script:scopeStep='source'
        $second=Read-Source
        if(-not $second.includeSubdirectories){throw 'Explicitly selected recursive scope did not persist'}
        if($enabled.Id -eq $running.Id){throw 'Missing new watcher after enabling recursion'}
        $held+=@($enabled)
        $script:scopeStep='child'
        Emit-Photo 'recursive-nested' -Child
        Await-Post 'recursive-nested'
        $script:scopeStep='settled'
        Wait-Settled 4
    }
    $script:scopeStep='quit'
    Quit-Checked
    @{initialToggle=$initial;initialSavedScope=$first.includeSubdirectories;initialPosts=$before;
      editorPid=$proc.Id;watcherPids=@($held | ForEach-Object {$_.Id});normalQuit=$true} | ConvertTo-Json -Compress
} catch {
    # Never relay the UIA text, command, profile or exception message to COM1.
    $line=$_.InvocationInfo.ScriptLineNumber
    $hr=$_.Exception.GetBaseException().HResult
    $hwnd=0
    $active=-1
    $foreground=-1
    $posts=-1
    try {
        $hwnd=$proc.MainWindowHandle.ToInt64()
        $active=[int][NativeEditor]::Active($proc.Id)
        $foreground=[int][NativeEditor]::Foreground($proc.Id,[IntPtr]$hwnd)
    } catch {}
    try {$posts=[IO.Directory]::GetFiles($receipts).Length} catch {}
    [Console]::Error.WriteLine(('IFW_SCOPE_V1 {0} {1} {2} {3:X8} {4} {5} {6} {7} {8}' -f
        $phase,$script:scopeStep,$line,$hr,$proc.Id,$hwnd,$active,$foreground,$posts))
    exit 1
} finally {
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    foreach($child in $held){$child.Dispose()}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    $identity.Dispose()
}

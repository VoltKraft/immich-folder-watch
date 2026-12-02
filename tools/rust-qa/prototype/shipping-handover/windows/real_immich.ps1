$gui=$env:IFW_EDITOR_EXE
$phase=$env:IFW_TRIAL_PHASE
$folder=Split-Path $env:IFW_TRIAL_PHOTO -Parent
$mode=$phase
Add-Type -AssemblyName System.Windows.Forms
function Edit-Field([string]$name,[string]$value){
    Click-Control $name 'Edit'
    [Windows.Forms.Clipboard]::SetText($value)
    [NativeEditor]::Paste($proc.Id)
}
try{
    if($phase -ceq 'upload'){
        Click-Control 'Add watched folder' 'Button'
        Edit-Field 'Local folder' $folder
        Click-Control 'Immich album' 'Edit'
        Click-Control 'Connection'
        Edit-Field 'Immich API URL' $env:IFW_TRIAL_URL
        Type-Key $env:IFW_TRIAL_KEY
        Click-Control 'Allow an unencrypted HTTP connection'
        Click-Control 'Save and apply' 'Button'
        $null=Wait-Label $proc @('Connection verified and configuration applied')
        Click-Control 'Overview'
        $start=Wait-Label $proc @('Start watching','Stop watching') -Exact
        if($start.Current.Name -ceq 'Start watching'){Click-Control 'Start watching' 'Button'}
    }
    $null=Find-Control 'Stop watching' 'Button'
    if($phase -ceq 'upload'){
        $null=Wait-Label $proc @('0 unchanged')
        [IO.File]::Copy($env:IFW_TRIAL_SAMPLE,$env:IFW_TRIAL_PHOTO,$false)
        $line=Wait-Label $proc @('1 uploaded')
    }else{
        $line=Wait-Label $proc @('1 unchanged')
        if(-not $line.Current.Name.Contains('0 uploaded')){throw 'The reopened desktop uploaded the original again'}
    }
    $text=$line.Current.Name
    $watch=@(Watcher $proc)
    if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){throw 'Missing the private watcher'}
    $watchId=$watch[0].ProcessId
    Click-Control 'Quit' 'Button'
    $exit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($exit -ne 0){throw "Desktop failed to quit in $phase"}
    @{editorPid=$proc.Id;workerPid=$watchId;overview=$text;exit=$exit} | ConvertTo-Json -Compress
}finally{
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    $identity.Dispose()
}

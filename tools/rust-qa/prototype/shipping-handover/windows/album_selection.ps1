# The Python observer supplies the common editor/launch controls and an isolated profile.
if($env:IFW_FIRST_FUNCTIONS_ONLY -ne '1'){throw 'Only the private shared UI control functions may be loaded'}
. ([scriptblock]::Create([IO.File]::ReadAllText($env:IFW_FIRST_CONTROLS,[Text.Encoding]::UTF8)))
$labels.folders=@('Folders')
$phase=$env:IFW_TRIAL_PHASE
$area=$env:IFW_SELECTION_AREA
$folder=Split-Path $env:IFW_TRIAL_PHOTO -Parent
$workers=@{}
$workerStarts=@{}
$workerHandles=[Collections.Generic.List[Diagnostics.Process]]::new()
$editorStart=$identity.StartTime.ToUniversalTime().ToString('o')
$summaries=@{}

function Observe-Selection([string]$stage) {
    $end=(Get-Date).AddSeconds(30)
    do {
        $active=@(Watcher $proc)
        if($active.Count -eq 1 -and $active[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){
            $child=Get-Process -Id $active[0].ProcessId -ErrorAction SilentlyContinue
            if($child){
                $accepted=$false
                try{
                    $null=$child.Handle
                    $started=$child.StartTime.ToUniversalTime().ToString('o')
                    if(-not $child.HasExited -and $child.Path -ieq $active[0].ExecutablePath -and
                      ($stage -ne 'applied' -or $child.Id -ne $workers.initial -or $started -ne $workerStarts.initial)){
                        $workers[$stage]=$child.Id
                        $workerStarts[$stage]=$started
                        $workerHandles.Add($child)
                        $accepted=$true
                    }
                }catch [System.InvalidOperationException]{}finally{if(-not $accepted){$child.Dispose()}}
                if($accepted){break}
            }
        }
        Start-Sleep -Milliseconds 100
    }until((Get-Date) -ge $end)
    if(-not $workers.ContainsKey($stage)){throw "No new private watcher at $stage"}
    if($stage -eq 'applied' -and -not $workerHandles[0].WaitForExit(16000)){throw 'The previous watcher still runs'}
    if($stage -eq 'restart'){
        $summary="0 uploaded  $([char]183)  0 downloaded  $([char]183)  1 unchanged  $([char]183)  0 pending  $([char]183)  0 failed"
        $summaries[$stage]=Wait-Label $proc @($summary) -Exact -Text
    }
    [IO.File]::WriteAllText((Join-Path $area ($stage+'.request')),'ready')
    $end=(Get-Date).AddSeconds(120)
    do {
        if(Test-Path -LiteralPath (Join-Path $area 'abort')){throw 'The private observer refused this checkpoint'}
        if(Test-Path -LiteralPath (Join-Path $area ($stage+'.ack'))){return}
        Start-Sleep -Milliseconds 100
    }until((Get-Date) -ge $end)
    throw "No private checkpoint confirmation at $stage"
}

try {
    $null=Wait-Label $proc $labels.overview -Exact
    $window=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $pattern=$null
    if($window.TryGetCurrentPattern([Windows.Automation.WindowPattern]::Pattern,[ref]$pattern) -and $pattern.Current.CanMaximize){
        $pattern.SetWindowVisualState([Windows.Automation.WindowVisualState]::Maximized)
    }
    $null=(New-Object -ComObject WScript.Shell).AppActivate($proc.Id)
    if($phase -eq 'change'){
        Observe-Selection 'initial'
        Use-Control 'folders'
        Click-Label $proc @($folder)
        if(-not (Field-Shows (Get-Control 'path' 'Edit') $folder) -or
           -not (Field-Shows (Get-Control 'album' 'Edit') 'Original album')){throw 'The original mirror was not selected'}
        Set-Field 'album' 'Second album'
        $null=Wait-Label $proc @('Unsaved changes') -Exact
        Use-Control 'connection'
        Use-Control 'apply'
        $null=Wait-Label $proc $labels.applied -Exact
        Use-Control 'overview'
        Observe-Selection 'applied'
    }else{
        Observe-Selection 'restart'
        Use-Control 'folders'
        Click-Label $proc @($folder)
        if(-not (Field-Shows (Get-Control 'path' 'Edit') $folder) -or
           -not (Field-Shows (Get-Control 'album' 'Edit') 'Second album')){throw 'Restart opened a different mirror'}
    }
    Use-Control 'quit'
    $exit=[NativeEditor]::ExitCode($heldProcess,16000)
    if($exit -ne 0){throw "The ordinary editor Quit returned $exit"}
    foreach($child in $workerHandles){if(-not $child.WaitForExit(16000)){throw 'A private watcher still runs after Quit'}}
    @{editorPid=$proc.Id;editorStart=$editorStart;workers=$workers;workerStarts=$workerStarts;
      overview=$summaries;actions=$actions.ToArray();exit=$exit} | ConvertTo-Json -Depth 6 -Compress
}finally{
    foreach($child in $workerHandles){$child.Dispose()}
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    $identity.Dispose()
}

. ([scriptblock]::Create([IO.File]::ReadAllText($env:IFW_FIRST_CONTROLS,[Text.Encoding]::UTF8)))
$mode="HTTPS video ($phase)"
$proc=Start-Editor
$identity=Get-Process -Id $proc.Id
$handle=$identity.Handle
$child=$null
$active=$null
try{
    $null=Wait-Label $proc $labels.overview -Exact
    $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $pattern=$null
    if($root.TryGetCurrentPattern([Windows.Automation.WindowPattern]::Pattern,[ref]$pattern) -and $pattern.Current.CanMaximize){
        $pattern.SetWindowVisualState([Windows.Automation.WindowVisualState]::Maximized)
    }
    $null=(New-Object -ComObject WScript.Shell).AppActivate($proc.Id)
    if($phase -eq 'upload'){
        Use-Control 'add'
        Set-Field 'path' $folder
        $query=[Windows.Automation.PropertyCondition]::new(
            [Windows.Automation.AutomationElement]::ControlTypeProperty,[Windows.Automation.ControlType]::ComboBox)
        $combo=@($root.FindAll([Windows.Automation.TreeScope]::Descendants,$query) |
            Where-Object {$_.Current.IsEnabled -and -not $_.Current.IsOffscreen})
        if($combo.Count -ne 1){throw 'Expected one source mode control'}
        $shell=New-Object -ComObject WScript.Shell
        $until=(Get-Date).AddSeconds(6)
        while(-not [NativeEditor]::Active($proc.Id) -and (Get-Date) -lt $until){
            $null=$shell.AppActivate($proc.Id)
            try{$combo[0].SetFocus()}catch [System.InvalidOperationException]{}
            Start-Sleep -Milliseconds 100
        }
        $rect=$combo[0].Current.BoundingRectangle
        [NativeEditor]::Click($proc.Id,[int]($rect.Left+$rect.Width/2),[int]($rect.Top+$rect.Height/2))
        $option=Wait-Label $proc @('Alle Dateien hochladen','Upload all files') -Exact
        $chosen=$option.Current.Name
        $option.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern).Toggle()
        $actions.Add(@{label=$chosen;method='UIA Toggle'})
        Set-Field 'album' 'HTTPS Video'
    }
    Use-Control 'connection'
    Confirm-HttpOff
    if($phase -eq 'upload'){
        Set-Field 'url' $env:IFW_TRIAL_URL
        Set-Field 'key' $env:IFW_TRIAL_KEY
        Use-Control 'apply'
        $null=Wait-LabelText $proc $labels.applied
    }
    if(-not (Field-Shows (Get-Control 'url' 'Edit') $env:IFW_TRIAL_URL)){throw 'Missing the saved HTTPS origin'}
    Confirm-HttpOff
    Use-Control 'overview'
    if($phase -eq 'upload'){
        $current=Wait-LabelText $proc ($labels.start+$labels.stop) -Exact
        if($labels.start -ccontains $current){Use-Control 'start'}
    }
    $null=Get-Control 'stop' 'Button'
    if($phase -eq 'upload'){
        $baseline=Wait-LabelText $proc @('0 uploaded  ·  0 downloaded  ·  0 unchanged')
        if(-not $baseline.Contains('0 pending') -or -not $baseline.Contains('0 failed')){throw 'The empty inbox has pending work'}
        [IO.File]::Move($env:IFW_STAGED_VIDEO,$env:IFW_TRIAL_PHOTO)
        $until=(Get-Date).AddSeconds(30)
        while(-not [IO.File]::Exists((Join-Path $env:IFW_TLS_WORK 'prefix-received'))){
            if((Get-Date) -gt $until){throw 'The HTTPS listener did not receive the video upload prefix'}
            Start-Sleep -Milliseconds 80
        }
        $name=[IO.Path]::GetFileName($env:IFW_TRIAL_PHOTO)
        $heading=Wait-LabelText $proc @('Wird hochgeladen','Uploading') -Exact
        $filename=Wait-LabelText $proc @($name) -Exact
        $progress=Wait-LabelText $proc @('(0 von 1)','(0 of 1)') -Exact
        $active=@{filename=$filename;operation=$heading;progress=$progress}
        [IO.File]::WriteAllText((Join-Path $env:IFW_TLS_WORK 'video-visible'),'')
        $until=(Get-Date).AddSeconds(135)
        while(-not [IO.File]::Exists((Join-Path $env:IFW_TLS_WORK 'upload-accepted'))){
            if((Get-Date) -gt $until){throw 'Immich did not accept the streamed video'}
            Start-Sleep -Milliseconds 150
        }
        $overview=Wait-LabelText $proc @('1 uploaded  ·  0 downloaded')
    }else{
        $overview=Wait-LabelText $proc @('0 uploaded  ·  0 downloaded  ·  1 unchanged')
    }
    if(-not $overview.Contains('0 pending') -or -not $overview.Contains('0 failed')){throw "Unexpected scan: $overview"}
    $clock=Wait-LabelText $proc @('Letzte erfolgreiche Synchronisierung:','Last successful sync:')
    $children=@(Watcher $proc)
    if($children.Count -ne 1 -or -not $children[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){throw 'Missing the video watcher'}
    $child=Get-Process -Id $children[0].ProcessId
    $null=$child.Handle
    Use-Control 'quit'
    $exit=[NativeEditor]::ExitCode($handle,16000)
    if($exit -ne 0 -or -not $child.WaitForExit(16000)){throw 'Ordinary editor Quit failed'}
    @{editorPid=$proc.Id;workerPid=$child.Id;exit=$exit;overview=$overview;clock=$clock;active=$active;
      httpOff=$true;actions=$actions.ToArray();uiCulture=[Globalization.CultureInfo]::CurrentUICulture.Name} |
        ConvertTo-Json -Depth 5 -Compress
}finally{
    if($child){$child.Dispose()}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(10000)}
    $identity.Dispose()
}

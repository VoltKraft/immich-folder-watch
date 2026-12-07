$gui=$env:IFW_EDITOR_EXE
$profile=$env:IFW_EDITOR_PROFILE
$mode=$env:IFW_LOG_PHASE
$app=Start-Editor $profile
$watcher=$null

function Read-Target {
    $combo=Scroll-To 'Log target' 'ComboBox'
    $pattern=$null
    if($combo.TryGetCurrentPattern([Windows.Automation.ValuePattern]::Pattern,[ref]$pattern)){
        return $pattern.Current.Value
    }
    Use-SettingsControl $combo 'Expand'
    $option=Wait-Label $app @('Windows Event Log') -Exact
    $state=$null
    if($option.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$state)){
        $selected=$state.Current.ToggleState -eq [Windows.Automation.ToggleState]::On
    }elseif($option.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern,[ref]$state)){
        $selected=$state.Current.IsSelected
    }else{throw 'The native log target offers no readable selection'}
    if(-not $selected){throw 'Windows Event Log is available but not selected'}
    $name=$option.Current.Name
    Use-SettingsControl (Scroll-To 'Log target' 'ComboBox') 'Collapse'
    return $name
}

try {
    $null=$app.Handle
    $null=Wait-Label $app @('Overview') -Exact
    $window=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
    $pattern=$null
    if($window.TryGetCurrentPattern([Windows.Automation.WindowPattern]::Pattern,[ref]$pattern) -and $pattern.Current.CanMaximize){
        $pattern.SetWindowVisualState([Windows.Automation.WindowVisualState]::Maximized)
    }
    $null=Wait-Label $app @('Stop watching') -Exact
    $process=@(Watcher $app)
    if($process.Count -ne 1 -or -not $process[0].CommandLine.Contains($profile)){throw 'Missing the profile watcher'}
    $watcher=Get-Process -Id $process[0].ProcessId -ErrorAction Stop
    $null=$watcher.Handle
    $result=@{phase=$mode;editorPid=$app.Id;watcherPid=$watcher.Id;sessionId=$app.SessionId;
              observationUser=[Environment]::UserName.ToLowerInvariant()}
    if($mode -ceq 'first'){
        $end=(Get-Date).AddSeconds(65)
        do{
            $found=@(Get-ChildItem -LiteralPath $env:IFW_EXTERNAL_LOG -Filter '*.log' -ErrorAction SilentlyContinue |
                     Select-String -Pattern ('Upload succeeded for .*'+[regex]::Escape($env:IFW_PHOTO_NAME)) -ErrorAction SilentlyContinue)
            if($found.Count){break}
            Start-Sleep -Milliseconds 160
        }until((Get-Date) -ge $end)
        if(-not $found.Count){throw 'The running editor did not log its first original in the foreign target directory'}
    }else{
        $result.scan=Wait-LabelText $app @('1 unchanged')
        if(-not $result.scan.Contains('0 uploaded')){throw 'Reopening transferred a previously mapped original'}
        Use-SettingsControl (Wait-Label $app @('Settings') -Exact) 'Select'
        $result.selectedTarget=Read-Target
        if($result.selectedTarget -cne 'Windows Event Log'){throw "Unexpected visible log target: $($result.selectedTarget)"}
        if($mode -ceq 'edit'){
            Use-SettingsControl (Scroll-To 'Transfer order' 'ComboBox') 'Expand'
            Use-SettingsControl (Wait-Label $app @('Oldest first') -Exact) 'Select'
            $null=Wait-Label $app @('Unsaved changes') -Exact
            $config=Join-Path $profile 'active\config.yaml'
            $result.beforeApplySha256=(Get-FileHash -LiteralPath $config -Algorithm SHA256).Hash.ToLowerInvariant()
            if($result.beforeApplySha256 -cne $env:IFW_ORIGINAL_YAML_SHA256){throw 'The open draft changed the original YAML before Save'}
            Use-SettingsControl (Wait-Label $app @('Save and apply') -Exact) 'Invoke'
            $null=Wait-Label $app @('Connection verified and configuration applied') -Exact
        }else{
            Use-SettingsControl (Wait-Label $app @('Overview') -Exact) 'Select'
            Use-SettingsControl (Wait-Label $app @('Open logs') -Exact) 'Invoke'
            $result.openedViewer=Wait-LabelText $app @('Session log') -Exact
            $result.visibleFallback=Wait-LabelText $app @('System log unavailable. Saved in this profile.')
            Use-SettingsControl (Wait-Label $app @('Close log') -Exact) 'Invoke'
        }
    }
    Quit-Editor $app
    $result.editorExit=$app.ExitCode
    $result.watcherExit=$watcher.WaitForExit(12000)
    if(-not $result.watcherExit){throw 'The original watcher survived a normal Quit'}
    $result | ConvertTo-Json -Compress
}finally{
    if($watcher){$watcher.Dispose()}
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit()}
    $app.Dispose()
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}

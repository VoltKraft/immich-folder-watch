$gui=$env:IFW_FIRST_EDITOR
$mode='first profile after space became available'
$app=Start-Editor $env:IFW_FIRST_PROFILE
$held=$app.Handle
try {
    $null=Wait-Label $app @('Overview',([char]0x00dc+'bersicht')) -Exact
    $launch=Get-CimInstance Win32_Process -Filter ('ProcessId = '+$app.Id)
    $explicit=$launch.CommandLine -match '\s--profile(?:\s|$)'
    if($launch.ExecutablePath -ine $gui -or $explicit -ne [bool]$env:IFW_FIRST_PROFILE){throw 'Unexpected profile selection on launch'}
    # Explorer may regain the foreground between the two launches.
    # Address only this editor's visible control, without sending global input.
    $target=Wait-Label $app @('Folders','Ordner') -Exact
    $pattern=$null
    if($target.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$pattern)){
        if($pattern.Current.ToggleState -ne [Windows.Automation.ToggleState]::On){$pattern.Toggle()}
        $action='Toggle'
    }elseif($target.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$pattern)){
        $pattern.Invoke()
        $action='Invoke'
    }else{throw 'Missing UI Automation action for Folders'}
    $folders=Wait-LabelText $app @('No folders configured','Keine Ordner eingerichtet') -Exact
    $profilePath=if($explicit){$env:IFW_FIRST_PROFILE}else{Join-Path $env:LOCALAPPDATA 'immich-folder-watch-prototype'}
    $access=@{}
    foreach($item in @($profilePath,(Join-Path $profilePath 'prototype-v1'))){
        $acl=Get-Acl -LiteralPath $item
        $access[$item]=@{sddl=$acl.Sddl;protected=$acl.AreAccessRulesProtected}
    }
    $app.Refresh()
    $window=$app.MainWindowHandle.ToInt64()
    $quit=Wait-Label $app @('Quit','Beenden') -Exact
    $quit.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
    $exit=[NativeEditor]::ExitCode($held,15000)
    if($exit -ne 0){throw "First-profile editor returned $exit"}
    @{editorPid=$app.Id;window=$window;folders=$folders;foldersAction=$action;exit=$exit;explicitProfile=$explicit;access=$access} |
        ConvertTo-Json -Depth 4 -Compress
} finally {
    if(-not $app.HasExited){$app.Kill();$null=$app.WaitForExit(15000)}
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    [NativeEditor]::Restore($cursor)
}

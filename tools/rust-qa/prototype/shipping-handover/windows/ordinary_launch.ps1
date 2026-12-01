$ErrorActionPreference='Stop'
$gui=$env:IFW_LAUNCH_GUI
$mode=$env:IFW_LAUNCH_CASE
$profile=$env:IFW_LAUNCH_PROFILE
function Check-StartupLink([Diagnostics.Process]$app){
    $folder=[Environment]::GetFolderPath('Startup')
    $pattern='Immich Folder Watch Prototype *.lnk'
    $existing=@(Get-ChildItem -LiteralPath $folder -Filter $pattern | ForEach-Object {$_.FullName})
    Click-Label $app @('Einstellungen','Settings')
    $labels=@('Bei Anmeldung im Hintergrund starten','Start in background at login')
    Click-Label $app $labels
    $end=(Get-Date).AddSeconds(10)
    do {
        $new=@(Get-ChildItem -LiteralPath $folder -Filter $pattern | Where-Object {$_.FullName -notin $existing})
        if($new.Count -ne 1){Start-Sleep -Milliseconds 120}
    } until($new.Count -eq 1 -or (Get-Date) -ge $end)
    if($new.Count -ne 1){throw 'Imported-profile startup shortcut was not created'}
    $entry=$new[0]
    $shell=New-Object -ComObject WScript.Shell
    $actual=$shell.CreateShortcut($entry.FullName)
    $expected='--autostart --profile "'+$profile+'" --expect-profile '+$env:IFW_LAUNCH_SELECTION
    if($actual.TargetPath -ine $gui -or $actual.Arguments -cne $expected -or
       $actual.Description -cne 'Immich Folder Watch Rust prototype autostart'){throw 'Incorrect imported-profile startup command'}
    $observed=@{name=$entry.Name;target=$actual.TargetPath;arguments=$actual.Arguments}
    Click-Label $app $labels
    $end=(Get-Date).AddSeconds(8)
    while([IO.File]::Exists($entry.FullName) -and (Get-Date) -lt $end){Start-Sleep -Milliseconds 100}
    if([IO.File]::Exists($entry.FullName)){throw 'Disabling startup kept the registered shortcut'}
    return $observed
}
function Secondary([string]$path){
    $next=Start-Editor $path
    try{
        if(-not $next.WaitForExit(11000) -or $next.ExitCode -ne 0){throw 'Secondary launch opened another primary'}
        return $next.Id
    }finally{
        if(-not $next.HasExited){$next.Kill();$next.WaitForExit()}
        $next.Dispose()
    }
}
$app=Start-Editor ''
try{
    $result=@{pid=$app.Id;case=$mode;explicit=$false}
    $launch=Get-CimInstance Win32_Process -Filter ('ProcessId = '+$app.Id)
    if($launch.ExecutablePath -ine $gui -or $launch.CommandLine -match '\s--profile(?:\s|$)'){
        throw 'Unexpected desktop launch arguments'
    }
    $result.command=$launch.CommandLine
    if($mode -in 'missing','damaged'){
        $heading=Wait-Label $app @($env:IFW_ERROR_EN,$env:IFW_ERROR_DE)
        $retry=Wait-Label $app @('Try again','Erneut versuchen')
        $result.heading=$heading.Current.Name
        $result.retry=$retry.Current.Name
        if(@(Watcher $app).Count -ne 0){throw 'Error screen has a running watcher'}
        $result.errorHwnd=$app.MainWindowHandle.ToInt64()
        if($mode -eq 'missing'){
            $separate=Start-Editor $env:IFW_LAUNCH_STANDALONE
            try{
                $opened=Wait-Label $separate @('Profile opened',('Profil ge'+[char]0x00f6+'ffnet'))
                $result.separateWindow=@{pid=$separate.Id;hwnd=$separate.MainWindowHandle.ToInt64();opened=$opened.Current.Name}
                Quit-Editor $separate
                $result.separateWindow.exit=$separate.ExitCode
            }finally{
                if(-not $separate.HasExited){$separate.Kill();$separate.WaitForExit()}
                $separate.Dispose()
            }
            $login=Start-Process -PassThru -FilePath $gui -ArgumentList $env:IFW_LAUNCH_LOGIN
            try{
                $loginError=Wait-Label $login @($env:IFW_ERROR_EN,$env:IFW_ERROR_DE)
                if(@(Watcher $login).Count -ne 0){throw 'A broken login target started a watcher'}
                $result.login=@{pid=$login.Id;hwnd=$login.MainWindowHandle.ToInt64();heading=$loginError.Current.Name}
                Quit-Editor $login
                $result.login.exit=$login.ExitCode
            }finally{
                if(-not $login.HasExited){$login.Kill();$login.WaitForExit()}
                $login.Dispose()
            }
            $null=Wait-Label $app @($env:IFW_ERROR_EN,$env:IFW_ERROR_DE)
        }else{
            $old=$env:IFW_LAUNCH_ORIGINAL
            $receipt=$env:IFW_LAUNCH_RECEIPT
            if([IO.File]::ReadAllText($receipt) -cne '{}' -or -not [IO.File]::Exists($old)){throw 'Invalid synthetic repair fixture'}
            [IO.File]::Delete($receipt)
            [IO.File]::Move($old,$receipt)
            $retry.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
            $restored=Wait-Label $app @($env:IFW_LAUNCH_CLOCK)
            $result.clockAfterRetry=$restored.Current.Name
            $null=Wait-Label $app @('1 unchanged')
            $watchers=@(Watcher $app)
            if($watchers.Count -ne 1 -or $watchers[0].CommandLine.IndexOf(('"'+$profile+'"'),[StringComparison]::OrdinalIgnoreCase) -lt 0){throw 'Retry did not start the original profile watcher'}
            $result.watcherAfterRetry=$watchers[0].ProcessId
        }
    }elseif($mode -ne 'healthy'){
        $open=Wait-Label $app @('Profile opened',('Profil ge'+[char]0x00f6+'ffnet'))
        $result.normalControl=$open.Current.Name
    }else{
        $stamp=Wait-Label $app @($env:IFW_LAUNCH_CLOCK)
        $summary=Wait-Label $app @('1 unchanged')
        if(-not $summary.Current.Name.Contains('0 uploaded')){throw 'The first scan did not skip the WPF original'}
        $result.clockText=$stamp.Current.Name
        $result.scanText=$summary.Current.Name
        $watchers=@(Watcher $app)
        if($watchers.Count -ne 1 -or $watchers[0].CommandLine.IndexOf(('"'+$profile+'"'),[StringComparison]::OrdinalIgnoreCase) -lt 0){throw 'Incorrect active watch profile'}
        $result.watcher=$watchers[0].ProcessId
        $result.workerCommand=$watchers[0].CommandLine
        $original=$app.MainWindowHandle
        $result.secondOrdinary=Secondary ''
        $result.secondExplicit=Secondary $profile
        $app.Refresh()
        $later=@(Watcher $app)
        if($app.MainWindowHandle -ne $original -or $later.Count -ne 1 -or $later[0].ProcessId -ne $result.watcher){throw 'Reopening displaced the original window or worker'}
        $again=Wait-Label $app @($env:IFW_LAUNCH_CLOCK)
        if($again.Current.Name -cne $result.clockText){throw 'The original account clock disappeared after reopen'}
        $result.startupShortcut=Check-StartupLink $app
    }
    $result.hwnd=$app.MainWindowHandle.ToInt64()
    $result.title=$app.MainWindowTitle
    Quit-Editor $app
    $result.exit=$app.ExitCode
    $result | ConvertTo-Json -Compress
}finally{
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit()}
    $app.Dispose()
}

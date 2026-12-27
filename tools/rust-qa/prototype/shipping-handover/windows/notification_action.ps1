$app=Start-Process -PassThru -FilePath $gui -ArgumentList @('--profile',('"'+$env:IFW_NOTICE_PROFILE+'"')) -RedirectStandardError $stderr
$identity=Get-Process -Id $app.Id -ErrorAction Stop
$held=$identity.Handle
try {
    $null=Wait-Label $app @('0 failed')
    $hwnd=$app.MainWindowHandle
    $watch=@(Watcher $app);if($watch.Count -ne 1){throw 'Expected one active watcher'}
    if(-not $old){
        Select-Page 'Connection'
        if((Draft-Http) -cne 'On'){throw 'Expected the active loopback profile to permit HTTP'}
        Click-Label $app @('Allow an unencrypted HTTP connection')
        $null=Wait-Label $app @('Unsaved changes') -Exact
        if((Draft-Http) -cne 'Off'){throw 'The draft checkbox did not change'}
    }
    Select-Page 'Settings'
    $before=Wait-Label $app @('Start in background at login') -Exact
    if(-not $app.CloseMainWindow()){throw 'Could not hide the connected editor'}
    $end=(Get-Date).AddSeconds(6)
    while([ProductTray]::IsWindowVisible($hwnd) -and (Get-Date) -lt $end){Start-Sleep -Milliseconds 100}
    if(-not [ProductTray]::IsWindow($hwnd) -or [ProductTray]::IsWindowVisible($hwnd)){throw 'Editor window was not retained while hidden'}
    [IO.File]::WriteAllText((Join-Path $dir 'hidden'),'ready')
    $gate=Join-Path $dir 'ready';$end=(Get-Date).AddSeconds(65)
    while(-not (Test-Path -LiteralPath $gate) -and (Get-Date) -lt $end){Start-Sleep -Milliseconds 120}
    if(-not (Test-Path -LiteralPath $gate)){throw 'Notification preferences were not verified before the failure'}
    $state=0;$hr=[NativeEditor]::SHQueryUserNotificationState([ref]$state)
    $end=(Get-Date).AddSeconds(38);$history=@{notificationState=@($hr,$state)};$popup=$null;$firstShown=$null;$shot=$false;$center=$false;$centerShot=$false
    do{
        $owners=@(Get-Process explorer,ShellExperienceHost,ShellHost -ErrorAction SilentlyContinue | Where-Object SessionId -eq $app.SessionId | Select-Object -ExpandProperty Id)
        $surfaces=[NoticeSurface]::Visible([int[]]$owners)
        $shown=Select-String -LiteralPath $stderr -SimpleMatch 'Explorer notification: shown' -Quiet -ErrorAction SilentlyContinue
        if($shown -and $null -eq $firstShown){$firstShown=Get-Date;Snapshot (Join-Path $dir 'shell.jpg')}
        if($shown -and -not $shot -and ((Get-Date)-$firstShown).TotalMilliseconds -gt 600){
            Snapshot (Join-Path $dir 'shell.jpg');$shot=$true
        }
        foreach($r in $surfaces){$history["$($r.Pid):$($r.Handle)"]=@($r.Class,$r.Title,$r.Left,$r.Top,$r.Right,$r.Bottom)}
        $popup=Find-Popup $surfaces
        if($popup){Snapshot (Join-Path $dir 'shell.jpg');break}
        if($firstShown -and -not $center -and ((Get-Date)-$firstShown).TotalSeconds -gt 12){
            [NoticeSurface]::OpenNotificationCenter();$center=$true;$history['openedNotificationCenter']=$true
        }
        if($center -and -not $centerShot -and ((Get-Date)-$firstShown).TotalSeconds -gt 14){
            Snapshot (Join-Path $dir 'center.jpg');$centerShot=$true
        }
        Start-Sleep -Milliseconds 60
    } while((Get-Date) -lt $end)
    $history | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 (Join-Path $dir 'shell.json')
    if([ProductTray]::IsWindowVisible($hwnd)){throw 'The editor opened without an activation'}
    if($popup){
        [ProductTray]::Click($popup.point,$popup.pid,$false)
        $after=if($old){'Settings'}else{'Overview'}
        $history['clicked']=@($popup.message,$popup.class,$popup.pid,$popup.hwnd,$popup.point.X,$popup.point.Y)
        $history | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 (Join-Path $dir 'shell.json')
    }else{
        if(-not $shown){throw 'Explorer did not confirm delivery'}
        if($center){[NoticeSurface]::OpenNotificationCenter();Start-Sleep -Milliseconds 350}
        $secondary=Start-Editor $env:IFW_NOTICE_PROFILE
        if(-not $secondary.WaitForExit(12000) -or $secondary.ExitCode -ne 0){throw 'Ordinary editor relaunch failed'}
        $after='Settings'
    }
    $app.Refresh()
    $err=$null
    if($after -eq 'Settings'){
        $null=Wait-Label $app @('Start in background at login') -Exact
    }else{
        $null=Wait-Label $app @('Sync error') -Exact
        $err=(Wait-Label $app @($env:IFW_NOTICE_MEDIA+': ')).Current.Name
        if($err -notmatch '503'){throw 'Overview did not contain the refused file and HTTP status'}
    }
    $app.Refresh();$running=@(Watcher $app)
    if($app.MainWindowHandle -ne $hwnd -or $running.Count -ne 1 -or $running[0].ProcessId -ne $watch[0].ProcessId){
        throw 'Shell activation changed editor or watcher identity'
    }
    [IO.File]::WriteAllText((Join-Path $dir 'release'),'recover')
    if($after -eq 'Overview'){
        $null=Wait-Label $app @('0 failed')
        $null=Wait-Label $app @('1 unchanged')
    }else{
        $end=(Get-Date).AddSeconds(25)
        while(-not (Test-Path -LiteralPath $env:IFW_NOTICE_MEDIA) -and (Get-Date) -lt $end){Start-Sleep -Milliseconds 120}
        if(-not (Test-Path -LiteralPath $env:IFW_NOTICE_MEDIA)){throw 'Original did not recover while Settings was visible'}
    }
    if(-not $old){
        $null=Wait-Label $app @('Unsaved changes') -Exact
        Focus-ReopenedEditor
        Select-Page 'Connection'
        if((Draft-Http) -cne 'Off'){throw 'The notification displaced the unsaved draft'}
    }
    $quit=Wait-Label $app @('Quit') -Exact
    $quit.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
    if(-not $old){
        $discard=Wait-Label $app @('Discard and quit') -Exact
        $discard.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
    }
    $exit=[NativeEditor]::ExitCode($held,15000)
    if($exit -ne 0){throw "Native Quit returned $exit"}
    $result=@{editorPid=$app.Id;editorHwnd=$hwnd.ToInt64();watcherPid=$watch[0].ProcessId;uiAfterActivation=$after;
      wasHidden=$true;activatedByShellClick=[bool]$popup;error=$err;notificationCenterOpened=$center;nativeShown=$shown;recovered=$true;exit=$exit}
    if(-not $old){$result.savedHttp='On';$result.draftHttpBefore='Off';$result.draftHttpAfter='Off'}
    if($popup){
        $result.message=$popup.message;$result.shellPid=$popup.pid;$result.shellHwnd=$popup.hwnd
        $result.shellClass=$popup.class;$result.surface=$popup.surface;$result.click=@($popup.point.X,$popup.point.Y)
    }
    $result | ConvertTo-Json -Compress
} finally {
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit(8000)|Out-Null}
    $identity.Dispose()
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}

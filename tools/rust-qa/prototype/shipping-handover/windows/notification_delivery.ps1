$mode='Windows notification delivery'
$title='Desktop notification could not be sent'
$help='Check your desktop notification settings. You can read the latest status in Overview.'
$refused='Explorer did not accept a desktop notification.'
$events=Join-Path $dir 'events'
function Record([string]$message){Add-Content -Encoding UTF8 -LiteralPath $events -Value ((Get-Date).ToUniversalTime().ToString('o')+' '+$message)}
function Visible([string]$text){
    $app.Refresh()
    $window=[Windows.Automation.AutomationElement]::FromHandle($hwnd)
    $q=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$text)
    foreach($n in $window.FindAll([Windows.Automation.TreeScope]::Descendants,$q)){
        if(-not $n.Current.IsOffscreen -and $n.Current.ProcessId -eq $app.Id){return $true}
    }
    return $false
}
function Signal([string]$name){[IO.File]::WriteAllText((Join-Path $dir $name),'ready')}
function Wait-File([string]$name,[int]$seconds){
    $deadline=(Get-Date).AddSeconds($seconds)
    while(-not (Test-Path -LiteralPath $name) -and (Get-Date) -lt $deadline){Start-Sleep -Milliseconds 80}
    if(-not (Test-Path -LiteralPath $name)){throw "File was not observed: $name"}
}
function Shell-Process{
    $bar=[ProductTray]::FindWindow('Shell_TrayWnd',$null)
    if($bar -eq [IntPtr]::Zero){return}
    $p=Get-Process -Id ([ProductTray]::Pid($bar)) -ErrorAction SilentlyContinue
    if($p -and $p.SessionId -eq $app.SessionId -and $p.Path -ieq "$env:SystemRoot\explorer.exe"){return $p}
}
function Wait-RestoredShell{
    $end=(Get-Date).AddSeconds(9)
    do{
        $candidate=Shell-Process
        if($candidate -and $candidate.Id -ne $oldShellPid){return $candidate}
        Start-Sleep -Milliseconds 200
    }until((Get-Date) -ge $end)
    $same=@(Get-Process explorer -ErrorAction SilentlyContinue | Where-Object SessionId -eq $app.SessionId)
    if($same.Count -eq 0){$null=Start-Process -FilePath "$env:SystemRoot\explorer.exe"}
    $end=(Get-Date).AddSeconds(18)
    do{
        $candidate=Shell-Process
        if($candidate -and $candidate.Id -ne $oldShellPid){return $candidate}
        Start-Sleep -Milliseconds 200
    }until((Get-Date) -ge $end)
    throw 'The regular Explorer taskbar did not return in the disposable console'
}
function Wait-Accepted([string]$expect,[string]$file,[int]$before){
    $end=(Get-Date).AddSeconds(24)
    do{
        $owners=@(Get-Process explorer,ShellExperienceHost,ShellHost -ErrorAction SilentlyContinue|Where-Object SessionId -eq $app.SessionId|Select-Object -ExpandProperty Id)
        $popup=Find-Popup ([NoticeSurface]::Visible([int[]]$owners))
        $count=@(Select-String -LiteralPath $file -SimpleMatch 'Explorer notification: shown').Count
        if($popup -and $count -gt $before){return $popup}
        Start-Sleep -Milliseconds 80
    }until((Get-Date) -ge $end)
    throw "The restored shell did not display the expected notification: $expect"
}
function Quit-Clean {
    (Wait-Label $app @('Quit') -Exact).GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
    $code=[NativeEditor]::ExitCode($held,15000)
    if($code -ne 0){throw "Native Quit returned $code"}
    return $code
}
function Draft-Log {
    $q=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ControlTypeProperty,[Windows.Automation.ControlType]::Edit)
    $r=[Windows.Automation.AutomationElement]::FromHandle($hwnd)
    foreach($n in $r.FindAll([Windows.Automation.TreeScope]::Descendants,$q)){
        if(-not $n.Current.IsOffscreen -and $n.Current.Name -ceq 'Log directory'){return $n}
    }
    throw 'Missing Log directory edit'
}
$me=[Security.Principal.WindowsIdentity]::GetCurrent()
if($env:COMPUTERNAME -ine 'IFW-QA25' -or $me.Name -ine 'IFW-QA25\ifw-test' -or $env:SESSIONNAME -ine 'Console'){
    throw 'Requires the disposable standard-user console'
}
$app=Start-Process -PassThru -FilePath $gui -ArgumentList @('--profile',('"'+$env:IFW_NOTICE_PROFILE+'"')) -RedirectStandardError $stderr
$identity=Get-Process -Id $app.Id -ErrorAction Stop;$held=$identity.Handle
$oldShellPid=0;$newShell=$null;$stopped=$false;$settings=$null
try {
    $null=Wait-Label $app @('0 failed')
    $hwnd=$app.MainWindowHandle
    Focus-ReopenedEditor
    $watch=@(Watcher $app)
    if($watch.Count -ne 1){throw 'Expected one active watcher'}
    $watchId=$watch[0].ProcessId
    Select-Page 'Settings'
    $null=Wait-Label $app @('Log directory') -Exact
    $draft=Draft-Log
    $rect=$draft.Current.BoundingRectangle
    [NativeEditor]::Click($app.Id,[int]($rect.Left+$rect.Width/2),[int]($rect.Top+$rect.Height/2))
    [NativeEditor]::Replace($app.Id,'staged')
    $null=Wait-Label $app @('Unsaved changes') -Exact
    if((Draft-Log).GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).Current.Value -cne 'staged'){throw 'Draft log directory did not change'}
    Select-Page 'Connection'
    $null=Wait-Label $app @('Connection check passed')
    if((Visible $title) -or (Visible $help)){throw 'Delivery guidance preceded the attempted notification'}
    $oldShell=Shell-Process
    if(-not $oldShell){throw 'Expected the original Explorer taskbar'}
    $oldShellPid=$oldShell.Id
    $win=Get-CimInstance Win32_Process -Filter ('ProcessId = '+$oldShellPid)
    $owner=Invoke-CimMethod -InputObject $win -MethodName GetOwner
    if($owner.ReturnValue -ne 0 -or ($owner.Domain+'\'+$owner.User) -ine $me.Name){throw 'Expected the dedicated shell account'}
    Signal 'begin-check'
    Click-Label $app @('Check edited connection')
    Wait-File (Join-Path $dir 'waiting-for-shell') 14
    Record "Permission check waiting; Explorer PID $oldShellPid watcher $watchId"
    $oldShell.Kill();$stopped=$true
    if(-not $oldShell.WaitForExit(5000)){throw 'Original shell did not exit'}
    Signal 'return-denial'
    $end=(Get-Date).AddSeconds(8);$known=$false
    do{
        $known=Select-String -LiteralPath $stderr -SimpleMatch $refused -Quiet -ErrorAction SilentlyContinue
        if($known){break}
        Start-Sleep -Milliseconds 70
    }until((Get-Date) -ge $end)
    Record "Known native rejection: $([bool]$known)"
    $newShell=Wait-RestoredShell
    Record "Replacement Explorer PID $($newShell.Id)"
    $null=Wait-Label $app @('Connection check failed')
    Focus-ReopenedEditor
    if(-not $known){throw 'No negative NIF_INFO return was observed; the registration may already have been lost'}
    Select-Page 'Overview'
    $diagnosis=@{}
    if($old){
        if((Visible $title) -or (Visible $help)){throw 'Previous package unexpectedly displayed delivery help'}
    }else{
        $diagnosis.title=(Wait-Label $app @($title) -Exact).Current.Name
        $diagnosis.guidance=(Wait-Label $app @($help) -Exact).Current.Name
        $diagnosis.mediaStatus=(Wait-Label $app @('Inactive') -Exact).Current.Name
        if(Visible 'Sync error'){throw 'The desktop delivery failure changed media status'}
        Snapshot (Join-Path $dir 'delivery-guidance.jpg')
    }
    Signal 'publish-photo'
    Wait-File $env:IFW_NOTICE_MEDIA 35
    $null=Wait-Label $app @('1 unchanged')
    if((@(Watcher $app))[0].ProcessId -ne $watchId){throw 'The shell interruption replaced the running watcher'}
    Record 'Independent download completed and was reconciled in the original watcher'
    Select-Page 'Settings'
    $null=Wait-Label $app @('Unsaved changes') -Exact
    $savedDraft=(Draft-Log).GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).Current.Value
    if($savedDraft -cne 'staged'){throw 'Shell interruption displaced the unsaved draft'}
    $firstPid=$app.Id;$firstHwnd=$hwnd.ToInt64();$nextPid=0;$accepted=$false
    if($old){
        (Wait-Label $app @('Quit') -Exact).GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
        (Wait-Label $app @('Discard and quit') -Exact).GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
        $exit=[NativeEditor]::ExitCode($held,15000)
    }else{
        if(-not (Visible $title)){throw 'The healthy file transfer cleared the delivery problem'}
        $settingsScript=[ScriptBlock]::Create([IO.File]::ReadAllText($env:IFW_NOTICE_OS_SETTINGS))
        $settings=(& $settingsScript | ConvertFrom-Json)
        Focus-ReopenedEditor
        Select-Page 'Overview'
        Click-Label $app @('Stop watching')
        $null=Wait-Label $app @('Watching stopped') -Exact
        Select-Page 'Settings'
        $draft=Draft-Log;$rect=$draft.Current.BoundingRectangle
        [NativeEditor]::Click($app.Id,[int]($rect.Left+$rect.Width/2),[int]($rect.Top+$rect.Height/2))
        [NativeEditor]::Replace($app.Id,'logs')
        Click-Label $app @('Save changes')
        $end=(Get-Date).AddSeconds(10)
        while((Visible 'Unsaved changes') -and (Get-Date) -lt $end){Start-Sleep -Milliseconds 100}
        if(Visible 'Unsaved changes'){throw 'Restored logging settings did not save'}
        Select-Page 'Overview'
        $null=Wait-Label $app @($title) -Exact
        $count=@(Select-String -LiteralPath $stderr -SimpleMatch 'Explorer notification: shown').Count
        Click-Label $app @('Scan once')
        $popup=Wait-Accepted 'Your requested scan has finished.' $stderr $count
        Snapshot (Join-Path $dir 'accepted-notification.jpg')
        $diagnosis.acceptedBody=$popup.message;$diagnosis.shellPid=$popup.pid;$diagnosis.shellClass=$popup.class
        [ProductTray]::Click($popup.point,$popup.pid,$false)
        $null=Wait-Label $app @('1 unchanged')
        if((Visible $title) -or (Visible $help)){throw 'The accepted delivery did not clear the editor warning'}
        $accepted=$true
        Record ('Accepted in the original editor: '+$popup.message)
        $exit=Quit-Clean
        $identity.Dispose()
        $nextFile=Join-Path $dir 'stderr-second'
        $app=Start-Process -PassThru -FilePath $gui -ArgumentList @('--profile',('"'+$env:IFW_NOTICE_PROFILE+'"')) -RedirectStandardError $nextFile
        $identity=Get-Process -Id $app.Id -ErrorAction Stop;$held=$identity.Handle
        $null=Wait-Label $app @('1 unchanged')
        $hwnd=$app.MainWindowHandle;$nextPid=$app.Id
        if($nextPid -eq $firstPid -or (Visible $title) -or (Visible $help)){throw 'The cold restart did not open healthy'}
        Focus-ReopenedEditor
        Select-Page 'Connection'
        $null=Wait-Label $app @('Connection check passed')
        Signal 'check-again'
        $count=@(Select-String -LiteralPath $nextFile -SimpleMatch 'Explorer notification: shown').Count
        (Wait-Label $app @('Check saved connection') -Exact).GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
        $next=Wait-Accepted $env:IFW_NOTICE_EXPECT $nextFile $count
        Snapshot (Join-Path $dir 'restored-warning.jpg')
        $diagnosis.nextBody=$next.message;$diagnosis.nextShellPid=$next.pid
        $null=Wait-Label $app @('Connection check failed')
        if((Visible $title) -or (Visible $help)){throw 'The accepted permission warning created another delivery error'}
        Record ('Accepted in the restarted editor: '+$next.message)
        $exit=Quit-Clean
    }
    if($exit -ne 0){throw "Native Quit returned $exit"}
    @{editorPid=$firstPid;hwnd=$firstHwnd;reopenedEditor=$nextPid;watcher=$watchId;watcherPreserved=$true;oldExplorer=$oldShellPid;restoredExplorer=$newShell.Id;
      knownShellRefusal=[bool]$known;deliveryBanner=(-not $old);diagnosis=$diagnosis;visibleAcceptedWarning=$accepted;draft=$savedDraft;quitExit=$exit} | ConvertTo-Json -Compress
}finally{
    if($settings){
        $env:IFW_NOTICE_RESTORE=$settings.before|ConvertTo-Json -Compress
        $restored=(& $settingsScript|ConvertFrom-Json)
        if($restored.after.master -cne $settings.before.master -or $restored.after.dnd -cne $settings.before.dnd){throw 'Notification preferences were not restored'}
    }
    if($stopped -and -not $newShell){$null=Wait-RestoredShell}
    $identity.Dispose()
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit(8000)|Out-Null}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}

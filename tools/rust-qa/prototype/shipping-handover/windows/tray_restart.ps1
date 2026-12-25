$area=$env:IFW_RESTART_AREA
$before=[ProductTray]::SetThreadDpiAwarenessContext([IntPtr](-4))
if($before -eq [IntPtr]::Zero){throw 'Cannot observe the console in physical pixels'}
$savedPoint=[ProductTray+Pt]::new()
if(-not [ProductTray]::GetCursorPos([ref]$savedPoint)){throw 'Cannot save cursor position'}
function Find-Child([string]$verb) {
    $worker=Join-Path (Split-Path $env:IFW_EDITOR_EXE) 'immich-folder-watch-worker.exe'
    $expression='\s"?'+$verb+'"?(?:\s|$)'
    $rows=@(Get-CimInstance Win32_Process -Filter ('ParentProcessId='+$proc.Id) | Where-Object {
        $_.ExecutablePath -ieq $worker -and $_.CommandLine.Contains($env:IFW_EDITOR_PROFILE) -and $_.CommandLine -match $expression})
    if($rows.Count -gt 1){throw "Multiple $verb workers on the selected profile"}
    if($rows.Count -eq 1){return (Get-Process -Id $rows[0].ProcessId -ErrorAction SilentlyContinue)}
}
function Wait-Marker([string]$name) {
    $null=Until {[IO.File]::Exists((Join-Path $area $name))} $name 25
}
function Release-Marker([string]$name) {
    [IO.File]::WriteAllText((Join-Path $area $name),'')
}
function Press([string]$name) {
    $node=Find-Control $name
    $invoke=$null
    if($node.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$invoke)){
        $invoke.Invoke()
    }else{
        $null=(New-Object -ComObject WScript.Shell).AppActivate($proc.Id)
        Click-Control $name
    }
}
function Assert-Retained([IntPtr]$handle) {
    if($proc.HasExited -or -not [ProductTray]::IsWindow($handle) -or [ProductTray]::Pid($handle) -ne $proc.Id){
        throw 'Lost the original product process or window'
    }
    if($old.HasExited -or $checker.HasExited -or (Find-Child 'watch').Id -ne $old.Id -or (Find-Child 'check').Id -ne $checker.Id){
        throw 'The original watcher or saved check changed across minimized Close'
    }
}
function Read-FocusedDraft([IntPtr]$handle,[string]$stage) {
    try {
        $null=Until {[NativeEditor]::Foreground($proc.Id,$handle)} 'the original foreground HWND'
    } catch {
        $front=[TrayClose]::GetForegroundWindow()
        $owner=if($front -eq [IntPtr]::Zero){0}else{[ProductTray]::Pid($front)}
        $proc.Refresh()
        $visible=[ProductTray]::IsWindowVisible($handle)
        $iconic=[TrayClose]::IsIconic($handle)
        $main=$proc.MainWindowHandle
        $alive=-not $proc.HasExited
        $isReceiver=$owner -eq $proc.Id -and [ProductTray]::Class($front) -ceq 'ImmichFolderWatch.Prototype.Tray'
        $frontVisible=[ProductTray]::IsWindowVisible($front)
        $frontIconic=[TrayClose]::IsIconic($front)
        throw "Foreground failure at $stage. Expected $handle PID $($proc.Id) main $main alive $alive visible $visible iconic $iconic. Actual $front PID $owner receiver $isReceiver visible $frontVisible iconic $frontIconic Explorer $explorer"
    }
    $field=Find-Control 'Immich album' 'Edit'
    $null=Until {$field.Current.HasKeyboardFocus} 'keyboard focus on the album field'
    $value=$field.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).Current.Value
    if($proc.MainWindowHandle -ne $handle -or -not [NativeEditor]::Foreground($proc.Id,$handle) -or
       -not $field.Current.HasKeyboardFocus -or $value -cne 'edited'){
        throw 'Lost the original album draft or keyboard focus'
    }
    $null=Find-Control 'Unsaved changes'
    return $value
}
function Test-MinimizedClose {
    $handle=$proc.MainWindowHandle
    Assert-Retained $handle
    $original=Read-FocusedDraft $handle 'before-minimize'
    if([TrayClose]::IsIconic($handle) -or -not [TrayClose]::ShowWindowAsync($handle,6)){
        throw 'Could not minimize the visible editor'
    }
    $null=Until {[TrayClose]::IsIconic($handle) -and [ProductTray]::IsWindowVisible($handle)} 'visible minimized HWND'
    # Give the native SIZE_MINIMIZED event a chance to reach the event loop.
    Start-Sleep -Milliseconds 350
    Assert-Retained $handle
    if(-not [TrayClose]::IsIconic($handle) -or -not [ProductTray]::IsWindowVisible($handle) -or
       -not [TrayClose]::PostMessageW($handle,0x0010,[IntPtr]::Zero,[IntPtr]::Zero)){
        throw 'Could not post WM_CLOSE to the minimized product window'
    }
    $null=Until {
        if($proc.HasExited -or -not [ProductTray]::IsWindow($handle)){throw 'Closing while minimized exited the editor'}
        -not [ProductTray]::IsWindowVisible($handle)
    } 'original minimized window hidden in the tray'
    Assert-Retained $handle
    Copy-Item (Join-Path $area 'photo-input') (Join-Path $area 'photos\sample.jpg')
    Wait-Marker 'upload-entered'
    Assert-Retained $handle
    if([ProductTray]::IsWindowVisible($handle)){throw 'Upload reopened the hidden editor'}
    $hiddenWatcher=(Find-Child 'watch').Id
    Select-Tray 1
    $null=Until {[ProductTray]::IsWindowVisible($handle) -and -not [TrayClose]::IsIconic($handle)} 'restored original HWND'
    # Do not activate the window or focus the field from the observer.
    $restored=Read-FocusedDraft $handle 'after-tray-open'
    Assert-Retained $handle
    return @{hwnd=$handle.ToInt64();reopenedHwnd=$proc.MainWindowHandle.ToInt64();pid=[ProductTray]::Pid($handle);
        minimizedAtClose=$true;message='WM_CLOSE';hiddenDuringUpload=$true;menuLabel='Open GUI';
        restored=$true;foreground=$true;keyboardFocus=$true;draftBefore=$original;draftAfter=$restored;
        hiddenWatcher=$hiddenWatcher;reopenedWatcher=(Find-Child 'watch').Id;checker=(Find-Child 'check').Id}
}
function Test-SecondaryOpen {
    $proc.Refresh()
    $handle=$proc.MainWindowHandle
    Assert-Retained $handle
    if([TrayClose]::IsIconic($handle) -or -not [ProductTray]::IsWindowVisible($handle) -or
       -not $proc.CloseMainWindow()){throw 'Could not close the ordinary visible editor'}
    $null=Until {-not [ProductTray]::IsWindowVisible($handle)} 'the hidden ordinary editor'
    Assert-Retained $handle
    $profileArgs=@('--profile',('"'+$env:IFW_EDITOR_PROFILE+'"'))
    $quiet=Start-Process -FilePath $env:IFW_EDITOR_EXE -ArgumentList ($profileArgs + '--background') -PassThru
    if(-not $quiet.WaitForExit(10000) -or $quiet.ExitCode -ne 0){throw 'Secondary background launch failed'}
    Start-Sleep -Milliseconds 400
    Assert-Retained $handle
    if([ProductTray]::IsWindowVisible($handle)){throw 'The background launch showed the editor'}
    $second=Start-Process -FilePath $env:IFW_EDITOR_EXE -ArgumentList $profileArgs -PassThru
    if(-not $second.WaitForExit(10000) -or $second.ExitCode -ne 0){throw 'Ordinary secondary launch failed'}
    $null=Until {[ProductTray]::IsWindowVisible($handle) -and -not [TrayClose]::IsIconic($handle)} 'the same visible editor'
    Assert-Retained $handle
    $proc.Refresh()
    if($proc.MainWindowHandle -ne $handle){throw 'Secondary activation changed the main window'}
    return @{hwnd=$handle.ToInt64();reopenedHwnd=$proc.MainWindowHandle.ToInt64();pid=[ProductTray]::Pid($handle);
        hiddenWatcher=$old.Id;checker=$checker.Id;quietPid=$quiet.Id;quietExit=$quiet.ExitCode;
        secondaryPid=$second.Id;secondaryExit=$second.ExitCode;hiddenAfterBackground=$true;restored=$true}
}
function Test-PendingQuit {
    if($old.HasExited -or $checker.HasExited){throw 'Missing the live watcher or pending check before Quit'}
    if($env:IFW_RESTART_PHASE -ceq 'menu-quit'){
        $activation=Test-SecondaryOpen
        Select-Tray 3
    }else{
        Press 'Quit'
    }
    if(-not $old.WaitForExit(20000) -or [NativeEditor]::ExitCode($watchHandle,0) -ne 0){
        throw 'Quit did not stop the original watcher normally'
    }
    # The watcher exit independently proves that the editor accepted Quit.
    # Keep the HTTP response blocked beyond that point before releasing it.
    if($proc.WaitForExit(750) -or $checker.HasExited -or (Find-Child 'check').Id -ne $checker.Id -or
       (Find-Child 'watch') -or (Test-Path -LiteralPath (Join-Path $area 'check-release'))){
        throw 'Quit did not retain the editor and original checker while awaiting the saved connection response'
    }
    Release-Marker 'check-release'
    if(-not $checker.WaitForExit(20000)){throw 'Connection check did not drain after release'}
    $checkExit=[NativeEditor]::ExitCode($checkHandle,0)
    $code=[NativeEditor]::ExitCode($heldProcess,15000)
    if($checkExit -ne 0 -or $code -ne 0){throw "Check or editor failed to drain ($checkExit, $code)"}
    $result=@{editorPid=$proc.Id;explorerPid=$explorer;sessionId=$session;watcher=$old.Id;checker=$checker.Id;
        watcherStoppedBeforeRelease=$true;watcherExit=0;editorWaiting=$true;checkerWaiting=$true;
        checkerExit=$checkExit;quitExit=$code}
    if($env:IFW_RESTART_PHASE -ceq 'menu-quit'){
        $result.secondaryOpen=$activation
        $result.menuLabel='Quit'
    }
    return $result
}
try {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class TrayClose {
    [DllImport("user32")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32")] public static extern bool IsIconic(IntPtr hwnd);
    [DllImport("user32")] public static extern bool ShowWindowAsync(IntPtr hwnd,int action);
    [DllImport("user32",ExactSpelling=true)] public static extern bool PostMessageW(IntPtr hwnd,uint message,IntPtr w,IntPtr l);
    [DllImport("kernel32")] public static extern uint WTSGetActiveConsoleSessionId();
}
'@
    $null=Find-Control 'Folders'
    $window=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $wp=$null
    if($window.TryGetCurrentPattern([Windows.Automation.WindowPattern]::Pattern,[ref]$wp) -and $wp.Current.CanMaximize){
        $wp.SetWindowVisualState([Windows.Automation.WindowVisualState]::Maximized)
    }
    $null=(New-Object -ComObject WScript.Shell).AppActivate($proc.Id)
    $bar=[ProductTray]::FindWindow('Shell_TrayWnd',$null)
    $explorer=[ProductTray]::Pid($bar)
    if(-not $explorer -or (Get-Process -Id $explorer).ProcessName -ine 'explorer'){throw 'Missing the native console shell'}
    $receiver=Until {$h=[ProductTray]::Owned($proc.Id,'ImmichFolderWatch.Prototype.Tray');if($h.ToInt64()){return $h}} 'product tray receiver'
    Wait-Marker 'check-entered'
    $old=Until {Find-Child 'watch'} 'initial saved watcher'
    $checker=Until {Find-Child 'check'} 'saved connection checker'
    $watchHandle=$old.Handle
    $checkHandle=$checker.Handle
    $session=$old.SessionId
    if($session -ne [TrayClose]::WTSGetActiveConsoleSessionId() -or $proc.SessionId -ne $session -or
       $checker.SessionId -ne $session -or (Get-Process -Id $explorer).SessionId -ne $session){
        throw 'Expected the console Explorer, product, watcher and check in one active session'
    }
    if($env:IFW_RESTART_PHASE -cin 'pending-quit','menu-quit'){
        Test-PendingQuit | ConvertTo-Json -Depth 4 -Compress
        return
    }
    Press 'Folders'
    Click-Control 'Immich album' 'Edit'
    [NativeEditor]::Replace($proc.Id,'edited')
    $null=Find-Control 'Unsaved changes'
    $minimized=Test-MinimizedClose
    Select-Tray 2
    Select-Tray 2
    $null=Find-Control 'Waiting for the current scan to finish'
    if($old.HasExited -or $checker.HasExited){throw 'A blocked operation ended before the two native Restart clicks'}
    Release-Marker 'upload-release'
    if(-not $old.WaitForExit(20000)){throw 'The original watcher ignored the native Restart'}
    $new=Until {$watch=Find-Child 'watch';if($watch -and $watch.Id -ne $old.Id){return $watch}} 'replacement during permission check' 18
    $null=$new.Handle
    if($checker.HasExited -or (Find-Child 'check').Id -ne $checker.Id){throw 'Restart waited until after the permission check'}
    $field=Find-Control 'Immich album' 'Edit'
    $draft=$field.GetCurrentPattern([Windows.Automation.ValuePattern]::Pattern).Current.Value
    if($draft -cne 'edited'){throw 'The restart changed the unsaved folder draft'}
    Copy-Item (Join-Path $area 'second-photo-input') (Join-Path $area 'photos\next.jpg')
    Wait-Marker 'second-assigned'
    Press 'Overview'
    Press 'Stop watching'
    if(-not $new.WaitForExit(20000)){throw 'Stop did not pause the replacement watcher'}
    Release-Marker 'check-release'
    if(-not $checker.WaitForExit(20000)){throw 'The original permission check did not finish'}
    $null=Find-Control 'Start watching'
    if(Find-Child 'watch'){throw 'The permission result restarted a paused watcher'}
    Press 'Quit'
    Press 'Discard and quit'
    $code=[NativeEditor]::ExitCode($heldProcess,15000)
    if($code -ne 0){throw "The original editor did not quit cleanly ($code)"}
    @{editorPid=$proc.Id;explorerPid=$explorer;sessionId=$session;initialWatcher=$old.Id;
      replacementWatcher=$new.Id;checker=$checker.Id;restartClicks=2;menuLabel='Restart';draft=$draft;
      minimizedClose=$minimized;savedCheckStillRunning=$true;pausedAfterCheck=$true;quitExit=$code} | ConvertTo-Json -Depth 4 -Compress
} finally {
    Release-Marker 'upload-release'
    Release-Marker 'check-release'
    if(-not $proc.HasExited){Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue}
    [ProductTray]::Restore($savedPoint)
    $null=[ProductTray]::SetThreadDpiAwarenessContext($before)
}

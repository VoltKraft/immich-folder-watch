$case=$env:IFW_PERMISSION_CASE
$phase=$env:IFW_PERMISSION_PHASE
$mode=$phase
$gui=$env:IFW_EDITOR_EXE
$fixed=$case -eq 'fixed'
$blocked=$phase -eq 'blocked'
$permission=$env:IFW_PERMISSION_NAME
$photo=$env:IFW_HAS_PHOTO -eq '1'
$cleanup='Permanently delete local files after verified upload'
$editorStart=$identity.StartTime.ToUniversalTime().ToString('o')
$editorSession=$identity.SessionId
$observerSession=[Diagnostics.Process]::GetCurrentProcess().SessionId
$sep=' '+[char]0xb7+' '
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class PermissionWindow {
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hwnd,int cmd);
    [DllImport("user32.dll")] public static extern bool SetForegroundWindow(IntPtr hwnd);
    [DllImport("user32.dll")] static extern void SwitchToThisWindow(IntPtr hwnd,bool altTab);
    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32.dll")] static extern IntPtr GetShellWindow();
    [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr hwnd,out uint pid);
    [DllImport("kernel32.dll")] static extern uint WTSGetActiveConsoleSessionId();
    static uint Owner(IntPtr hwnd) {
        uint pid;
        return GetWindowThreadProcessId(hwnd,out pid)==0 ? 0 : pid;
    }
    public static bool ConsoleTarget(IntPtr hwnd,uint pid,int session) {
        return session>0 && session==WTSGetActiveConsoleSessionId() && pid!=0 && Owner(hwnd)==pid;
    }
    public static string FocusOwner(IntPtr hwnd,uint pid,uint observer) {
        IntPtr active=GetForegroundWindow();
        if(active==IntPtr.Zero)return "none";
        uint owner=Owner(active);
        if(owner==0)return "unknown";
        if(owner==pid)return active==hwnd ? "editor" : "editor-other";
        if(owner==observer)return "observer";
        return owner==Owner(GetShellWindow()) ? "shell" : "other";
    }
    public static string RequestSwitch(IntPtr hwnd,uint pid,int session) {
        if(!ConsoleTarget(hwnd,pid,session))return "refused";
        // Request this exact HWND. No key sequence or input to the current foreground owner.
        try { SwitchToThisWindow(hwnd,false); return "requested"; }
        catch(EntryPointNotFoundException) { return "unavailable"; }
    }
}
'@
function Assert-Editor {
    $proc.Refresh()
    if($proc.HasExited -or $identity.HasExited -or $identity.Id -ne $proc.Id -or
       $editorWindow -eq [IntPtr]::Zero -or $proc.MainWindowHandle -ne $editorWindow){
        throw "The original editor window changed in $phase"
    }
    if($editorSession -ne $observerSession -or
       -not [PermissionWindow]::ConsoleTarget($editorWindow,$identity.Id,$editorSession)){
        throw "The original editor owner or active console changed in $phase"
    }
}
function Read-Target([string]$name,[string]$kind,[bool]$exact){
    $root=[Windows.Automation.AutomationElement]::FromHandle($editorWindow)
    if($root.Current.ProcessId -ne $proc.Id){throw 'Unexpected editor window owner'}
    if($kind -eq 'Wheel'){return @{Box=$root.Current.BoundingRectangle}}
    $match=$null
    foreach($node in $root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)){
        $s=$node.Current
        if($s.ProcessId -ne $proc.Id -or $s.IsOffscreen){continue}
        $type=$s.ControlType.ProgrammaticName
        if($kind -ne 'any' -and $type -ne "ControlType.$kind"){continue}
        $label=$s.Name
        if($kind -eq 'ComboBox'){
            if($match){throw 'Expected one visible folder mode control'}
        }elseif(-not $label -or -not $label.StartsWith($name) -or ($exact -and $label -cne $name)){continue}
        $match=@{Box=$s.BoundingRectangle;Label=$label;Type=$type;Enabled=$s.IsEnabled}
        if($kind -ne 'ComboBox'){break}
    }
    if($match.Enabled){return $match}
}
function Request-EditorFocus([string]$name){
    if($name -cnotin @('Folders','Connection')){return 'unavailable'}
    Assert-Editor
    try {
        $root=[Windows.Automation.AutomationElement]::FromHandle($editorWindow)
        $state=$root.Current
        if($state.ProcessId -ne $identity.Id -or $state.NativeWindowHandle -ne $editorWindow.ToInt64() -or
           $state.IsOffscreen -or -not $state.IsEnabled){return 'unavailable'}
        $match=$null
        foreach($node in $root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)){
            $s=$node.Current
            if($s.ProcessId -ne $identity.Id -or $s.IsOffscreen -or $s.Name -cne $name -or
               $s.ControlType.ProgrammaticName -cne 'ControlType.Button'){continue}
            if($match){return 'ambiguous'}
            $match=$node
        }
        if(-not $match){return 'missing'}
        $state=$match.Current
        if($state.ProcessId -ne $identity.Id -or $state.IsOffscreen -or -not $state.IsEnabled -or
           $state.Name -cne $name -or $state.ControlType.ProgrammaticName -cne 'ControlType.Button' -or
           -not $state.IsKeyboardFocusable){return 'changed'}
        Assert-Editor
        $null=$match.SetFocus()
        return 'requested'
    }catch [Windows.Automation.ElementNotAvailableException]{return 'stale'}
    catch [InvalidOperationException]{return 'refused'}
}
# Override the host helper for this observer so Type-Key uses the same guarded click.
function Click-Control([string]$name,[string]$kind='any',[switch]$Exact,[int]$delta=0){
    $timer=[Diagnostics.Stopwatch]::StartNew()
    $script:actionNumber++
    $activate='untried'
    $switchRequest='untried'
    $focusRequest='untried'
    $nextFocus=12
    $accepted=0
    $background=0
    $scroll=$kind -eq 'Wheel'
    if($scroll -ne ($delta -ne 0)){throw 'Invalid scroll request'}
    for($attempt=0;$attempt -lt 120 -and $timer.ElapsedMilliseconds -lt 18000;$attempt++){
        if($attempt){Start-Sleep -Milliseconds 150}
        Assert-Editor
        if(-not [NativeEditor]::Foreground($proc.Id,$editorWindow)){
            $reason='foreground'
            $background++
            if($background -ge 4 -and $activate -eq 'untried'){
                # After sign-in, request activation by the original process ID once.
                $activate=[string]$activation.AppActivate($identity.Id)
            }elseif($background -ge 8 -and $switchRequest -eq 'untried'){
                $switchRequest=[PermissionWindow]::RequestSwitch($editorWindow,$identity.Id,$editorSession)
            }elseif($script:actionNumber -eq 1 -and $background -ge $nextFocus -and $nextFocus -le 48){
                # Ask UI Automation to focus the intended control. Only the next
                # foreground check can admit an action, with a newly read target.
                $focusRequest=Request-EditorFocus $name
                $nextFocus*=2
            }else{
                if([PermissionWindow]::SetForegroundWindow($editorWindow)){$accepted++}
            }
            continue
        }
        $background=0
        try {
            $reason='control'
            $target=Read-Target $name $kind $Exact
            $box=$target.Box
            if(-not $box -or $box.Width -le 0 -or $box.Height -le 0){continue}
            if($scroll){
                $x=[int]($box.Left+$box.Width*.72)
                $y=[int]($box.Top+$box.Height*.65)
            }else{
                $x=[int]($box.Left+$box.Width*.5)
                $y=[int]($box.Top+$box.Height*.5)
            }
            $reason='pointer'
            if(-not [NativeEditor]::Aim($proc.Id,$editorWindow,$x,$y)){continue}
            if(-not $scroll){Start-Sleep -Milliseconds 180}
            $fresh=Read-Target $name $kind $Exact
            Assert-Editor
            if(-not $fresh -or $fresh.Label -cne $target.Label -or $fresh.Type -ne $target.Type -or
               -not $fresh.Box.Equals($box) -or $timer.ElapsedMilliseconds -ge 18000){continue}
            if([NativeEditor]::TryClickOrScroll($proc.Id,$editorWindow,$x,$y,$delta)){
                if(-not $scroll){Start-Sleep -Milliseconds 150}
                return
            }
        }catch [Windows.Automation.ElementNotAvailableException]{}
    }
    $owner=[PermissionWindow]::FocusOwner($editorWindow,$identity.Id,$PID)
    throw "No safe $kind target in $phase ($reason) action=$script:actionNumber owner=$owner background=$background accepted=$accepted activate=$activate switch=$switchRequest focus=$focusRequest"
}
function Wheel([int]$delta){
    Click-Control '' 'Wheel' -delta $delta
    Start-Sleep -Milliseconds 250
}
function Names {
    $r=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    foreach($n in $r.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)){
        try {
            $s=$n.Current
            if($s.ProcessId -eq $proc.Id -and -not $s.IsOffscreen -and $s.Name){
                if($s.Name.Contains($env:IFW_PRIVATE_REPLY_MARKER) -or $s.Name.Contains($env:IFW_PRIVATE_KEY_MARKER) -or
                   $s.Name.Contains($env:IFW_DELAYED_KEY) -or $s.Name.Contains($env:IFW_EDITOR_BAD)){
                    throw 'A private fixture value appeared in ordinary status'
                }
                $s.Name
            }
        }catch [Windows.Automation.ElementNotAvailableException]{}
    }
}
function Read-Report {
    Wheel 3000
    $expected=if($blocked){'Connection check failed'}elseif($fixed){'Connection check passed with warnings'}else{'Connection check passed'}
    if(-not $fixed){$expected+=$sep+'API key Passed'}
    $summary=(Wait-Label $proc @($expected) -Exact).Current.Name
    if($summary -cne $expected){throw 'The visible permission summary changed during observation'}
    $seen=[Collections.Generic.HashSet[string]]::new()
    $following=[Collections.Generic.HashSet[string]]::new()
    # The detail expander is below the connection fields on the retained x64 desktop.
    Wheel -3000
    $heading='Last permission check'
    $failed=$permission+$sep+'Failed'
    # Scrolling to the end can hide a refused row in the middle of an open list.
    if(-not (@(Names) -match '^[a-zA-Z.]+ \u00b7 (Passed|Failed)$')){
        Click-Control $heading
    }
    Wheel 3000
    for($i=0;$i -lt 12;$i++){
        $inRow=$false
        foreach($name in (Names)){
            $null=$seen.Add($name)
            if($name -ceq $failed){$inRow=$true}
            elseif($name -match '^[a-zA-Z.]+ \u00b7 (Passed|Failed)$'){$inRow=$false}
            elseif($inRow){$null=$following.Add($name)}
        }
        Wheel -240
    }
    if(-not $seen.Contains($failed)){throw "Missing the failed $permission row"}
    $passed=@($seen | Where-Object {$_ -match '^[a-zA-Z.]+ \u00b7 Passed$'})
    if($passed.Count -ne 9){throw "Expected nine passed permission rows, found $($passed.Count)"}
    $scope=if($blocked){'Required for these settings'}else{'Optional for these settings'}
    $reason=$env:IFW_OPERATION+' is not permitted for this API key.'
    $cause=$following.Contains($reason)
    if($following.Contains($scope) -ne $fixed -or $cause -ne $fixed){throw "Wrong scope or reason next to $permission"}
    if($fixed){
        $status=if($blocked){'Permissions (Failed)'}else{'Permissions (Warning)'}
        $impact=if($blocked){'A required permission is missing or could not be verified. These settings cannot be applied.'}
            else{'These settings can be applied. Some optional permissions are missing or could not be verified.'}
        if(-not $seen.Contains($status) -or -not $seen.Contains($impact)){throw 'Missing the overall permission status or its consequence for Apply'}
    }
    Wheel 3000
    $result=@{openedDetails=$true;ninePassed=$true;specificScopeAndCause=$fixed;summary=$summary;row=$failed}
    if($fixed){$result.scope=$scope;$result.reason=$reason;$result.permissionStatus=$status;$result.applyMeaning=$impact}
    return $result
}
function Choose-Mode([string]$name){
    Click-Control '' 'ComboBox'
    Click-Control $name -Exact
}
function Pick-Mirror {
    Choose-Mode 'Bidirectional sync'
    Click-Control 'Immich album' 'Edit'
    [NativeEditor]::Replace($proc.Id,'trial')
}
function Set-Required([bool]$required){
    if($permission -eq 'album.update'){
        if($required){Pick-Mirror}else{Choose-Mode 'Upload all files'}
    }else{
        Click-Control $cleanup 'CheckBox'
        $check=Find-Control $cleanup 'CheckBox'
        $toggle=$check.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern)
        if(($toggle.Current.ToggleState -eq [Windows.Automation.ToggleState]::On) -ne $required){
            throw 'The local removal checkbox did not change'
        }
    }
}
function Check-Late([switch]$KeyEdit) {
    $gate=$env:IFW_GATE_DIRECTORY
    $waiting='waiting'
    $resume='resume'
    if($KeyEdit){
        $waiting='inspection-started'
        $resume='release-inspection'
        Type-Key $env:IFW_DELAYED_KEY
    }else{
        [IO.File]::WriteAllText((Join-Path $gate 'arm'),'')
    }
    Click-Control 'Check edited connection' 'Button'
    try {
        $end=(Get-Date).AddSeconds(10)
        while(-not (Test-Path (Join-Path $gate $waiting))){
            if((Get-Date) -ge $end){throw 'The delayed check did not reach the private peer'}
            Start-Sleep -Milliseconds 100
        }
        $worker=Join-Path ([IO.Path]::GetDirectoryName($gui)) 'immich-folder-watch-worker.exe'
        $readers=@(Get-CimInstance Win32_Process -Filter ('ParentProcessId = '+$proc.Id) | Where-Object {
            $_.ExecutablePath -ieq $worker -and $_.CommandLine.Contains($env:IFW_EDITOR_PROFILE) -and
                $_.CommandLine -match '\s"?inspect-connection"?(?:\s|$)'
        })
        if($readers.Count -ne 1){throw 'Expected one active draft checker'}
        $held=Get-Process -Id $readers[0].ProcessId
        $null=$held.Handle
        if($KeyEdit){Type-Key $env:IFW_EDITOR_BAD}
        else{
            Click-Control 'Folders'
            Set-Required $false
            Click-Control 'Connection'
        }
        $null=Find-Control 'Permissions have not been checked for these settings'
        if($held.HasExited){throw 'Draft checker ended before the edit'}
    } finally {[IO.File]::WriteAllText((Join-Path $gate $resume),'')}
    if(-not $held.WaitForExit(15000)){throw 'The old draft checker continued after the private peer replied'}
    $held.Dispose()
    Start-Sleep -Milliseconds 350
    $null=Find-Control 'Permissions have not been checked for these settings'
    if(@(Names | Where-Object {$_.StartsWith($permission) -or $_.StartsWith('Connection check ')}).Count){
        throw 'A stale permission result appeared on the new draft'
    }
    if($KeyEdit){
        Click-Control 'Check edited connection' 'Button'
        $null=Find-Control 'Immich did not accept'
        Wheel 3000
        Type-Key ''
        $null=Find-Control 'Permissions have not been checked for these settings'
    }else{
        Click-Control 'Folders'
        Set-Required $true
        Click-Control 'Connection'
    }
}
try {
    $null=Find-Control 'Stop watching' 'Button'
    $activation=New-Object -ComObject WScript.Shell
    $editorWindow=$proc.MainWindowHandle
    Assert-Editor
    [NativeEditor]::PermissionTarget=$editorWindow
    $script:actionNumber=0
    $null=[PermissionWindow]::ShowWindow($editorWindow,3)
    if($phase -ceq 'changed-url'){
        Add-Type -AssemblyName System.Windows.Forms
        $config=Join-Path $env:IFW_EDITOR_PROFILE 'active\config.yaml'
        $gate=$env:IFW_GATE_DIRECTORY
        function Snapshot([switch]$Applied){
            $url=if($Applied){$env:IFW_NEW_URL}else{$env:IFW_SAVED_URL}
            $shown=Wait-LabelText $proc @($url) -Exact
            $null=Wait-Label $proc @('Watched folders: 1') -Exact
            if(-not $Applied -and $old){
                $null=Wait-Label $proc @('Monitoring uses the saved settings.') -Exact
                if($old.HasExited -or (Names) -ccontains $env:IFW_NEW_URL){throw 'Draft replaced the saved overview'}
            }
            $null=Find-Control 'Stop watching' 'Button'
            $w=@(Watcher $proc)
            if($w.Count -ne 1 -or -not $w[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){
                throw 'Expected one watcher on the private URL profile'
            }
            $child=Get-Process -Id $w[0].ProcessId
            $hash=(Get-FileHash -LiteralPath $config -Algorithm SHA256).Hash.ToLowerInvariant()
            return @{overviewUrl=$shown;configSha256=$hash;watcherPid=$child.Id;watcherStart=$child.StartTime.ToUniversalTime().ToString('o')}
        }
        $old=$null
        $first=Snapshot
        $old=Get-Process -Id $first.watcherPid
        $null=$old.Handle
        Click-Control 'Connection' -Exact
        Click-Control 'Check saved connection' 'Button'
        $null=Wait-Label $proc @('Connection check passed') -Exact
        Click-Control 'Immich API URL' 'Edit'
        [Windows.Forms.Clipboard]::SetText($env:IFW_NEW_URL)
        [NativeEditor]::Paste($proc.Id)
        $null=Find-Control 'Permissions have not been checked for these settings'
        Click-Control 'Check edited connection' 'Button'
        $reason=Wait-LabelText $proc @('Enter the API key for the new server URL on the Connection tab.') -Exact
        Click-Control 'Overview' -Exact
        $refused=Snapshot
        Click-Control 'Connection' -Exact
        Wheel 3000
        Type-Key $env:IFW_DELAYED_KEY
        [IO.File]::WriteAllText((Join-Path $gate 'explicit'),'')
        Click-Control 'Check edited connection' 'Button'
        $check=Wait-LabelText $proc @('Connection check passed') -Exact
        Click-Control 'Overview' -Exact
        $checked=Snapshot
        Click-Control 'Connection' -Exact
        if($old.HasExited -or (Get-FileHash -LiteralPath $config -Algorithm SHA256).Hash -ine $first.configSha256){
            throw 'The saved watcher or settings changed before Apply'
        }
        [IO.File]::WriteAllText((Join-Path $gate 'apply'),'')
        Click-Control 'Save and apply' 'Button'
        $status=Wait-LabelText $proc @('Connection verified and configuration applied') -Exact
        if(-not $old.WaitForExit(12000)){throw 'Apply kept the previous watcher'}
        Click-Control 'Overview' -Exact
        $applied=Snapshot -Applied
        $next=Get-Process -Id $applied.watcherPid
        $null=$next.Handle
        [IO.File]::Copy((Join-Path $gate 'probe.jpg'),(Join-Path $env:IFW_TEST_FOLDER 'probe.jpg'))
        $null=Wait-Label $proc @('1 uploaded')
        Click-Control 'Quit' 'Button'
        $exit=[NativeEditor]::ExitCode($heldProcess,12000)
        if(-not $next.WaitForExit(12000)){throw 'URL watcher survived Quit'}
        $next.Dispose()
        @{editorPid=$proc.Id;editorStart=$editorStart;sessionId=$editorSession;quitExit=$exit;
          before=$first;refused=$refused;checked=$checked;applied=$applied;
          refusal=$reason;check=$check;applyStatus=$status}|ConvertTo-Json -Compress
        return
    }
    if($photo){
        $expected=if($phase -eq 'optional'){'1 uploaded'}else{'1 unchanged'}
        $null=Wait-Label $proc @($expected) -Text
    }
    if($blocked -and $fixed){
        $watchers=@(Watcher $proc)
        if($watchers.Count -ne 1 -or -not $watchers[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){
            throw 'Expected exactly one original saved watcher'
        }
        $old=Get-Process -Id $watchers[0].ProcessId
        $null=$old.Handle
    }
    if($phase -ne 'reopened'){
        Click-Control 'Folders'
        Click-Control $env:IFW_TEST_FOLDER
        if($blocked){Set-Required $true}else{Click-Control 'Include subfolders' 'CheckBox'}
    }
    Click-Control 'Connection'
    $check=if($phase -eq 'reopened'){'Check saved connection'}else{'Check edited connection'}
    Click-Control $check 'Button'
    $report=Read-Report
    if($fixed -and $blocked){
        Check-Late
        $report.lateScopeIgnored=$true
        if($photo){
            Check-Late -KeyEdit
            $report.lateKeyIgnored=$true
        }
    }
    if($phase -ne 'reopened'){
        $config=Join-Path $env:IFW_EDITOR_PROFILE 'active\config.yaml'
        $before=(Get-FileHash -Algorithm SHA256 $config).Hash
        Click-Control 'Save and apply' 'Button'
        if($blocked){
            $null=Find-Control 'Immich did not accept'
            if($fixed){
                $null=Read-Report
                $watchers=@(Watcher $proc)
                if($watchers.Count -ne 1 -or $old.HasExited -or $watchers[0].ProcessId -ne $old.Id){throw 'A refused Apply replaced the saved watcher'}
                $report.keptWatcher=$true
                $report.watcherPid=$old.Id
                $report.watcherStart=$old.StartTime.ToUniversalTime().ToString('o')
            }
            if($before -cne (Get-FileHash -Algorithm SHA256 $config).Hash){throw 'Apply replaced the stored settings after a required refusal'}
        }else{
            $status=if($fixed){'Configuration applied with permission warnings'}else{'Connection verified and configuration applied'}
            $report.applyStatus=(Wait-Label $proc @($status) -Exact).Current.Name
            if($fixed){$null=Read-Report}
            if($before -ceq (Get-FileHash -Algorithm SHA256 $config).Hash){throw 'Optional Apply kept the obsolete settings'}
        }
    }
    Click-Control 'Quit' 'Button'
    if($blocked){Click-Control 'Discard and quit' 'Button'}
    $report.quitExit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($old -and -not $old.WaitForExit(12000)){throw 'The original watcher did not exit on Quit'}
    $report.editorPid=$proc.Id
    $report.editorStart=$editorStart
    $report.sessionId=$editorSession
    $report|ConvertTo-Json -Compress
}finally{
    if($old){$old.Dispose()}
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    $identity.Dispose()
}

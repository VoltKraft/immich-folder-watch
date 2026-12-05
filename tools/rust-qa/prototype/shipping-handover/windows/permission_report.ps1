$case=$env:IFW_PERMISSION_CASE
$phase=$env:IFW_PERMISSION_PHASE
$mode=$phase
$gui=$env:IFW_EDITOR_EXE
$fixed=$case -eq 'fixed'
$blocked=$phase -eq 'blocked'
$sep=' '+[char]0xb7+' '
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class PermissionWindow {
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr hwnd,int cmd);
    [DllImport("user32.dll")] static extern bool SetCursorPos(int x,int y);
    [DllImport("user32.dll")] static extern void mouse_event(uint flags,int x,int y,int data,UIntPtr extra);
    public static void Wheel(int x,int y,int delta) {
        SetCursorPos(x,y);
        mouse_event(0x800,0,0,delta,UIntPtr.Zero);
    }
}
'@
function Wheel([int]$delta){
    if(-not [NativeEditor]::Active($proc.Id)){throw 'Expected the test editor to own keyboard focus'}
    $r=([Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)).Current.BoundingRectangle
    [PermissionWindow]::Wheel([int]($r.Left+$r.Width*.72),[int]($r.Top+$r.Height*.65),$delta)
    Start-Sleep -Milliseconds 250
}
function Names {
    $r=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    foreach($n in $r.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)){
        try {
            $s=$n.Current
            if($s.ProcessId -eq $proc.Id -and -not $s.IsOffscreen -and $s.Name){
                if($s.Name.Contains($env:IFW_PRIVATE_REPLY_MARKER) -or $s.Name.Contains($env:IFW_PRIVATE_KEY_MARKER)){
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
    $failed='album.update'+$sep+'Failed'
    if(-not (@(Names) -contains $failed)){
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
    if(-not $seen.Contains($failed)){throw 'Missing the failed album.update row'}
    $passed=@($seen | Where-Object {$_ -match '^[a-zA-Z.]+ \u00b7 Passed$'})
    if($passed.Count -ne 9){throw "Expected nine passed permission rows, found $($passed.Count)"}
    $scope=if($blocked){'Required for these settings'}else{'Optional for these settings'}
    $reason='Update albums is not permitted for this API key.'
    $cause=$following.Contains($reason)
    if($following.Contains($scope) -ne $fixed -or $cause -ne $fixed){throw 'Wrong applicability or denial reason next to album.update'}
    if($fixed){
        $status=if($blocked){'Permissions (Failed)'}else{'Permissions (Warning)'}
        $impact=if($blocked){'A required permission is missing or could not be verified. These settings cannot be applied.'}
            else{'These settings can be applied. Some optional permissions are missing or could not be verified.'}
        if(-not $seen.Contains($status) -or -not $seen.Contains($impact)){throw 'Missing the overall permission status or its consequence for Apply'}
    }
    Wheel 3000
    $result=@{openedDetails=$true;ninePassed=$true;specificScopeAndCause=$fixed;summary=$summary}
    if($fixed){$result.scope=$scope;$result.reason=$reason;$result.permissionStatus=$status;$result.applyMeaning=$impact}
    return $result
}
function Choose-Mode([string]$name){
    $r=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $q=[Windows.Automation.PropertyCondition]::new(
        [Windows.Automation.AutomationElement]::ControlTypeProperty,[Windows.Automation.ControlType]::ComboBox)
    $combos=@($r.FindAll([Windows.Automation.TreeScope]::Descendants,$q) | Where-Object {-not $_.Current.IsOffscreen})
    if($combos.Count -ne 1){throw 'Expected the selected folder to expose one mode control'}
    $b=$combos[0].Current.BoundingRectangle
    [NativeEditor]::Click($proc.Id,[int]($b.Left+$b.Width/2),[int]($b.Top+$b.Height/2))
    Click-Label $proc @($name)
}
function Pick-Mirror {
    Choose-Mode 'Bidirectional sync'
    Click-Control 'Immich album' 'Edit'
    [NativeEditor]::Replace($proc.Id,'trial')
}
function Check-LateScope {
    $gate=$env:IFW_GATE_DIRECTORY
    [IO.File]::WriteAllText((Join-Path $gate 'arm'),'')
    Click-Control 'Check edited connection' 'Button'
    try {
        $end=(Get-Date).AddSeconds(10)
        while(-not (Test-Path (Join-Path $gate 'waiting'))){
            if((Get-Date) -ge $end){throw 'The last permission probe did not reach the private peer'}
            Start-Sleep -Milliseconds 100
        }
        $worker=Join-Path ([IO.Path]::GetDirectoryName($gui)) 'immich-folder-watch-worker.exe'
        $readers=@(Get-CimInstance Win32_Process -Filter ('ParentProcessId = '+$proc.Id) | Where-Object {
            $_.ExecutablePath -ieq $worker -and $_.CommandLine -match '\s"?inspect-connection"?(?:\s|$)'
        })
        if($readers.Count -ne 1){throw 'Expected one active draft checker'}
        $held=Get-Process -Id $readers[0].ProcessId
        $null=$held.Handle
        Click-Control 'Folders'
        Choose-Mode 'Upload all files'
        Click-Control 'Connection'
        $null=Find-Control 'Permissions have not been checked for these settings'
        if($held.HasExited){throw 'Draft checker ended before its original folder mode changed'}
    } finally {[IO.File]::WriteAllText((Join-Path $gate 'resume'),'')}
    if(-not $held.WaitForExit(15000)){throw 'The old draft checker continued after the private peer replied'}
    $held.Dispose()
    Start-Sleep -Milliseconds 350
    $null=Find-Control 'Permissions have not been checked for these settings'
    if(@(Names | Where-Object {$_.StartsWith('album.update') -or $_.StartsWith('Connection check failed')}).Count){
        throw 'A previous mirror refusal appeared on the new upload-only draft'
    }
    Click-Control 'Folders'
    Choose-Mode 'Bidirectional sync'
    Click-Control 'Connection'
}
try {
    $null=Find-Control 'Stop watching' 'Button'
    $null=[PermissionWindow]::ShowWindow($proc.MainWindowHandle,3)
    if($phase -ne 'reopened'){
        Click-Control 'Folders'
        Click-Control $env:IFW_TEST_FOLDER
        if($blocked){Pick-Mirror}else{Click-Control 'Include subfolders' 'CheckBox'}
    }
    Click-Control 'Connection'
    $check=if($phase -eq 'reopened'){'Check saved connection'}else{'Check edited connection'}
    Click-Control $check 'Button'
    $report=Read-Report
    if($fixed -and $blocked){
        $watchers=@(Watcher $proc)
        if($watchers.Count -ne 1){throw 'Expected exactly one original saved watcher'}
        $old=Get-Process -Id $watchers[0].ProcessId
        $null=$old.Handle
        Check-LateScope
        $report.lateScopeIgnored=$true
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
                $old.Dispose()
                $report.keptWatcher=$true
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
    $report.editorPid=$proc.Id
    $report|ConvertTo-Json -Compress
}finally{
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    $identity.Dispose()
}

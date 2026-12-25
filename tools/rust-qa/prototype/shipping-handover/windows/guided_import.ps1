$ErrorActionPreference='Stop'
$gui=$env:IFW_LAUNCH_GUI
$mode=$env:IFW_LAUNCH_CASE
$profile=$env:IFW_GUIDED_DEST
function Invoke-ImportButton([Diagnostics.Process]$app,[string[]]$names) {
    $target=Wait-Label $app $names -Exact
    if($target.Current.ControlType -ne [Windows.Automation.ControlType]::Button -or -not $target.Current.IsEnabled) {
        throw 'Expected an enabled import dialog button'
    }
    $target.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
}
function Check-Prompt([Diagnostics.Process]$app) {
    $heading=Wait-LabelText $app @($env:IFW_GUIDED_HEADING,'Import your .NET profile?')
    $from=Wait-LabelText $app @('Vorhandenes .NET-Profil','Existing .NET profile') -Exact
    $to=Wait-LabelText $app @($env:IFW_GUIDED_DEST_LABEL,'Rust profile destination') -Exact
    $source=Wait-LabelText $app @($env:IFW_GUIDED_SOURCE) -Exact
    $dest=Wait-LabelText $app @($profile) -Exact
    $confirm=Wait-LabelText $app @($env:IFW_GUIDED_CONFIRM,'Import profile') -Exact
    $continue=Wait-LabelText $app @($env:IFW_GUIDED_CONTINUE,'Continue without importing') -Exact
    $quit=Wait-LabelText $app @('Beenden','Quit') -Exact
    if(@(Watcher $app).Count -ne 0){throw 'An unconfirmed import prompt started a watcher'}
    Assert-Unclaimed
    return @{heading=$heading;sourceLabel=$from;destLabel=$to;
             source=$source;destination=$dest;
             confirm=$confirm;proceed=$continue;quit=$quit;hwnd=$app.MainWindowHandle.ToInt64()}
}
function Assert-Unclaimed{
    foreach($path in @($env:IFW_GUIDED_DEFAULT,$env:IFW_GUIDED_DEST,$env:IFW_GUIDED_REGISTRY)) {
        if(Test-Path -LiteralPath $path){throw 'Unconfirmed action created a standard profile, import, or registry'}
    }
}
function Read-Watcher([Diagnostics.Process]$app) {
    $found=@(Watcher $app)
    $profileArgument='\s--profile\s+"?'+[Regex]::Escape($profile)+'"?(?:\s|$)'
    if($found.Count -ne 1 -or $found[0].CommandLine -notmatch $profileArgument){throw 'Wrong monitoring worker after GUI handover'}
    return @{pid=$found[0].ProcessId;command=$found[0].CommandLine}
}
function Read-DonorAccess {
    $path=Join-Path $env:IFW_GUIDED_SOURCE 'config.yaml'
    $observed=@{}
    # Use the shipping loader's read and the save access mode. Never create,
    # truncate or write to the donor, even when the expected guard is absent.
    foreach($access in 'Read','Write'){
        try {
            if($access -eq 'Read'){$null=[IO.File]::ReadAllText($path)}
            else {[IO.File]::Open($path,[IO.FileMode]::Open,[IO.FileAccess]::Write,[IO.FileShare]::Read).Dispose()}
            $observed[$access]=0
        } catch {
            $observed[$access]=$_.Exception.GetBaseException().HResult -band 65535
        }
    }
    return $observed
}
function Open-MinimizedPrompt([Diagnostics.Process]$app) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class ImportPromptWindow {
    [DllImport("user32")] public static extern bool ShowWindowAsync(IntPtr hwnd,int command);
    [DllImport("user32")] public static extern bool IsIconic(IntPtr hwnd);
    [DllImport("user32")] public static extern bool IsWindowVisible(IntPtr hwnd);
    [DllImport("user32")] public static extern IntPtr GetForegroundWindow();
}
'@
    $hwnd=$app.MainWindowHandle
    if(-not [ImportPromptWindow]::IsWindowVisible($hwnd)){throw 'Missing visible import prompt'}
    $null=[ImportPromptWindow]::ShowWindowAsync($hwnd,6)
    $end=(Get-Date).AddSeconds(6)
    while(-not [ImportPromptWindow]::IsIconic($hwnd) -and (Get-Date) -lt $end){Start-Sleep -Milliseconds 80}
    $iconic=[ImportPromptWindow]::IsIconic($hwnd)
    if(-not $iconic){throw 'Windows did not minimize the existing import prompt'}
    Start-Sleep -Milliseconds 500
    $second=Start-Editor ''
    try {
        if(-not $second.WaitForExit(14000) -or $second.ExitCode -ne 0){throw 'Second ordinary launch failed to reuse the import dialog'}
        $end=(Get-Date).AddSeconds(9)
        while([ImportPromptWindow]::IsIconic($hwnd) -and (Get-Date) -lt $end){Start-Sleep -Milliseconds 80}
        $app.Refresh()
        if($app.HasExited -or $app.MainWindowHandle -ne $hwnd -or [ImportPromptWindow]::IsIconic($hwnd) -or
           -not [ImportPromptWindow]::IsWindowVisible($hwnd)){throw 'Second ordinary launch did not restore the original import HWND'}
        $heading=Wait-LabelText $app @($env:IFW_GUIDED_HEADING,'Import your .NET profile?') -Exact
        Assert-Unclaimed
        return @{hwnd=$hwnd.ToInt64();primaryPid=$app.Id;secondPid=$second.Id;secondExit=$second.ExitCode;
                 minimizedBefore=$iconic;minimizedAfter=[ImportPromptWindow]::IsIconic($hwnd);
                 foregroundAfter=([ImportPromptWindow]::GetForegroundWindow() -eq $hwnd);heading=$heading}
    } finally {
        if(-not $second.HasExited){$second.Kill();$second.WaitForExit()}
        $second.Dispose()
    }
}
$checkDonor=$env:IFW_GUIDED_CHECK_DONOR -eq '1' -and $mode -in 'confirm','reopen'
if($checkDonor){$access=@{before=Read-DonorAccess}}
$app=Start-Editor ''
try {
    $null=$app.Handle
    $launch=Get-CimInstance Win32_Process -Filter ('ProcessId = '+$app.Id)
    if($launch.ExecutablePath -ine $gui -or $launch.CommandLine -match '\s--profile(?:\s|$)'){throw 'Expected ordinary desktop launch'}
    $r=@{pid=$app.Id;case=$mode;command=$launch.CommandLine}
    if($mode -in 'quit','reject','confirm'){$r.prompt=Check-Prompt $app}
    if($mode -eq 'quit'){$r.restore=Open-MinimizedPrompt $app}
    if($mode -eq 'before'){
        $opened=Wait-LabelText $app @('Profile opened',('Profil ge'+[char]0x00f6+'ffnet'))
        $r.control=$opened
    }
    if($mode -eq 'reject'){
        Invoke-ImportButton $app @($env:IFW_GUIDED_CONFIRM,'Import profile')
        $denied=Wait-LabelText $app @('uninstall its MSI','MSI deinstallieren')
        $r.rejection=$denied
        Assert-Unclaimed
        $r.afterRefusal=@{defaultExists=(Test-Path -LiteralPath $env:IFW_GUIDED_DEFAULT);
                          destinationExists=(Test-Path -LiteralPath $profile);
                          registryExists=(Test-Path -LiteralPath $env:IFW_GUIDED_REGISTRY);
                          watcherCount=@(Watcher $app).Count}
        if($r.afterRefusal.watcherCount -ne 0){throw 'Refused import started a watcher'}
        if($env:IFW_GUIDED_QUIT_ON_REFUSAL -ne '1'){
            Invoke-ImportButton $app @($env:IFW_GUIDED_CONTINUE,'Continue without importing')
            $opened=Wait-LabelText $app @('Profile opened',('Profil ge'+[char]0x00f6+'ffnet'))
            $r.continued=$opened
        }
    }
    if($mode -in 'confirm','reopen'){
        if($mode -eq 'confirm'){Invoke-ImportButton $app @($env:IFW_GUIDED_CONFIRM,'Import profile')}
        $clock=Wait-LabelText $app @($env:IFW_GUIDED_CLOCK)
        $expected=if($mode -eq 'confirm'){1}else{2}
        $scan=Wait-Scan $app @{uploaded=0;unchanged=$expected}
        $r.clock=$clock
        $r.initialScan=$scan.canonical
        $r.visibleInitialScan=$scan.visible
        $r.scanHeading=$scan.heading
        $r.watcher=Read-Watcher $app
        if($checkDonor){$access.monitoring=Read-DonorAccess}
        if($mode -eq 'confirm'){
            $data=[Convert]::FromBase64String($env:IFW_GUIDED_PHOTO)
            $file=[IO.File]::Open($env:IFW_GUIDED_NEW,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
            try {$file.Write($data,0,$data.Length);$file.Flush($true)} finally {$file.Dispose()}
            $transfer=Wait-Scan $app @{uploaded=1}
            $r.newScan=$transfer.canonical
            $r.visibleNewScan=$transfer.visible
            if($transfer.heading -cne $scan.heading){throw 'Overview language changed during transfer'}
        }
    }
    $r.hwnd=$app.MainWindowHandle.ToInt64()
    if($mode -ceq 'reopen' -and $env:IFW_GUIDED_CAPTURE_LOGIN -eq '1'){
        $r.loginShortcut=Check-StartupLink $app -UseUIA
    }
    if($checkDonor){
        $access.beforeQuit=Read-DonorAccess
        if((Read-Watcher $app).pid -ne $r.watcher.pid){throw 'The imported watcher changed before Quit'}
    }
    Quit-Editor $app
    if($checkDonor){
        $access.released=Read-DonorAccess
        $r.donorAccess=$access
    }
    $r.exit=$app.ExitCode
    $r|ConvertTo-Json -Compress -Depth 4
} finally {
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit()}
    $app.Dispose()
}

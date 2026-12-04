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
    $heading=Wait-Label $app @($env:IFW_GUIDED_HEADING,'Import your .NET profile?')
    $from=Wait-Label $app @('Vorhandenes .NET-Profil','Existing .NET profile') -Exact
    $to=Wait-Label $app @($env:IFW_GUIDED_DEST_LABEL,'Rust profile destination') -Exact
    $source=Wait-Label $app @($env:IFW_GUIDED_SOURCE) -Exact
    $dest=Wait-Label $app @($profile) -Exact
    $confirm=Wait-Label $app @($env:IFW_GUIDED_CONFIRM,'Import profile') -Exact
    $continue=Wait-Label $app @($env:IFW_GUIDED_CONTINUE,'Continue without importing') -Exact
    $quit=Wait-Label $app @('Beenden','Quit') -Exact
    if(@(Watcher $app).Count -ne 0){throw 'An unconfirmed import prompt started a watcher'}
    Assert-Unclaimed
    return @{heading=$heading.Current.Name;sourceLabel=$from.Current.Name;destLabel=$to.Current.Name;
             source=$source.Current.Name;destination=$dest.Current.Name;
             confirm=$confirm.Current.Name;proceed=$continue.Current.Name;quit=$quit.Current.Name;hwnd=$app.MainWindowHandle.ToInt64()}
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
        $heading=Wait-Label $app @($env:IFW_GUIDED_HEADING,'Import your .NET profile?') -Exact
        Assert-Unclaimed
        return @{hwnd=$hwnd.ToInt64();primaryPid=$app.Id;secondPid=$second.Id;secondExit=$second.ExitCode;
                 minimizedBefore=$iconic;minimizedAfter=[ImportPromptWindow]::IsIconic($hwnd);
                 foregroundAfter=([ImportPromptWindow]::GetForegroundWindow() -eq $hwnd);heading=$heading.Current.Name}
    } finally {
        if(-not $second.HasExited){$second.Kill();$second.WaitForExit()}
        $second.Dispose()
    }
}
$app=Start-Editor ''
try {
    $null=$app.Handle
    $launch=Get-CimInstance Win32_Process -Filter ('ProcessId = '+$app.Id)
    if($launch.ExecutablePath -ine $gui -or $launch.CommandLine -match '\s--profile(?:\s|$)'){throw 'Expected ordinary desktop launch'}
    $r=@{pid=$app.Id;case=$mode;command=$launch.CommandLine}
    if($mode -in 'quit','reject','confirm'){$r.prompt=Check-Prompt $app}
    if($mode -eq 'quit'){$r.restore=Open-MinimizedPrompt $app}
    if($mode -eq 'before'){
        $opened=Wait-Label $app @('Profile opened',('Profil ge'+[char]0x00f6+'ffnet'))
        $r.control=$opened.Current.Name
    }
    if($mode -eq 'reject'){
        Invoke-ImportButton $app @($env:IFW_GUIDED_CONFIRM,'Import profile')
        $denied=Wait-Label $app @('uninstall its MSI','MSI deinstallieren')
        $r.rejection=$denied.Current.Name
        Assert-Unclaimed
        $r.afterRefusal=@{defaultExists=(Test-Path -LiteralPath $env:IFW_GUIDED_DEFAULT);
                          destinationExists=(Test-Path -LiteralPath $profile);
                          registryExists=(Test-Path -LiteralPath $env:IFW_GUIDED_REGISTRY);
                          watcherCount=@(Watcher $app).Count}
        if($r.afterRefusal.watcherCount -ne 0){throw 'Refused import started a watcher'}
        if($env:IFW_GUIDED_QUIT_ON_REFUSAL -ne '1'){
            Invoke-ImportButton $app @($env:IFW_GUIDED_CONTINUE,'Continue without importing')
            $opened=Wait-Label $app @('Profile opened',('Profil ge'+[char]0x00f6+'ffnet'))
            $r.continued=$opened.Current.Name
        }
    }
    if($mode -in 'confirm','reopen'){
        if($mode -eq 'confirm'){Invoke-ImportButton $app @($env:IFW_GUIDED_CONFIRM,'Import profile')}
        $clock=Wait-Label $app @($env:IFW_GUIDED_CLOCK)
        $expected=if($mode -eq 'confirm'){'1 unchanged'}else{'2 unchanged'}
        $scan=Wait-Label $app @($expected)
        if(-not $scan.Current.Name.Contains('0 uploaded')){throw 'The initial scan repeated an upload'}
        $r.clock=$clock.Current.Name
        $r.initialScan=$scan.Current.Name
        $r.watcher=Read-Watcher $app
        if($mode -eq 'confirm'){
            $data=[Convert]::FromBase64String($env:IFW_GUIDED_PHOTO)
            $file=[IO.File]::Open($env:IFW_GUIDED_NEW,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
            try {$file.Write($data,0,$data.Length);$file.Flush($true)} finally {$file.Dispose()}
            $transfer=Wait-Label $app @('1 uploaded')
            $r.newScan=$transfer.Current.Name
        }
    }
    $r.hwnd=$app.MainWindowHandle.ToInt64()
    Quit-Editor $app
    $r.exit=$app.ExitCode
    $r|ConvertTo-Json -Compress -Depth 4
} finally {
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit()}
    $app.Dispose()
}

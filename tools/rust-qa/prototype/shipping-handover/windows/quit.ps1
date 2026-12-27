#Requires -Version 7
# Select the installed release's ordinary Quit command on its verified WPF window.
param([Parameter(Mandatory)][int]$ProcessId,
      [Parameter(Mandatory)][long]$Created,
      [Parameter(Mandatory)][string]$Evidence,
      [switch]$FreshDesktop,
      [switch]$RetainedAppHost)
$ErrorActionPreference = 'Stop'
$process = [Diagnostics.Process]::GetProcessById($ProcessId)
$null = $process.SafeHandle
try {
    $account = if ($FreshDesktop) { 'IFW-DESKTOP-QA\ifw-ui' } else { 'IFW-QA25\ifw-test' }
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $appHost = 'C:\Program Files\Immich Folder Watch\bin\ImmichFolderWatch.exe'
    if ($RetainedAppHost) {
        if (-not $FreshDesktop) { throw 'The retained apphost belongs to the fresh cutover guest.' }
        $appHost = Join-Path $env:LOCALAPPDATA 'IFW-QA\portable-import-test\retained-wpf\ImmichFolderWatch.exe'
    }
    if ($id.Name -ine $account -or [Security.Principal.WindowsPrincipal]::new($id).IsInRole(
            [Security.Principal.WindowsBuiltInRole]::Administrator) -or
        $process.SessionId -eq 0 -or (-not $FreshDesktop -and $env:SESSIONNAME -ine 'Console') -or $process.HasExited -or
        $process.SessionId -ne [Diagnostics.Process]::GetCurrentProcess().SessionId -or
        $process.StartTime.ToUniversalTime().ToFileTimeUtc() -ne $Created -or
        $process.MainModule.FileName -ine $appHost -or
        (Get-FileHash $process.MainModule.FileName).Hash -ine 'b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675') {
        throw 'Expected the original installed WPF process in the synthetic console.'
    }
    $qa = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $PSScriptRoot))
    . (Join-Path $qa 'windows-msi-interop/reverse/quit-source.ps1')
    $release = Get-InstalledUpgradeQuitSource -Path (Join-Path $qa '../../packaging/windows/Test-InstalledUpgrade.ps1')
    Add-Type -TypeDefinition $release.Code
    Add-InstalledQuitReceiverCheck
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class HandoverTray {
    [DllImport("user32.dll", CharSet=CharSet.Unicode, ExactSpelling=true)]
    private static extern IntPtr FindWindowExW(IntPtr parent, IntPtr after, string cls, string title);
    public static IntPtr Receiver() {
        var parent = new IntPtr(-3);
        const string title = "ImmichFolderWatchTrayReceiver";
        var receiver = FindWindowExW(parent, IntPtr.Zero, null, title);
        return receiver != IntPtr.Zero && FindWindowExW(parent, receiver, null, title) == IntPtr.Zero
            ? receiver : IntPtr.Zero;
    }
    [DllImport("user32.dll")]
    public static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
}
'@
    $root = $process.MainWindowHandle
    [uint32]$owner = 0
    $thread = [HandoverTray]::GetWindowThreadProcessId($root,[ref]$owner)
    if ($root -eq [IntPtr]::Zero -or $thread -eq 0 -or $owner -ne $ProcessId) { throw 'Missing original WPF window.' }
    if ($FreshDesktop) {
        $shell = New-Object -ComObject WScript.Shell
        $null = $shell.AppActivate($ProcessId)
    }
    $receiver = [HandoverTray]::Receiver()
    if (-not [InstalledQuitReceiver]::Matches($receiver,[uint32]$ProcessId,$thread)) {
        throw "WPF tray receiver or active input desktop mismatch (window=$root, receiver=$receiver, thread=$thread)."
    }
    $close = [UpgradeTestTrayQuit].GetMethod('Close',[type[]]@([int])).CreateDelegate([Func[int,string]])
    $observed = [InstalledQuitReceiver]::new()
    $interaction = $observed.Invoke($root,$receiver,[uint32]$ProcessId,$thread,$close)
    if ($interaction -cnotmatch '\Atray-menu-quit; popup=[1-9][0-9]*; verifiedHighlightedCommandId=3; nativeMouseClick\z') {
        throw 'Ordinary tray Quit was not observed.'
    }
    [IO.File]::WriteAllText($Evidence, (@{interaction=$interaction; pid=$ProcessId; created=$Created;
        root=$root.ToInt64(); receiver=$receiver.ToInt64(); tid=$thread; sourceSha256=$release.Sha256} | ConvertTo-Json -Compress))
} finally { $process.Dispose() }

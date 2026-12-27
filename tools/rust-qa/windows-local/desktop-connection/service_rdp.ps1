param([ValidateSet('Setup','Certificate','Peer','Check')][string]$Mode, [int]$ConsoleEditor)
$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ine 'IFW-DESKTOP-QA') { throw 'Expected the disposable Windows Server guest.' }
$runtime = 'C:\ifw-runtime'
$work = 'C:\ifw-ui'
$principal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
$admin = $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if ($Mode -eq 'Setup') {
    if (-not $admin -or $PSScriptRoot -ine $runtime) { throw 'Expected protected guest provisioning.' }
    $ts = 'HKLM:\SYSTEM\CurrentControlSet\Control\Terminal Server'
    Set-ItemProperty $ts -Name fDenyTSConnections -Value 0
    Set-ItemProperty $ts -Name fSingleSessionPerUser -Value 0
    $rdpUsers = [Security.Principal.SecurityIdentifier]'S-1-5-32-555'
    Add-LocalGroupMember -SID $rdpUsers -Member (Get-LocalUser -Name 'ifw-ui')
    New-NetFirewallRule -DisplayName 'Private IFW RDP observer' -Direction Inbound -Action Allow -Protocol TCP -LocalPort 3389 -RemoteAddress 10.0.2.2 | Out-Null
    Start-Service TermService
    $run = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run'
    $peer = 'C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy RemoteSigned -File C:\ifw-runtime\service_rdp.ps1 Peer'
    New-ItemProperty -Path $run -Name IFWServiceSessionObserver -Value $peer | Out-Null
    return
}
if ($env:USERNAME -ine 'ifw-ui' -or $admin) { throw 'Expected the standard service-import test account.' }
if ($Mode -eq 'Certificate') {
    $limit = (Get-Date).AddSeconds(30)
    do {
        $certs = @(Get-ChildItem 'Cert:\LocalMachine\Remote Desktop' -ErrorAction SilentlyContinue)
        if ($certs.Count -eq 1) { break }
        Start-Sleep -Milliseconds 250
    } until ((Get-Date) -ge $limit)
    if ($certs.Count -ne 1) { throw 'Expected one RDP listener certificate on the fresh guest.' }
    $sha = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($sha.ComputeHash($certs[0].RawData)).Replace('-','').ToLowerInvariant() }
    finally { $sha.Dispose() }
}
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class ServiceObserverWts {
    [DllImport("wtsapi32.dll", ExactSpelling=true, SetLastError=true)]
    static extern bool WTSQuerySessionInformationW(IntPtr server, int session, int kind, out IntPtr data, out int size);
    [DllImport("wtsapi32.dll")] static extern void WTSFreeMemory(IntPtr data);
    public static int Read(int session, int kind) {
        IntPtr data; int size;
        if (!WTSQuerySessionInformationW(IntPtr.Zero,session,kind,out data,out size))
            throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
        try {
            if (kind == 16 && size == 2) return Marshal.ReadInt16(data);
            if (kind == 8 && size == 4) return Marshal.ReadInt32(data);
            throw new InvalidOperationException("Unexpected WTS field size");
        } finally { WTSFreeMemory(data); }
    }
}
'@
$session = (Get-Process -Id $PID).SessionId
$protocol = [ServiceObserverWts]::Read($session,16)
if ($Mode -eq 'Peer' -and $protocol -eq 0) { return }
$explorers = @(Get-Process explorer | Where-Object SessionId -eq $session)
if ($explorers.Count -lt 1 -or [ServiceObserverWts]::Read($session,8) -ne 0) { throw 'Expected an active interactive Explorer session.' }
$sessionInfo = [ordered]@{sid=$principal.Identity.User.Value;admin=$admin;session=$session;protocol=$protocol;state=0;explorer=$explorers[0].Id}
$editor = Join-Path $work 'Portable Rust Service\immich-folder-watch.exe'
$profile = Join-Path $env:LOCALAPPDATA 'immich-folder-watch-prototype'
$request = Join-Path $work 'service-rdp-request.json'
$response = Join-Path $work 'service-rdp-response.json'
function Await-File($path,$seconds) {
    $end = (Get-Date).AddSeconds($seconds)
    while (-not [IO.File]::Exists($path)) {
        if ((Get-Date) -ge $end) { throw "Timed out waiting for $([IO.Path]::GetFileName($path))." }
        Start-Sleep -Milliseconds 100
    }
}
function Publish($path,$record) {
    [IO.File]::WriteAllText($path+'.partial',($record | ConvertTo-Json -Compress -Depth 5))
    [IO.File]::Move($path+'.partial',$path)
}
if ($Mode -eq 'Peer') {
    if ($protocol -ne 2) { throw 'Expected an RDP session.' }
    if ([IO.File]::Exists((Join-Path $runtime 'product_display_peer.ps1'))) {
        & (Join-Path $runtime 'product_display_peer.ps1') -Identity $sessionInfo
        return
    }
    if ([IO.File]::Exists((Join-Path $runtime 'wpf_rdp.py'))) {
        $sessionInfo.nonce = [Guid]::NewGuid().ToString('N')
        Publish (Join-Path $work 'wpf-rdp-session.json') $sessionInfo
        & (Join-Path $runtime 'python.exe') -IB (Join-Path $runtime 'wpf_rdp.py')
        return
    }
    Await-File $request 1200
    try {
        $asked = [IO.File]::ReadAllText($request) | ConvertFrom-Json
        $package = Get-Content -Raw -LiteralPath (Join-Path $runtime 'service-rdp-package.json') | ConvertFrom-Json
        $hash = (Get-FileHash -LiteralPath $editor).Hash.ToLowerInvariant()
        $revision = [IO.File]::ReadAllText((Join-Path (Split-Path $editor) 'REVISION.txt')).Trim()
        if ($hash -cne $package.sha256 -or $revision -cne $package.revision) { throw 'Expected the pinned portable editor.' }
        $open = Get-Process -Id $asked.editor
        if ($open.Path -ine $editor -or $open.SessionId -eq $session -or [ServiceObserverWts]::Read($open.SessionId,16) -ne 0 -or
            [ServiceObserverWts]::Read($open.SessionId,8) -ne 0) { throw 'Expected the ordinary editor in the active console.' }
        $proc = [Diagnostics.Process]::new()
        try {
            $proc.StartInfo.FileName = $editor
            $proc.StartInfo.Arguments = '--migrate-legacy-user'
            $proc.StartInfo.UseShellExecute = $false
            $proc.StartInfo.RedirectStandardError = $true
            if (-not $proc.Start()) { throw 'The RDP migration did not start.' }
            $null = $proc.Handle
            $diagnostic = $proc.StandardError.ReadToEndAsync()
            $sessionInfo.migrationSession = $proc.SessionId
            $sessionInfo.migrationPid = $proc.Id
            if (-not $proc.WaitForExit(35000)) { throw 'The RDP migration did not exit.' }
            $sessionInfo.exit = $proc.ExitCode
            $sessionInfo.blockedByOpenEditor = $diagnostic.GetAwaiter().GetResult().Contains('The independent Rust profile is in use.')
        } finally { $proc.Dispose() }
        $sessionInfo.revision=$revision; $sessionInfo.editor=$editor; $sessionInfo.editorSha256=$hash
        $sessionInfo.profile=$profile; $sessionInfo.consoleEditor=$open.Id; $sessionInfo.consoleSession=$open.SessionId
        $sessionInfo.consoleStateDuringAttempt=[ServiceObserverWts]::Read($open.SessionId,8)
        Publish $response @{nonce=$asked.nonce;remote=$sessionInfo}
    } catch { Publish $response @{error=$_.Exception.Message}; return }
    # Keep the original standard-user Explorer participant, with no additional
    # logon or credentials. The read-only helper accepts no paths or commands.
    $probe = Join-Path $runtime 'prototype-msi\service_rdp_workers.py'
    & (Join-Path $runtime 'python.exe') -IB $probe
    return
}
if ($protocol -ne 0 -or $ConsoleEditor -lt 1) { throw 'Expected the open editor in the console session.' }
function Profile-State {
    $saved = [ordered]@{}
    foreach ($child in @('active\config.yaml','active\sync-state.db')) {
        $saved[$child] = (Get-FileHash -LiteralPath (Join-Path $profile $child)).Hash
    }
    $saved.loginCount = @(Get-ChildItem -LiteralPath ([Environment]::GetFolderPath('Startup')) -Filter 'Immich Folder Watch Prototype *.lnk').Count
    return $saved
}
$before = Profile-State
$nonce = [guid]::NewGuid().ToString('N')
Publish $request @{editor=$ConsoleEditor;nonce=$nonce}
Await-File $response 70
$reply = [IO.File]::ReadAllText($response) | ConvertFrom-Json
if ($reply.error) { throw $reply.error }
if ($reply.nonce -cne $nonce -or $reply.remote.exit -eq 0 -or $null -eq $reply.remote.exit) { throw 'Missing refusal from the RDP participant.' }
$still = Get-Process -Id $ConsoleEditor
if ($still.Path -ine $editor -or $still.SessionId -ne $session) { throw 'The console editor changed during RDP migration.' }
return @{console=$sessionInfo;remote=$reply.remote;editorStillOpen=$still.Id;before=$before;after=(Profile-State)}

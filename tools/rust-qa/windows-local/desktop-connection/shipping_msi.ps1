# Run from the administrator-owned runtime directory of the disposable NTFS guest.
param([Parameter(Mandatory)][ValidateSet('install','handover')][string]$Operation,
      [switch]$RepeatImport, [switch]$WpfRdpGuard, [switch]$RetireOnly)
$ErrorActionPreference = 'Stop'
$runtime = 'C:\ifw-runtime'
$image = 'C:\Program Files\Immich Folder Watch\bin\ImmichFolderWatch.exe'
$digest = '419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187'
$wpf = 'b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675'
$product = '{50554B02-DB63-4388-A959-8F0B25856F5A}'
Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
public static class ShippingInstaller {
    [DllImport("msi.dll", CharSet=CharSet.Unicode, ExactSpelling=true)]
    public static extern int MsiQueryProductStateW(string product);
}
'@
$system = [Security.Principal.WindowsIdentity]::GetCurrent()
if ($env:COMPUTERNAME -ine 'IFW-DESKTOP-QA' -or
    (Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'").VolumeName -cne 'IFWDesktop' -or
    -not (Get-CimInstance Win32_ComputerSystem).HypervisorPresent -or
    ($Operation -eq 'handover' -and $system.User.Value -ne 'S-1-5-18')) {
    throw 'MSI operations require the isolated desktop and its provisioning identity.'
}
function Assert-IsolatedAdapter {
    $adapters = @(Get-NetAdapter -ErrorAction Stop)
    if (-not $WpfRdpGuard) {
        if ($adapters.Count) { throw 'Expected the offline Windows guest without a network adapter.' }
        return
    }
    if ($RepeatImport -or $PSScriptRoot -ine $runtime -or $adapters.Count -ne 1 -or
        $adapters[0].MacAddress -ine '52-54-00-49-46-57') { throw 'Unexpected WPF RDP environment.' }
    $binding = Get-Content -Raw -LiteralPath (Join-Path $runtime 'service-rdp-package.json') | ConvertFrom-Json
    if ($binding.adapterMac -cne '52:54:00:49:46:57') { throw 'Wrong RDP adapter binding.' }
    foreach ($name in 'wpf_rdp.py','service_rdp_workers.py','service_rdp.ps1') {
        if ((Get-FileHash -LiteralPath (Join-Path $runtime $name)).Hash -ine $binding.wpfRdpGuard.$name) {
            throw 'Unexpected protected RDP observer.'
        }
    }
    $adapter = Get-CimInstance Win32_NetworkAdapter -Filter ('InterfaceIndex=' + $adapters[0].ifIndex)
    if ($adapter.PNPDeviceID -notlike 'PCI\VEN_8086&DEV_10D3&*') { throw 'Unexpected QEMU device.' }
    return @{mac=$adapters[0].MacAddress; pnp=$adapter.PNPDeviceID}
}
function Install-Stage([string]$stage) {
    $rdpAdapter = Assert-IsolatedAdapter
    $receipt = Join-Path $runtime ('msi-' + $stage + '.json')
    if ([IO.File]::Exists($receipt)) { throw "Stage already completed: $stage" }
    $disc = @([IO.DriveInfo]::GetDrives() | Where-Object {
        $_.DriveType -eq 'CDRom' -and $_.IsReady -and $_.VolumeLabel -ceq 'IFWMSI304'
    })
    if ($disc.Count -ne 1) { throw 'Expected one fixed release DVD.' }
    $msi = Join-Path $disc[0].RootDirectory.FullName 'shipping.msi'
    if ((Get-FileHash -LiteralPath $msi).Hash -ine $digest) { throw 'The release DVD hash differs.' }
    if (@(Get-Process ImmichFolderWatch,immich-folder-watch,immich-folder-watch-worker -ErrorAction SilentlyContinue).Count) {
        throw 'Close and quit all test editors and workers before changing the MSI.'
    }
    $remove = $stage -in 'remove','remove-again'
    $state = [ShippingInstaller]::MsiQueryProductStateW($product)
    if ($remove) {
        if ($state -ne 5 -or (Get-FileHash $image).Hash -ine $wpf) { throw 'Expected installed WPF 3.0.4.' }
    } elseif ($state -ne -1 -or (Test-Path -LiteralPath $image)) {
        throw 'Expected WPF 3.0.4 to be absent.'
    }
    $action = if ($remove) { '/x' } else { '/i' }
    $log = Join-Path $runtime ('msi-'+$stage+'.log')
    $started = [DateTime]::UtcNow
    $run = Start-Process -FilePath "$env:SystemRoot\System32\msiexec.exe" -ArgumentList @(
        $action, ('"'+$msi+'"'), '/qn', '/norestart', '/l*v', ('"'+$log+'"')
    ) -Wait -PassThru
    $installed = Test-Path -LiteralPath $image -PathType Leaf
    $actualWpf = $null
    if ($installed) { $actualWpf = (Get-FileHash $image).Hash.ToLowerInvariant() }
    $state = [ShippingInstaller]::MsiQueryProductStateW($product)
    $wanted = if ($remove) { -1 } else { 5 }
    $result = @{stage=$stage; exitCode=$run.ExitCode; msiSha256=$digest; productCode=$product; productState=$state
                imagePresent=$installed; wpfSha256=$actualWpf; logSha256=(Get-FileHash $log).Hash.ToLowerInvariant()
                authenticode=(Get-AuthenticodeSignature -LiteralPath $msi).Status.ToString()
                startedUtc=$started.ToString('o'); endedUtc=[DateTime]::UtcNow.ToString('o'); actorSid=$system.User.Value}
    if ($WpfRdpGuard) { $result.rdpAdapter = $rdpAdapter }
    if ($run.ExitCode -ne 0 -or $state -ne $wanted -or $installed -eq $remove -or ($installed -and $actualWpf -ine $wpf)) {
        throw ("MSI $stage failed, exit " + $run.ExitCode + ", product state $state and image present $installed.")
    }
    [IO.File]::WriteAllText(($receipt+'.tmp'),($result | ConvertTo-Json -Compress))
    [IO.File]::Move(($receipt+'.tmp'),$receipt)
}
$current = 'install'
try {
    if ($Operation -eq 'install') { Install-Stage $current; return }
    $stages = @('remove')
    if ($RetireOnly) {
        if ($RepeatImport -or $WpfRdpGuard) { throw 'The offline retirement trial requires its own guest.' }
        # This task runs at each sign-in, including after an abrupt guest stop.
        if ([IO.File]::Exists((Join-Path $runtime 'msi-remove.json'))) { return }
    } else {
        $stages += 'reinstall'
    }
    if ($RepeatImport) { $stages += 'remove-again' }
    foreach ($current in $stages) {
        $signal = 'C:\ifw-ui\msi-' + $current + '.request'
        $until = [DateTime]::UtcNow.AddMinutes(35)
        # A standard user can request only the fixed operations selected during provisioning.
        # Never read the marker contents or use any caller-provided command or path.
        while (-not [IO.File]::Exists($signal)) {
            if ([DateTime]::UtcNow -gt $until) { throw "Deadline waiting for $current." }
            Start-Sleep -Milliseconds 500
        }
        Install-Stage $current
    }
} catch {
    [IO.File]::WriteAllText((Join-Path $runtime ('msi-'+$current+'-error.txt')), $_.Exception.Message)
    throw
}

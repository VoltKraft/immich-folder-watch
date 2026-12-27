# One fixed request from the standard test desktop may install this authenticated package.
$ErrorActionPreference = 'Stop'
$runtime = 'C:\ifw-runtime'
$receipt = Join-Path $runtime 'vc-runtime.json'
try {
    $actor = [Security.Principal.WindowsIdentity]::GetCurrent()
    if ($actor.User.Value -ne 'S-1-5-18' -or $env:COMPUTERNAME -ine 'IFW-DESKTOP-QA' -or
        -not (Get-CimInstance Win32_ComputerSystem).HypervisorPresent -or
        (Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'").VolumeName -cne 'IFWDesktop') {
        throw 'Expected the isolated local desktop QA guest and its provisioning identity.'
    }
    $adapters = @(Get-NetAdapter)
    $marker = Join-Path $runtime 'service-rdp-package.json'
    if ([IO.File]::Exists($marker)) {
        $expectedMac = (Get-Content -Raw -LiteralPath $marker | ConvertFrom-Json).adapterMac
        if ($PSScriptRoot -ine $runtime -or $expectedMac -cne '52:54:00:49:46:57' -or
            $adapters.Count -ne 1 -or $adapters[0].MacAddress.Replace('-',':') -ine $expectedMac) {
            throw 'The RDP trial requires its single designated QEMU Ethernet adapter.'
        }
        $adapter = Get-CimInstance Win32_NetworkAdapter -Filter ('InterfaceIndex=' + $adapters[0].ifIndex)
        if ($adapter.PNPDeviceID -notlike 'PCI\VEN_8086&DEV_10D3&*') {
            throw 'The RDP adapter is not the expected QEMU Intel 82574L device.'
        }
    } elseif ($adapters.Count -ne 0) {
        throw 'Expected the offline Windows guest without a network adapter.'
    }
    $installer = Join-Path $runtime 'VC_redist.x64.exe'
    $hash = (Get-FileHash -LiteralPath $installer).Hash.ToLowerInvariant()
    if ($hash -ne '9c02c9ed120f671b900e6b9471d890e3b2414117a7e53f4ae2e855466fa2b7c9') {
        throw 'Unexpected installer in the administrator-owned runtime.'
    }
    $deadline = [DateTime]::UtcNow.AddMinutes(25)
    while (-not [IO.File]::Exists('C:\ifw-ui\install-vc-runtime.request')) {
        if ([DateTime]::UtcNow -gt $deadline) { throw 'No runtime installation request from the observer.' }
        Start-Sleep -Milliseconds 250
    }
    $dll = Join-Path $env:SystemRoot 'System32\VCRUNTIME140.dll'
    if ([IO.File]::Exists($dll) -or [IO.File]::Exists($receipt)) { throw 'Expected a fresh Windows runtime state.' }
    $sig = Get-AuthenticodeSignature -LiteralPath $installer
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch '(^|, )CN=Microsoft Corporation(,|$)') {
        throw ('Microsoft Authenticode validation failed: ' + $sig.Status + ' ' + $sig.StatusMessage)
    }
    $run = Start-Process -FilePath $installer -WorkingDirectory $runtime -ArgumentList '/install','/quiet','/norestart' -Wait -PassThru
    if ($run.ExitCode -ne 0) { throw ('Microsoft runtime installer exit ' + $run.ExitCode) }
    $entry = Get-Item -LiteralPath $dll
    $result = @{actorSid=$actor.User.Value; sha256=$hash; exitCode=$run.ExitCode; signature=$sig.Status.ToString()
        signer=$sig.SignerCertificate.Subject; thumbprint=$sig.SignerCertificate.Thumbprint
        systemDll=$entry.FullName; dllVersion=$entry.VersionInfo.FileVersion; dllSha256=(Get-FileHash $dll).Hash}
    if ($expectedMac) {
        $result.rdpAdapter = @{mac=$adapters[0].MacAddress; pnp=$adapter.PNPDeviceID}
    }
    [IO.File]::WriteAllText(($receipt+'.tmp'), ($result | ConvertTo-Json -Compress))
    [IO.File]::Move(($receipt+'.tmp'),$receipt)
} catch {
    [IO.File]::WriteAllText((Join-Path $runtime 'vc-runtime-error.txt'), $_.Exception.Message)
    throw
}

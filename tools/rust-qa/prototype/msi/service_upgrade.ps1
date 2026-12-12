[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Backup','Rollback','Commit')][string]$Mode,
    [ValidatePattern('^[0-9a-f]{64}$')][string]$BuildReceiptSha256
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if ([Environment]::MachineName -ine 'IFW-DESKTOP-QA' -or ![Environment]::Is64BitProcess) {
    throw 'Use the isolated x64 IFW-DESKTOP-QA desktop.'
}
$current = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($current)
$account = [Security.Principal.NTAccount]::new([Environment]::MachineName, 'ifw-ui')
$sid = $account.Translate([Security.Principal.SecurityIdentifier]).Value
if ($Mode -eq 'Backup') {
    if ($current.User.Value -ne $sid -or $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Create the recovery copy from the standard desktop account.'
    }
} elseif ($current.User.Value -ne 'S-1-5-18' -or !$BuildReceiptSha256) {
    throw 'The protected transaction requires LocalSystem and the expected build receipt SHA-256.'
}
# The supervisor supplies both files on read-only test media or in its protected directory.
Add-Type -Path (Join-Path $PSScriptRoot 'ServiceUpgradeNative.cs')
$family = '{F82E51D6-6D61-4A5D-B8AA-9D84A5D0D57D}'
$old = '{6763A86C-D420-4F63-8AF1-966E66548DEA}'
$new = '{49CDD0D7-6CB8-57BF-9755-A302B1363355}'
$oldPackage = '{B83511F0-86B9-4262-ADFF-1540CD6A362C}'
$source = Join-Path ([Environment]::GetFolderPath('CommonApplicationData')) 'Immich Folder Watch\config.yaml'
$machine = [Microsoft.Win32.RegistryKey]::OpenBaseKey('LocalMachine','Registry64')
$profileKey = $machine.OpenSubKey("SOFTWARE\Microsoft\Windows NT\CurrentVersion\ProfileList\$sid")
if (!$profileKey) { throw 'The standard desktop profile is unavailable.' }
try { $userLocal = Join-Path ($profileKey.GetValue('ProfileImagePath')) 'AppData\Local' }
finally { $profileKey.Dispose() }
$backupDir = Join-Path $userLocal 'IFW Service 1.6.3 Recovery'
$backup = Join-Path $backupDir 'config.yaml'
$reg = 'SOFTWARE\VoltKraft\Immich Folder Watch\ServiceUpgrade163'
$proofAcl = 'O:SYG:SYD:P(A;;KA;;;SY)(A;;KA;;;BA)(A;;KR;;;BU)'
$gateAcl = 'O:SYG:SYD:P(A;;KA;;;SY)(A;;KA;;;BA)'
$held = [Collections.Generic.List[IDisposable]]::new()
function Hold-Parents([string]$path) {
    $dirs = [Collections.Generic.Stack[string]]::new()
    $dir = [IO.Directory]::GetParent($path)
    while ($null -ne $dir) {
        $dirs.Push($dir.FullName)
        $dir = $dir.Parent
    }
    foreach ($directory in $dirs) { $held.Add([ServiceUpgradeNative]::Directory($directory)) }
}
function Hold-File([string]$path, [bool]$image = $false) {
    $file = [ServiceUpgradeNative]::File($path, $image)
    $held.Add($file)
    return $file
}
function Get-Digest([IO.FileStream]$file) {
    $file.Position = 0
    $algorithm = [Security.Cryptography.SHA256]::Create()
    try { return [BitConverter]::ToString($algorithm.ComputeHash($file)).Replace('-','').ToLowerInvariant() }
    finally { $file.Position = 0; $algorithm.Dispose() }
}
function Get-FamilyMember {
    $members = @([ServiceUpgradeNative]::Family($family))
    if ($members.Count -ne 1 -or [ServiceUpgradeNative]::Property($members[0], 'State') -ne '5') {
        throw 'Expected exactly one installed per-machine package from the shipping family.'
    }
    return $members[0]
}
function Check-Old {
    if ((Get-FamilyMember) -ne $old -or [ServiceUpgradeNative]::Property($old, 'PackageCode') -ne $oldPackage -or
        [ServiceUpgradeNative]::Property($old, 'VersionString') -ne '1.6.3') { throw 'Original service MSI required.' }
    if ((Get-Service -Name 'ImmichFolderWatch').Status -ne 'Stopped') { throw 'Stop the original service normally before switching.' }
    $svc = $machine.OpenSubKey('SYSTEM\CurrentControlSet\Services\ImmichFolderWatch')
    if (!$svc) { throw 'Cannot identify the installed service configuration.' }
    try {
        $arguments = [ServiceUpgradeNative]::CommandArguments($svc.GetValue('ImagePath'))
        $daemon = [ServiceUpgradeNative]::Component($old,'{B62DF3D0-95F2-554E-A44C-C05C71721674}')
        if ($arguments.Count -ne 3 -or $arguments[0] -ine $daemon -or
            $arguments[1] -cne '--config' -or $arguments[2] -ine $source -or
            $svc.GetValue('ObjectName') -ine 'LocalSystem') { throw 'The service does not use this original ProgramData profile.' }
    } finally { $svc.Dispose() }
    $names = 'ImmichFolderWatch.Daemon','ImmichFolderWatch.Gui','ImmichFolderWatch.Admin'
    if (Get-Process | Where-Object { $_.ProcessName -in $names }) { throw 'Quit the service tools in every session.' }
}
function Open-ProtectedKey($parent, [string]$name, [string]$sddl, [bool]$create) {
    $security = [Security.AccessControl.RegistrySecurity]::new()
    $security.SetSecurityDescriptorSddlForm($sddl)
    $key = $parent.OpenSubKey($name, $true)
    if (!$key -and $create) {
        $key = $parent.CreateSubKey($name,[Microsoft.Win32.RegistryKeyPermissionCheck]::ReadWriteSubTree,$security)
    }
    if (!$key) { throw 'Missing protected pre-upgrade record.' }
    $held.Add($key)
    $parts = [Security.AccessControl.AccessControlSections]'Owner, Group, Access'
    $actual = $key.GetAccessControl($parts).GetSecurityDescriptorSddlForm($parts)
    if ($actual -cne $security.GetSecurityDescriptorSddlForm($parts)) { throw 'Unexpected machine record owner or DACL.' }
    return $key
}
function Test-Fields($key, $fields) {
    foreach ($name in $fields.Keys) {
        if ($key.GetValue($name) -cne $fields[$name] -or $key.GetValueKind($name) -ne 'String') {
            throw "The recorded $name does not match the held input."
        }
    }
}
try {
    Hold-Parents $source
    $original = Hold-File $source
    if ($original.Length -le 0 -or $original.Length -gt 4MB) { throw 'Unexpected original settings size.' }
    $sourceHash = Get-Digest $original
    if ($Mode -eq 'Backup') {
        Check-Old
        if ([Environment]::GetFolderPath('LocalApplicationData') -ine $userLocal) { throw 'Unexpected desktop LocalAppData.' }
        Hold-Parents $backupDir
        [void][IO.Directory]::CreateDirectory($backupDir)
        $held.Add([ServiceUpgradeNative]::Directory($backupDir))
        if (![IO.File]::Exists($backup)) {
            # Publish atomically. An interrupted or concurrent attempt never replaces a recovery copy.
            $tmp = Join-Path $backupDir ([Guid]::NewGuid().ToString('N') + '.tmp')
            $copy = [IO.File]::Open($tmp, 'CreateNew', 'ReadWrite', 'None')
            try {
                $original.CopyTo($copy); $copy.Flush($true)
                if ((Get-Digest $copy) -cne $sourceHash) { throw 'Recovery copy verification failed.' }
            } finally { $copy.Dispose() }
            [IO.File]::Move($tmp,$backup)
        }
    } else { Hold-Parents $backup }
    $saved = Hold-File $backup
    $owner = (Get-Acl -LiteralPath $backup).GetOwner([Security.Principal.SecurityIdentifier]).Value
    $id = [ServiceUpgradeNative]::Identity($original)
    $savedId = [ServiceUpgradeNative]::Identity($saved)
    if ($owner -ne $sid -or ($id -join ':') -eq ($savedId -join ':') -or (Get-Digest $saved) -cne $sourceHash) {
        throw 'A distinct, byte-identical recovery file owned by the standard account is required.'
    }
    if ($Mode -eq 'Backup') {
        [pscustomobject]@{userSid=$sid; sourceSha256=$sourceHash; sourceVolume=$id[0]; sourceFileId=$id[1]; recoveryFileId=$savedId[1]}
        return
    }

    $build = Join-Path ([Environment]::GetFolderPath('ProgramFiles')) 'IFW Service Trial\build'
    $receiptName = Join-Path $build 'build.json'
    Hold-Parents $receiptName
    # One SYSTEM client can advance or resume the protected record at a time.
    $held.Add([IO.File]::Open((Join-Path $build 'service-upgrade.lock'),'OpenOrCreate','ReadWrite','None'))
    $receipt = Hold-File $receiptName
    if ((Get-Digest $receipt) -cne $BuildReceiptSha256) { throw 'Unexpected native MSI build receipt.' }
    $facts = [IO.File]::ReadAllText($receiptName) | ConvertFrom-Json
    $installerName = Join-Path $build 'prototype.msi'
    $installer = Hold-File $installerName
    if ($facts.servicePredecessor -ne $old -or $facts.productCode -ne $new -or
        $facts.upgradeCode -ne ([guid]$family).ToString() -or $facts.sha256 -cne $facts.repeatedSha256 -or
        (Get-Digest $installer) -cne $facts.sha256) { throw 'Unexpected service upgrade MSI.' }
    $fields = [ordered]@{
        Predecessor=$old; Successor=$new; PackageCode=$facts.packageCode; UserSid=$sid
        SourceSha256=$sourceHash; SourceVolume=$id[0]; SourceFileId=$id[1]
        RecoveryVolume=$savedId[0]; RecoveryFileId=$savedId[1]; PackageSha256=$facts.sha256
    }
    $member = Get-FamilyMember
    if ($member -eq $old) {
        Check-Old
        $oldBin = Join-Path ([Environment]::GetFolderPath('ProgramFiles')) 'Immich Folder Watch\bin'
        $images = @(
            @('ImmichFolderWatch.Daemon.exe','{B62DF3D0-95F2-554E-A44C-C05C71721674}','882fe38d65fc5a2655e94448695690d9ab2342bcbfffc16d057e319738e8e8f5'),
            @('ImmichFolderWatch.Gui.exe','{12B3E29E-3C67-5E6B-A6EE-A97EAB881FCB}','237cce69147b5ab70986bd0e52d91cb8df92d94368b6d024e35081e8043ab6ff'),
            @('ImmichFolderWatch.Admin.exe','{FCDF2319-9CD3-5C4A-B21F-210AFD0A6456}','d0ace56a756be24080c99e4403e5d0a6718b9bc4dc2dc57f3b40e6d4a39554e9')
        )
        foreach ($image in $images) {
            $path = Join-Path $oldBin $image[0]
            if ([ServiceUpgradeNative]::Component($old,$image[1]) -ine $path) { throw 'Unexpected registered image path.' }
            if ((Get-Digest (Hold-File $path $true)) -cne $image[2]) { throw 'Unexpected installed service image.' }
        }
        Check-Old
        $proof = Open-ProtectedKey $machine $reg $proofAcl $true
        if ($proof.GetValue('Complete',0) -ne 0) { throw 'A completed service upgrade already exists.' }
        if ($proof.GetValue('Prepared',0) -eq 1) { Test-Fields $proof $fields }
        else {
            foreach ($name in $fields.Keys) { $proof.SetValue($name,$fields[$name],[Microsoft.Win32.RegistryValueKind]::String) }
            $proof.SetValue('Prepared',1,[Microsoft.Win32.RegistryValueKind]::DWord)
            $proof.Flush()
        }
        $gate = Open-ProtectedKey $proof 'Gate' $gateAcl $true
        $nonce = [guid]::NewGuid().ToString('N')
        $gate.SetValue('Nonce',$nonce,[Microsoft.Win32.RegistryValueKind]::String)
        $options = "IFW_SERVICE_NONCE=$nonce REBOOT=ReallySuppress"
        try {
            if ($Mode -eq 'Rollback') {
                $options += ' IFW_ROLLBACK=1'
                $log = Join-Path $build ('rollback-' + [guid]::NewGuid().ToString('N') + '.log')
                if ([ServiceUpgradeNative]::MsiEnableLog(0xffff,$log,2) -ne 0) { throw 'Cannot record the requested rollback.' }
            }
            [void][ServiceUpgradeNative]::MsiSetInternalUI(2,[IntPtr]::Zero)
            $exitCode = [ServiceUpgradeNative]::MsiInstallProduct($installerName,$options)
        } finally {
            if ($Mode -eq 'Rollback') { [void][ServiceUpgradeNative]::MsiEnableLog(0,$null,0) }
            $gate.DeleteValue('Nonce',$false)
        }
        if ($Mode -eq 'Rollback') {
            if ($exitCode -ne 1603) { throw "Expected rollback, got MSI result $exitCode." }
            $recorded = [IO.File]::ReadAllText($log)
            $removed = $recorded.IndexOf('RemoveExistingProducts. Return value 1.')
            $executed = $recorded.IndexOf('InstallExecute. Return value 1.', [Math]::Max(0,$removed))
            $failed = $recorded.IndexOf('Requested private service upgrade rollback after InstallExecute.', [Math]::Max(0,$executed))
            if ($removed -lt 0 -or $executed -lt $removed -or $failed -lt $executed) {
                throw 'Expected the intentional refusal after predecessor removal and InstallExecute.'
            }
            Check-Old
            [pscustomobject]@{msiExit=$exitCode; oldRegistered=$true; complete=$false; log=$log}
            return
        }
        if ($exitCode -notin 0,3010) { throw "Service upgrade failed with MSI result $exitCode." }
    } elseif ($member -eq $new -and $Mode -eq 'Commit') {
        $proof = Open-ProtectedKey $machine $reg $proofAcl $false
        $gate = Open-ProtectedKey $proof 'Gate' $gateAcl $false
        $gate.DeleteValue('Nonce',$false)
    } else { throw 'Unexpected installed product for this trial.' }
    if ($proof.GetValue('Prepared',0) -ne 1 -or $proof.GetValueKind('Prepared') -ne 'DWord') {
        throw 'Missing verified pre-upgrade record.'
    }
    Test-Fields $proof $fields
    if ((Get-FamilyMember) -ne $new -or [ServiceUpgradeNative]::Property($new,'PackageCode') -ne $facts.packageCode -or
        (Get-Service | Where-Object { $_.Name -eq 'ImmichFolderWatch' })) { throw 'Service upgrade did not commit.' }
    $proof.SetValue('Complete',1,[Microsoft.Win32.RegistryValueKind]::DWord)
    $proof.Flush()
    [pscustomobject]@{userSid=$sid; sourceSha256=$sourceHash; packageCode=$facts.packageCode; complete=$true}
} finally {
    for ($i=$held.Count-1; $i -ge 0; $i--) { $held[$i].Dispose() }
    $machine.Dispose()
    $current.Dispose()
}

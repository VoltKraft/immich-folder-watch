# Session zero services one pinned language capability on an offline disposable guest.
param([Parameter(Mandatory)][ValidateSet('Prepare','Restore')][string]$Action)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$WarningPreference = 'SilentlyContinue'
$runtime = 'C:\ifw-runtime'
$receipt = Join-Path $runtime 'product-ime-capability.json'
$feature = 'Language.Basic~~~ja-JP~0.0.1.0'
$cab = 'Microsoft-Windows-LanguageFeatures-Basic-ja-jp-Package~31bf3856ad364e35~amd64~~.cab'
$digest = '1e2f24108e78da689d1a7607110e9c5bd564ec35119ba5e5b754cb8e059a385a'
$session = (Get-Process -Id $PID).SessionId
if ($env:COMPUTERNAME -ine 'IFW-DESKTOP-QA' -or $env:PROCESSOR_ARCHITECTURE -cne 'AMD64' -or
    $env:GITHUB_ACTIONS -or $session -ne 0 -or
    [Security.Principal.WindowsIdentity]::GetCurrent().User.Value -ne 'S-1-5-18' -or
    -not (Get-CimInstance Win32_ComputerSystem).HypervisorPresent -or @(Get-NetAdapter).Count -ne 0 -or
    (Get-Volume -DriveLetter C).FileSystem -ne 'NTFS' -or (Get-Volume -DriveLetter C).FileSystemLabel -ne 'IFWDesktop') {
    throw 'Expected the isolated SYSTEM task on the disposable NTFS guest.'
}
$account = (Get-LocalUser -Name ifw-ui).SID
$system = [Security.Principal.SecurityIdentifier]'S-1-5-18'
$admins = [Security.Principal.SecurityIdentifier]'S-1-5-32-544'
$root = Get-Item -LiteralPath $runtime
if (-not $root.PSIsContainer -or ($root.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    throw 'Unsafe provisioning directory.'
}
$rights = [Security.AccessControl.FileSystemRights]'Write,Delete,DeleteSubdirectoriesAndFiles,ChangePermissions,TakeOwnership'
foreach ($rule in (Get-Acl -LiteralPath $runtime).GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])) {
    if ($rule.AccessControlType -eq 'Allow' -and ($rule.FileSystemRights -band $rights) -and
        $rule.IdentityReference.Value -notin @($system.Value,$admins.Value)) {
        throw 'Unexpected write access to the provisioning directory.'
    }
}
function Save-Servicing {
    $temporary = "$receipt.$([guid]::NewGuid()).tmp"
    [IO.File]::WriteAllText($temporary,($record | ConvertTo-Json -Compress),[Text.UTF8Encoding]::new($false))
    $acl = [Security.AccessControl.FileSecurity]::new()
    $acl.SetAccessRuleProtection($true,$false)
    foreach ($writer in @($system,$admins)) {
        $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($writer,'FullControl','Allow'))
    }
    $acl.AddAccessRule([Security.AccessControl.FileSystemAccessRule]::new($account,'Read','Allow'))
    [IO.File]::SetAccessControl($temporary,$acl)
    if (-not [IO.File]::Exists($receipt)) { [IO.File]::Move($temporary,$receipt); return }
    # The standard desktop polls this file with ReadAllText, briefly denying delete sharing.
    for ($attempt=1; $attempt -le 10; $attempt++) {
        try {
            [IO.File]::Replace($temporary,$receipt,[NullString]::Value)
            return
        } catch {
            if ($attempt -eq 10 -or ($_.Exception.GetBaseException().HResult -band 65535) -ne 32) { throw }
            Start-Sleep -Milliseconds 100
        }
    }
}
function Get-CapabilityState {
    return (Get-WindowsCapability -Online -Name $feature).State.ToString()
}
if ($Action -ceq 'Prepare') {
    if (Test-Path -LiteralPath $receipt) { throw 'A servicing record already exists.' }
    $media = @([IO.DriveInfo]::GetDrives() | Where-Object {
        $_.DriveType -eq 'CDRom' -and $_.IsReady -and $_.VolumeLabel -ceq 'IFWGUIJOB'
    })
    if ($media.Count -ne 1) { throw 'Missing unique IFWGUIJOB optical medium.' }
    $disc = $media[0].RootDirectory.FullName
    $job = Get-Content -Raw -LiteralPath (Join-Path $disc 'manifest.json') | ConvertFrom-Json
    $helperHash = (Get-FileHash -LiteralPath $PSCommandPath).Hash.ToLowerInvariant()
    $folder = Join-Path $disc 'LanguagesAndOptionalFeatures'
    $files = @(Get-ChildItem -Force -LiteralPath $folder)
    if ($job.mode -cne 'product-ime' -or $job.sourceRevision -cnotmatch '^[a-f0-9]{40}$' -or
        $job.files.'product_ime_capability.ps1' -cne $helperHash -or
        $files.Count -ne 1 -or $files[0].PSIsContainer -or $files[0].Name -ine $cab -or
        $files[0].Length -ne 60590466 -or (Get-FileHash -LiteralPath $files[0].FullName).Hash -ine $digest) {
        throw 'Expected only the verified Server 2025 x64 Japanese Basic Typing CAB.'
    }
    $state = Get-CapabilityState
    if ($state -cnotin @('Installed','NotPresent')) { throw 'Incomplete initial capability state.' }
    $record = [ordered]@{ sourceRevision=$job.sourceRevision; capability=$feature; cabSha256=$digest; helperSha256=$helperHash
        originalCapability=$state; state='preparing'; controllerSession=$session; system=$true
        addNeedsRestart=$false; removeNeedsRestart=$false; installedPackages=@(); finalCapability=$null }
    Save-Servicing
    if ($state -ceq 'NotPresent') {
        $change = Add-WindowsCapability -Online -Name $feature -Source $folder -LimitAccess
        $record.addNeedsRestart = [bool]$change.RestartNeeded
        Save-Servicing
        if ($record.addNeedsRestart) { throw 'Servicing requires a restart.' }
    }
    $record.installedPackages = @(Get-WindowsPackage -Online | Where-Object {
        $_.PackageName -like 'Microsoft-Windows-LanguageFeatures-Basic-ja-jp-Package~31bf3856ad364e35~amd64~~*' -and
        $_.PackageState -eq 'Installed'
    } | ForEach-Object PackageName)
    if ((Get-CapabilityState) -cne 'Installed' -or -not $record.installedPackages.Count) {
        throw 'Installed Japanese Basic Typing package unavailable.'
    }
    $record.state = 'ready'
} else {
    # Cleanup must not need the job disc or read anything supplied by the standard account.
    $record = Get-Content -LiteralPath $receipt -Raw | ConvertFrom-Json
    if ($record.capability -cne $feature -or $record.cabSha256 -cne $digest -or
        $record.originalCapability -cnotin @('NotPresent','Installed') -or
        $record.state -cnotin @('preparing','ready','restoring')) { throw 'Invalid original capability receipt.' }
    if ($record.originalCapability -ceq 'NotPresent' -and (Get-CapabilityState) -ceq 'Installed') {
        $change = Remove-WindowsCapability -Online -Name $feature
        $record.removeNeedsRestart = [bool]$change.RestartNeeded
    }
    $record.finalCapability = Get-CapabilityState
    $record.state = 'restoring'
    if (-not $record.removeNeedsRestart -and $record.finalCapability -ceq $record.originalCapability) {
        $record.state = 'restored'
    }
}
Save-Servicing
if ($record.state -ceq 'restoring') { throw 'Capability restoration incomplete.' }
$record | ConvertTo-Json -Compress

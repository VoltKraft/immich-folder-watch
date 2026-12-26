# The disposable machine's fixed provisioning task runs the protected offline builder and installer.
$ErrorActionPreference = 'Stop'
$runtime = 'C:\ifw-runtime'
$code = Join-Path $runtime 'prototype-msi'
$state = Join-Path $runtime 'msi-state'
if ($env:COMPUTERNAME -ine 'IFW-DESKTOP-QA' -or
    [Security.Principal.WindowsIdentity]::GetCurrent().User.Value -ne 'S-1-5-18' -or
    (Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'").VolumeName -cne 'IFWDesktop') {
    throw 'Expected the isolated Windows desktop provisioning identity.'
}
try {
    $prefix = ''
    if ([IO.File]::Exists((Join-Path $code 'prototype_msi_reboot.py')) -and [IO.Directory]::Exists($state)) {
        if (-not [IO.File]::Exists((Join-Path $state 'upgrade.json')) -or
            [IO.File]::Exists((Join-Path $state 'resume-started.json'))) {
            throw 'Unexpected installer resume phase.'
        }
        $prefix = 'resume-'
    } else {
        New-Item -Path $state -ItemType Directory -ErrorAction Stop | Out-Null
    }
    $python = Join-Path $runtime 'python.exe'
    $entry = Join-Path $code 'prototype_msi_system.py'
    if (-not ([IO.File]::Exists($python) -and [IO.File]::Exists($entry))) {
        throw 'Missing executable or script in the protected provisioning directory.'
    }
    $builder = if ([IO.File]::Exists((Join-Path $code 'candidate_msi_pair.py'))) {
        'candidate_msi_pair.py'
    } elseif ([IO.File]::Exists((Join-Path $code 'successor.msi'))) {
        'seal_client.py'
    } elseif ([IO.File]::Exists((Join-Path $code 'old.msi'))) {
        'build_event_update.py'
    } elseif ([IO.File]::Exists((Join-Path $code 'service-portable.json'))) {
        'service_migration_portable.py'
    } elseif ([IO.File]::Exists((Join-Path $code 'legacy-service.msi')) -and -not [IO.File]::Exists((Join-Path $code 'service-successor.json'))) {
        'service_migration.py'
    } else { 'build.py' }
    $start = [ordered]@{
        userSid=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value
        scriptSha256=(Get-FileHash -LiteralPath $entry).Hash.ToLowerInvariant()
        builderSha256=(Get-FileHash -LiteralPath (Join-Path $code $builder)).Hash.ToLowerInvariant()
        started=[DateTime]::UtcNow.ToString('o')
    }
    [IO.File]::WriteAllText((Join-Path $state ($prefix + 'started.json')), ($start | ConvertTo-Json -Compress))
    $run = Start-Process -FilePath $python -ArgumentList '-X','utf8','-IB',$entry -WorkingDirectory $code -Wait -PassThru `
        -RedirectStandardOutput (Join-Path $state ($prefix + 'task-output.log')) -RedirectStandardError (Join-Path $state ($prefix + 'task-error.log'))
    if ($run.ExitCode -ne 0) {
        $tail = (Get-Content -LiteralPath (Join-Path $state ($prefix + 'task-error.log')) -Tail 16) -join [Environment]::NewLine
        throw ('MSI provisioning Python exit ' + $run.ExitCode + ' ' + $tail)
    }
} catch {
    $caught = $_.Exception.Message
    [IO.File]::WriteAllText((Join-Path $runtime 'msi-task-error.txt'), $caught)
    throw
}

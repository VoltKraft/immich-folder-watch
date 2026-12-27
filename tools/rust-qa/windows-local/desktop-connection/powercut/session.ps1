# Runs under the limited interactive principal registered by provision.ps1.
$ErrorActionPreference = 'Stop'
$port = [IO.Ports.SerialPort]::new('COM1', 115200, 'None', 8, 'One')
$port.Open()
try {
    # Terminate any partial serial probe issued by Windows during boot.
    $port.WriteLine('')
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $principal = [Security.Principal.WindowsPrincipal]::new($id)
    $session = (Get-Process -Id $PID).SessionId
    if ($id.Name -ine 'IFW-DESKTOP-QA\ifw-ui' -or $session -eq 0 -or
        $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Expected the disposable standard account.'
    }
    $until = [DateTime]::UtcNow.AddSeconds(120)
    do {
        $shells = @(Get-Process explorer -ErrorAction SilentlyContinue | Where-Object SessionId -eq $session)
        $clean = [IO.File]::Exists('C:\ifw-runtime\session-clean')
        if ($shells -and $clean) { break }
        Start-Sleep 1
    } until ([DateTime]::UtcNow -gt $until)
    if (-not ($shells -and $clean)) { throw 'Explorer or setup cleanup unavailable.' }
    $media = @([IO.DriveInfo]::GetDrives() | Where-Object { $_.DriveType -eq 'CDRom' -and $_.IsReady })
    $tests = @($media | Where-Object VolumeLabel -eq 'IFWGUIJOB')
    $volume = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'"
    $os = Get-CimInstance Win32_OperatingSystem
    if ('IFWGUISEED' -in $media.VolumeLabel -or $tests.Count -ne 1 -or
        $volume.VolumeName -cne 'IFWDesktop' -or $volume.FileSystem -cne 'NTFS' -or
        -not (Get-CimInstance Win32_ComputerSystem).HypervisorPresent -or
        @(Get-NetAdapter -ErrorAction Stop).Count -ne 0 -or -not [Environment]::Is64BitProcess) {
        throw 'Expected the offline private NTFS guest and one test disc.'
    }
    $jobs = $tests[0].RootDirectory.FullName
    $manifest = Join-Path $jobs 'manifest.json'
    $job = Get-Content -Raw -LiteralPath $manifest | ConvertFrom-Json
    foreach ($entry in $job.files.PSObject.Properties) {
        if ((Get-FileHash -LiteralPath (Join-Path $jobs $entry.Name)).Hash -ine $entry.Value) {
            throw 'Unexpected observer file digest.'
        }
    }
    $env:IFW_TEST_BOOT = $os.LastBootUpTime.ToUniversalTime().ToString('o')
    $ready = @{user=$env:USERNAME; sid=$id.User.Value; session=$session; administrator=$false
               explorer=$shells[0].Id; edition=$os.Caption; ntBuild=$os.BuildNumber
               boot=$env:IFW_TEST_BOOT; stage=$job.stage; manifestSha256=(Get-FileHash $manifest).Hash.ToLowerInvariant()
               fs=$volume.FileSystem; label=$volume.VolumeName; volume=$volume.VolumeSerialNumber
               preparationMediumAbsent=$true; logonCleanup=$true; hasNetworkAdapter=$false}
    $port.WriteLine('IFW-DESKTOP READY ' + ($ready | ConvertTo-Json -Compress))
    $env:Path = 'C:\ifw-runtime;' + $env:Path
    Set-Location -LiteralPath 'C:\ifw-ui'
    & 'C:\ifw-runtime\python.exe' -IBu -X utf8 (Join-Path $jobs 'guest.py') | ForEach-Object {
        if ($_.Length -gt 131072) { throw 'Oversized test receipt.' }
        $port.WriteLine('IFW-DESKTOP OBSERVATION ' + $_)
    }
    if ($LASTEXITCODE -ne 0) { throw 'The cold boot observer failed.' }
} catch {
    $port.WriteLine('IFW-DESKTOP ERROR ' + $_.Exception.GetType().Name + ' at line ' + $_.InvocationInfo.ScriptLineNumber)
    throw
} finally {
    $port.Dispose()
}

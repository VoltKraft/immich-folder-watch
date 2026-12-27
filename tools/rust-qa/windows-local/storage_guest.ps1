# Standard-account task on the fresh Desktop Experience installation.
$ErrorActionPreference = 'Stop'
$port = [IO.Ports.SerialPort]::new('COM1', 115200, 'None', 8, 'One')
$port.Open()
try {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $admin = ([Security.Principal.WindowsPrincipal]::new($id)).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    $sessionId = (Get-Process -Id $PID).SessionId
    if ($admin -or $id.Name -ine 'IFW-QA25\ifw-ui' -or $sessionId -lt 1 -or @(Get-NetAdapter).Count) {
        throw 'Expected an offline standard account on IFW-QA25.'
    }
    $until = [DateTime]::UtcNow.AddSeconds(90)
    while (-not (Test-Path -LiteralPath 'C:\ifw-runtime\session-clean')) {
        if ([DateTime]::UtcNow -gt $until) { throw 'Sign-in cleanup timed out.' }
        Start-Sleep 1
    }
    $token = '@VOLUME_TOKEN@'
    $pin = '@INPUTS_SHA@'
    $media = @([IO.DriveInfo]::GetDrives() | Where-Object { $_.IsReady -and $_.DriveType -eq 'CDRom' })
    $dvd = @($media | Where-Object VolumeLabel -eq 'IFWCOLD')
    if ($dvd.Count -ne 1 -or 'IFWGUISEED' -in $media.VolumeLabel) { throw 'Unexpected DVD set.' }
    $out = @([IO.DriveInfo]::GetDrives() | Where-Object {
        $_.IsReady -and $_.DriveType -in @('Removable','Fixed') -and $_.VolumeLabel -eq 'IFWMSIBUILD' -and
        $_.DriveFormat -eq 'FAT' -and [IO.File]::ReadAllText((Join-Path $_.RootDirectory 'BOUND.ID')) -ceq $token
    })
    if ($out.Count -ne 1) { throw 'Expected one bound result disk.' }
    $vol = $out[0].RootDirectory
    $runner = Join-Path $dvd[0].RootDirectory 'runner.py'
    if ((Get-FileHash -LiteralPath $runner).Hash -ine '@RUNNER_SHA@') { throw 'Wrong storage launcher.' }
    $actor = @{username=$env:USERNAME; sid=$id.User.Value; session=$sessionId; administrator=$admin; token=$token;
               inputsSha256=$pin; host=$env:COMPUTERNAME; build=[Environment]::OSVersion.Version.Build}
    $port.WriteLine('IFW-COLD START ' + ($actor | ConvertTo-Json -Compress))
    $work = 'C:\ifw-ui'
    $trial = Start-Process -FilePath 'C:\ifw-runtime\python.exe' -WorkingDirectory $work -PassThru -WindowStyle Hidden -ArgumentList @(
        '-X','utf8','-IB',$runner,$pin
    ) -RedirectStandardOutput "$work\stdout.log" -RedirectStandardError "$work\stderr.log"
    $null = $trial.Handle
    $trial.WaitForExit()
    $trial.Refresh()
    if ($null -eq $trial.ExitCode) { throw 'Missing native storage exit status.' }
    $hashes = @{}
    foreach ($name in 'stdout.log','stderr.log','storage\storage.zip') {
        $path = Join-Path $work $name
        if (-not [IO.File]::Exists($path)) { continue }
        $file = [IO.Path]::GetFileName($path)
        $dest = Join-Path $vol $file
        [IO.File]::Copy($path,$dest,$false)
        $hash = (Get-FileHash -LiteralPath $path).Hash
        if ((Get-FileHash -LiteralPath $dest).Hash -ine $hash) { throw 'Return disk copy differed.' }
        $hashes[$file] = $hash.ToLowerInvariant()
    }
    $record = @{actor=$actor; exitCode=$trial.ExitCode; files=$hashes} | ConvertTo-Json -Depth 6 -Compress
    [IO.File]::WriteAllText((Join-Path $vol 'guest.json'),$record,[Text.UTF8Encoding]::new($false))
    $port.WriteLine('IFW-COLD FINISHED ' + $record)
} catch {
    $port.WriteLine('IFW-COLD ERROR ' + $_.Exception.Message)
    throw
} finally { $port.Close() }

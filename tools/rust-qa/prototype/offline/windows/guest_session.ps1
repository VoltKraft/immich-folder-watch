# Protected startup task in the synthetic standard user's interactive session.
$ErrorActionPreference = 'Stop'
$port = [IO.Ports.SerialPort]::new('COM1', 115200, 'None', 8, 'One')
$port.Open()
try {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $admin = ([Security.Principal.WindowsPrincipal]::new($id)).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    $sessionId = (Get-Process -Id $PID).SessionId
    if ($admin -or $env:USERNAME -ine 'ifw-ui' -or $sessionId -lt 1) { throw 'Expected the interactive standard account.' }
    $until = [DateTime]::UtcNow.AddSeconds(90)
    while (-not (Test-Path -LiteralPath 'C:\ifw-runtime\session-clean')) {
        if ([DateTime]::UtcNow -gt $until) { throw 'Standard sign-in cleanup timed out.' }
        Start-Sleep 1
    }
    $token = '@VOLUME_TOKEN@'
    $pin = '@INPUTS_SHA@'
    $bootstrap = '@MSI_BOOTSTRAP_SHA@'
    $label = if ($bootstrap) { 'IFWMSI' } else { 'IFWCOLD' }
    $media = @([IO.DriveInfo]::GetDrives() | Where-Object { $_.IsReady -and $_.DriveType -eq 'CDRom' })
    $dvd = @($media | Where-Object VolumeLabel -eq $label)
    if ($dvd.Count -ne 1 -or 'IFWGUISEED' -in $media.VolumeLabel) { throw 'Build or provisioning medium mismatch.' }
    $out = @([IO.DriveInfo]::GetDrives() | Where-Object {
        $_.IsReady -and $_.DriveType -in @('Removable','Fixed') -and $_.VolumeLabel -eq 'IFWMSIBUILD' -and
        $_.DriveFormat -eq 'FAT' -and [IO.File]::ReadAllText((Join-Path $_.RootDirectory 'BOUND.ID')) -ceq $token
    })
    if ($out.Count -ne 1) { throw 'The disposable output volume is missing.' }
    $vol = $out[0].RootDirectory
    $layout = 'C:\q\checkout-volume.json'
    if (Test-Path -LiteralPath $layout) {
        $mount = Get-Content -LiteralPath $layout -Raw | ConvertFrom-Json
        if ($mount.movedReturn -and $vol.Name -ne 'R:\') { throw 'The relocated bound output did not retain R: after restart.' }
    }
    $scope = @{username=$env:USERNAME; sid=$id.User.Value; session=$sessionId; administrator=$admin; token=$token;
               inputsSha256=$pin; edition=(Get-CimInstance Win32_OperatingSystem).Caption; build=[Environment]::OSVersion.Version.Build}
    if ($bootstrap) {
        $scope['mode'] = 'msi-only'
        $script = Join-Path $dvd[0].RootDirectory 'offline_msi.ps1'
        if ((Get-FileHash -LiteralPath $script).Hash -ine $bootstrap) { throw 'Unexpected MSI bootstrap.' }
    } else {
        $script = Join-Path $dvd[0].RootDirectory 'cold_build.ps1'
    }
    $port.WriteLine('IFW-COLD START ' + ($scope | ConvertTo-Json -Compress))
    $exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $build = Start-Process -FilePath $exe -PassThru -WindowStyle Hidden -ArgumentList @(
        '-NoProfile','-NonInteractive','-ExecutionPolicy','Bypass','-File',$script,'-InputsSha256',$pin,'-Work','C:\q\n'
    ) -RedirectStandardOutput 'C:\q\stdout.log' -RedirectStandardError 'C:\q\stderr.log'
    $nativeHandle = $build.Handle
    $watch = [Diagnostics.Stopwatch]::StartNew()
    while (-not $build.WaitForExit(30000)) {
        $tail = @(Get-Content 'C:\q\stderr.log' -Tail 1 -ErrorAction SilentlyContinue) -join ''
        if ($tail.Length -gt 220) { $tail = $tail.Substring(0,220) }
        $port.WriteLine('IFW-COLD PROGRESS ' + [int]$watch.Elapsed.TotalSeconds + ' ' + $tail)
    }
    $build.Refresh()
    if ($bootstrap) {
        $files = [ordered]@{
            'C:\q\stdout.log'='stdout.log'; 'C:\q\stderr.log'='stderr.log';
            'C:\q\n\rebuilt\prototype.msi'='prototype.msi'; 'C:\q\n\rebuilt\build.json'='build.json'
        }
    } else {
        $files = [ordered]@{
            'C:\q\stdout.log'='stdout.log'; 'C:\q\stderr.log'='stderr.log';
            'C:\q\n\result.json'='result.json'; 'C:\q\n\compiler-smoke.json'='smoke.json';
            'C:\q\n\build\sources.json'='sources.json'; 'C:\q\n\build\pe-comparison.json'='pe.json';
            'C:\q\n\build\coff.zip'='coff.zip';
            'C:\q\n\build\checkout.json'='checkout.json';
            'C:\q\n\build\programs\immich-folder-watch.exe'='desktop.exe';
            'C:\q\n\build\programs\immich-folder-watch-worker.exe'='worker.exe';
            'C:\q\n\build\programs\Start-Immich-Folder-Watch.exe'='starter.exe';
            'C:\q\n\build\programs\compiler.json'='desktop.json';
            'C:\q\n\build\programs\build.json'='worker.json';
            'C:\q\n\build\programs\launcher-compiler.json'='starter.json';
            'C:\q\n\portable\immich-folder-watch-windows-x64.zip'='portable.zip'
        }
    }
    # @CARGO_OUTPUTS@
    $hashes = @{}
    foreach ($item in $files.GetEnumerator()) {
        if (-not [IO.File]::Exists($item.Key)) { continue }
        $destination = Join-Path $vol $item.Value
        [IO.File]::Copy($item.Key,$destination,$false)
        $sourceHash = (Get-FileHash -LiteralPath $item.Key).Hash
        if ((Get-FileHash -LiteralPath $destination).Hash -ine $sourceHash) { throw 'Guest evidence copy differed.' }
        $hashes[$item.Value] = $sourceHash.ToLowerInvariant()
    }
    $result = @{actor=$scope; exitCode=$build.ExitCode; files=$hashes}
    $record = $result | ConvertTo-Json -Depth 6 -Compress
    [IO.File]::WriteAllText((Join-Path $vol 'guest.json'),$record,[Text.UTF8Encoding]::new($false))
    $port.WriteLine('IFW-COLD FINISHED ' + $record)
} catch {
    $port.WriteLine('IFW-COLD ERROR ' + $_.Exception.Message)
    throw
} finally { $port.Close() }

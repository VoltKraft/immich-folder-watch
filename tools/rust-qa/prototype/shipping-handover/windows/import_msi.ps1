# Remove or reinstall the pinned release exclusively in the disconnected test VM.
$ErrorActionPreference = 'Stop'
$port = [IO.Ports.SerialPort]::new('COM1', 115200)
$port.Open()
try {
    $manifest = Get-Content -Raw (Join-Path $PSScriptRoot manifest.json) | ConvertFrom-Json
    $stage = $manifest.stage
    $app = 'C:\Program Files\Immich Folder Watch\bin\ImmichFolderWatch.exe'
    $original = 'b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675'
    $msi = Join-Path $PSScriptRoot shipping.msi
    $hash = (Get-FileHash $msi).Hash.ToLowerInvariant()
    if ($env:COMPUTERNAME -ine 'IFW-QA25' -or $env:USERNAME -ine 'Administrator' -or
        @((Get-NetAdapter)).Count -ne 0 -or -not (Get-CimInstance Win32_ComputerSystem).HypervisorPresent -or
        $hash -cne '419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187' -or
        @(Get-Process ImmichFolderWatch,immich-folder-watch,immich-folder-watch-worker -ErrorAction SilentlyContinue).Count) {
        throw 'Missing isolated MSI test conditions.'
    }
    if ($stage -eq 'remove' -and (Get-FileHash $app).Hash -ieq $original) {
        $operation = '/x'
    } elseif ($stage -eq 'reinstall' -and -not (Test-Path -LiteralPath $app)) {
        $operation = '/i'
    } else { throw 'Unexpected installation state.' }
    $log = Join-Path $env:TEMP ("ifw-$stage-" + [Guid]::NewGuid().ToString() + '.log')
    $p = Start-Process msiexec.exe -PassThru -Wait -ArgumentList @($operation,('"'+$msi+'"'),'/qn','/norestart','/l*v',('"'+$log+'"'))
    if ($p.ExitCode -ne 0 -or ($stage -eq 'remove' -and (Test-Path -LiteralPath $app)) -or
        ($stage -eq 'reinstall' -and (Get-FileHash $app).Hash -ine $original)) { throw "MSI failed: $($p.ExitCode)" }
    $result = @{stage=$stage; msiSha256=$hash; exitCode=$p.ExitCode; logSha256=(Get-FileHash $log).Hash.ToLowerInvariant(); imagePresent=(Test-Path -LiteralPath $app)}
    $port.WriteLine('IFW-PROTOTYPE '+(@{status='passed';result=$result}|ConvertTo-Json -Compress))
} catch { $port.WriteLine('IFW-PROTOTYPE '+(@{status='failed';error=$_.Exception.Message}|ConvertTo-Json -Compress)) }
finally { $port.Dispose() }

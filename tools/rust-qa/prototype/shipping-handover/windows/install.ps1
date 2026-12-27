# Provision only the disconnected, disposable Server 2025 test machine.
$ErrorActionPreference = 'Stop'
$port = [IO.Ports.SerialPort]::new('COM1',115200)
$port.Open()
try {
    $local = 'C:\Program Files\IFW-Handover-QA'
    $app = 'C:\Program Files\Immich Folder Watch\bin\ImmichFolderWatch.exe'
    $package = Join-Path $PSScriptRoot 'shipping.msi'
    if ($env:COMPUTERNAME -ine 'IFW-QA25' -or $env:USERNAME -ine 'Administrator' -or
        @((Get-NetAdapter -ErrorAction Stop)).Count -gt 0 -or
        -not (Get-CimInstance Win32_ComputerSystem).HypervisorPresent -or (Test-Path $local) -or
        (Test-Path $app)) { throw 'Expected the empty isolated Windows fixture.' }
    $msi = (Get-FileHash $package).Hash.ToLowerInvariant()
    if ($msi -cne '419938c3fec0c113bf0f33dbf1a9bd4a6748df1e7930acb20fec5fc3f265a187') {
        throw 'Wrong 3.0.4 x64 release MSI.'
    }
    $null = New-Item -ItemType Directory -Path $local
    $log = Join-Path $local 'install.log'
    $installer = Start-Process msiexec.exe -Wait -PassThru -ArgumentList @('/i', ('"'+$package+'"'), '/qn', '/norestart', '/l*v', ('"'+$log+'"'))
    if ($installer.ExitCode -ne 0) { throw "MSI exit $($installer.ExitCode)." }
    $exe = (Get-FileHash $app).Hash.ToLowerInvariant()
    if ($exe -cne 'b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675') { throw 'Installed image mismatch.' }
    $sid = ([Security.Principal.NTAccount]::new($env:COMPUTERNAME,'ifw-test')).Translate([Security.Principal.SecurityIdentifier]).Value
    $receipt = [ordered]@{ msiSha256=$msi; exeSha256=$exe; sid=$sid; installExit=$installer.ExitCode
        authenticode=[string](Get-AuthenticodeSignature $package).Status; installLogSha256=(Get-FileHash $log).Hash.ToLowerInvariant() }
    $json = $receipt | ConvertTo-Json -Compress
    [IO.File]::WriteAllText((Join-Path $local 'installed.json'),$json)
    $port.WriteLine("IFW-INSTALL $json")
} catch { $port.WriteLine(('IFW-INSTALL '+(@{error=$_.Exception.Message}|ConvertTo-Json -Compress))) }
finally { $port.Dispose() }

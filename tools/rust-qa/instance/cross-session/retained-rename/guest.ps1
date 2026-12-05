$ErrorActionPreference = 'Stop'
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$admin = [Security.Principal.WindowsPrincipal]::new($identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if ($admin -or $identity.Name -ine 'IFW-QA25\ifw-test' -or $env:SESSIONNAME -ine 'Console') {
    throw 'Requires the dedicated ordinary Windows QA console'
}
$root = Join-Path $env:USERPROFILE ('ifw-rename-output-' + [Guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $root
$port = [IO.Ports.SerialPort]::new('COM1', 115200, 'None', 8, 'One')
$port.Open()
function Note([string]$text) { $port.WriteLine('IFW-SCALAR ' + $text) }
try {
    Note 'BEGIN retained NTFS rename comparison'
    $python = Join-Path $env:LOCALAPPDATA 'IFW-QA\tools-db1f126\python\python.exe'
    $hostInfo = [ordered]@{
        account = $identity.Name
        elevated = $admin
        session = $env:SESSIONNAME
        build = [Environment]::OSVersion.Version.ToString()
        pythonSha256 = (Get-FileHash -LiteralPath $python).Hash.ToLowerInvariant()
    }
    $proc = Start-Process -FilePath $python -ArgumentList @('-IB', "$PSScriptRoot\probe.py") -PassThru -Wait -NoNewWindow -RedirectStandardOutput "$root\observations.json" -RedirectStandardError "$root\stderr.txt"
    $hostInfo.exit = $proc.ExitCode
    $hostInfo | ConvertTo-Json | Set-Content -Encoding UTF8 "$root\host.json"
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $zip = "$root.zip"
    [IO.Compression.ZipFile]::CreateFromDirectory($root, $zip)
    $data = [IO.File]::ReadAllBytes($zip)
    Note ('ARCHIVE ' + $data.Length + ' ' + (Get-FileHash -LiteralPath $zip).Hash.ToLowerInvariant())
    $encoded = [Convert]::ToBase64String($data)
    for ($i = 0; $i -lt $encoded.Length; $i += 2048) {
        Note ('DATA ' + $encoded.Substring($i, [Math]::Min(2048, $encoded.Length - $i)))
    }
    Note 'END'
} catch {
    Note ('ERROR ' + $_.Exception.Message)
} finally {
    $port.Dispose()
}

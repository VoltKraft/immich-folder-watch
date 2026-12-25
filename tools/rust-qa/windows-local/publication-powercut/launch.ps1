$ErrorActionPreference = 'Stop'
$disc = $PSScriptRoot
$user = [Security.Principal.WindowsIdentity]::GetCurrent()
if ($user.Name -ine 'IFW-QA25\ifw-test' -or $env:SESSIONNAME -ine 'Console' -or ([Security.Principal.WindowsPrincipal]$user).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { throw 'Expected the private standard console' }
$port = [IO.Ports.SerialPort]::new('COM1',115200,'None',8,'One')
$port.Open()
$port.WriteLine('')
$failed = $false
try {
    $cfg = Get-Content "$disc\contract.json" -Raw | ConvertFrom-Json
    $mode, $phase = (Get-Content "$disc\phase.txt" -Raw).Trim().Split(' ')
    if ($cfg.root -cnotmatch '^C:\\Users\\ifw-test\\ws[0-9a-f]{10}\\s$' -or $mode -notin @('delete','wal') -or $phase -notin @('publish','recover')) {throw 'Invalid trial root or phase'}
    $parent = Split-Path $cfg.root
    $fixture = Join-Path $cfg.root 'rust\tests\fixtures\legacy\windows\sqlite'
    if ($phase -eq 'publish') {
        if (Test-Path $parent) {throw 'Fresh overlay expected'}
        $null = New-Item -ItemType Directory -Path $fixture -Force
        $null = New-Item -ItemType Directory -Path "$parent\dotnet"
        Copy-Item "$disc\insensitive.expected.json" $fixture
        if ((Get-FileHash "$disc\runtime.zip").Hash.ToLowerInvariant() -cne $cfg.runtime) {throw 'Changed runtime archive'}
        & tar.exe -xf "$disc\runtime.zip" -C "$parent\dotnet"
        if ($LASTEXITCODE) {throw 'Runtime expansion failed'}
    }
    $env:IFW_BOOT = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o')
    $env:IFW_ORACLE_EXPECT_ARCH = 'x64'
    $env:DOTNET_ROOT = "$parent\dotnet"
    $env:DOTNET_MULTILEVEL_LOOKUP = '0'
    $env:PYTHONIOENCODING = 'utf-8'
    $env:PYTHONUTF8 = '1'
    $py = "$env:LOCALAPPDATA\IFW-QA\tools-db1f126\python\python.exe"
    Set-Location -LiteralPath $cfg.root
    & $py -B -u "$disc\guest.py" $mode $phase | ForEach-Object { $port.WriteLine('IFW-NTFS ' + $_) }
    if ($LASTEXITCODE) {throw "Native observer exited $LASTEXITCODE"}
} catch {
    $failed = $true
    $port.WriteLine('IFW-NTFS ' + (@{event='error';detail=$_.ToString()} | ConvertTo-Json -Compress))
} finally {
    $port.Close()
}
if ($failed) { exit 1 }

# Run inside the independent offline x64 guest. InputsSha256 is supplied by the host.
param([Parameter(Mandatory=$true)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$InputsSha256,
      [Parameter(Mandatory=$true)][string]$Work)
$ErrorActionPreference = 'Stop'
if (-not [Environment]::Is64BitProcess -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') { throw 'Expected native Windows x64.' }
if (Test-Path -LiteralPath $Work) { throw 'Choose an empty new build directory.' }
$binding = Join-Path $PSScriptRoot 'inputs.json'
if ((Get-FileHash -LiteralPath $binding).Hash -ine $InputsSha256) { throw 'Unexpected DVD receipt.' }
$inputs = Get-Content -LiteralPath $binding -Raw | ConvertFrom-Json
foreach ($name in @('cold_build.ps1','cold_build.py','coff_inputs.py','python.zip','sources.tar','tools.zip')) {
    if ((Get-FileHash -LiteralPath (Join-Path $PSScriptRoot $name)).Hash -ine $inputs.files.$name) {
        throw "Changed DVD input: $name"
    }
}
$up = @(Get-NetAdapter -Physical -ErrorAction Stop | Where-Object { $_.Status -eq 'Up' })
if ($up.Count) { throw 'Disconnect the virtual network adapter before the build.' }
$workDir = (New-Item $Work -ItemType Directory).FullName
$python = Join-Path $workDir 'python'
Expand-Archive -LiteralPath (Join-Path $PSScriptRoot 'python.zip') -DestinationPath $python
# The official embeddable distribution suppresses each script's normal import
# directory via its _pth file. Enable the normal CLI layout in this private copy.
Rename-Item -LiteralPath (Join-Path $python 'python313._pth') -NewName 'python313._pth.original'
$env:PYTHONHOME = $python
$env:PYTHONPATH = ''
& (Join-Path $python 'python.exe') -B (Join-Path $PSScriptRoot 'cold_build.py') $workDir
exit $LASTEXITCODE

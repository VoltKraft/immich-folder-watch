# Run from the read-only private input disc. Check this script on the host first.
param([Parameter(Mandatory)][ValidatePattern('^[0-9a-fA-F]{64}$')][string]$InputsSha256,
      [Parameter(Mandatory)][string]$Work)
$ErrorActionPreference = 'Stop'
if (-not [Environment]::Is64BitProcess -or $env:PROCESSOR_ARCHITECTURE -ne 'AMD64') {
    throw 'Expected native Windows x64.'
}
if ((Test-Path -LiteralPath $Work) -or (Get-NetAdapter -ErrorAction Stop | Where-Object Status -eq 'Up')) {
    throw 'Use an offline guest and a new work directory.'
}
$manifest = Join-Path $PSScriptRoot 'inputs.json'
if ((Get-FileHash -LiteralPath $manifest).Hash -ine $InputsSha256) { throw 'Unexpected input manifest.' }
$inputs = Get-Content -LiteralPath $manifest -Raw | ConvertFrom-Json
foreach ($item in $inputs.files.PSObject.Properties) {
    $file = Join-Path $PSScriptRoot $item.Name
    if ((Get-FileHash -LiteralPath $file).Hash -ine $item.Value) { throw "Changed input $file" }
}
$root = (New-Item $Work -ItemType Directory).FullName
$python = Join-Path $root 'python'
Expand-Archive -LiteralPath (Join-Path $PSScriptRoot 'python.zip') -DestinationPath $python
Rename-Item -LiteralPath (Join-Path $python 'python313._pth') -NewName 'python313._pth.original'
$env:PYTHONHOME = $python
$env:PYTHONPATH = ''
& (Join-Path $python 'python.exe') -B (Join-Path $PSScriptRoot 'offline_msi.py') --rebuild $root
exit $LASTEXITCODE

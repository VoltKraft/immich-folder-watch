if (-not [Environment]::Is64BitProcess) { throw "Use 64-bit PowerShell." }
$ErrorActionPreference = 'Stop'
$record = Get-Content -LiteralPath .\build.json -Raw | ConvertFrom-Json
if ($record.revision -ne 'bc7b7918849bf5d16f182fd3b583315599b774b5' -or
    $record.productCode -ne '{45F87F4C-C3F7-57F7-9932-0888A23BA479}' -or
    $record.version -ne '0.2.2335' -or $record.architecture -ne 'x64') {
    throw 'Unexpected installer receipt'
}
$installed = Join-Path $env:ProgramFiles 'Immich Folder Watch Rust Prototype'
$expected = @($record.files.PSObject.Properties)
if ($expected.Count -ne 11) { throw 'Incomplete file inventory' }
foreach ($entry in $expected) {
    $file = Join-Path $installed $entry.Name
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $entry.Value) {
        throw "Unexpected file content in $file"
    }
}
$shared = Join-Path $env:CommonProgramFiles 'Immich Folder Watch'
$dll = Join-Path $shared $record.eventMessages.name
if ((Get-FileHash -LiteralPath $dll -Algorithm SHA256).Hash -ne $record.eventMessages.sha256) {
    throw 'Unexpected event message library'
}
'All twelve installed files match the verified build receipt.'

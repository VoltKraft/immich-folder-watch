if (-not [Environment]::Is64BitProcess) { throw "Use 64-bit PowerShell." }
$ErrorActionPreference = 'Stop'
$record = Get-Content -LiteralPath .\build.json -Raw | ConvertFrom-Json
if ($record.revision -ne '0caf81653c615fa148419f7e68d19b46aa8a39ba' -or
    $record.productCode -ne '{C1A1C6DC-69ED-5D00-96D3-C984B0DDA976}' -or
    $record.sdkSha256 -ne 'e34cf0f5c7b5d8f9e48558d4e7145a3faf42698dc822e4dc392685cc82448938' -or
    $record.sourceBinder.host -ne 'x64' -or
    $record.sourceBinder.compilerSha256 -ne 'bd135c4886493bde562374afea559c5d19fbe5fd5d7dcfccb1d9622926bfa903' -or
    $record.version -ne '0.2.2495' -or $record.architecture -ne 'x64') {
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
Add-Type -AssemblyName System.IO.Compression.FileSystem
$credits = @{
    'repository/rust/audit/notices/pxfm-credits.txt' = 'e34eb34dd9f9c7c5d76fa45443a39a89b209a22d0201aa26007d1e1fb4fec8e8'
    'repository/rust/audit/notices/vello-credits.txt' = 'ef11e0e5e9647ebbb86aa4ab0780621750965ecdf7f8c3e23ff9d385f633b574'
}
$notices = [IO.Compression.ZipFile]::OpenRead((Join-Path $installed 'third-party-notices.zip'))
try {
    foreach ($name in $credits.Keys) {
        $items = @($notices.Entries | Where-Object { $_.FullName -eq $name })
        if ($items.Count -ne 1 -or $items[0].FullName -cne $name) {
            throw "Missing or ambiguous installed attribution for $name"
        }
        $stream = $items[0].Open()
        try {
            if ((Get-FileHash -InputStream $stream -Algorithm SHA256).Hash -ne $credits[$name]) {
                throw "Changed installed attribution for $name"
            }
        } finally { $stream.Dispose() }
    }
} finally { $notices.Dispose() }
'All twelve installed files match the verified build receipt.'

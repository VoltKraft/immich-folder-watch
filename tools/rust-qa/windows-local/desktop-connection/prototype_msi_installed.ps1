if (-not [Environment]::Is64BitProcess) { throw "Use 64-bit PowerShell." }
$ErrorActionPreference = 'Stop'
$record = Get-Content -LiteralPath .\build.json -Raw | ConvertFrom-Json
if ($record.revision -ne '35097ab0763ca096a4f72f31693caed26507bf6c' -or
    $record.productCode -ne '{F1C88DA4-F61B-577C-8FC6-FE87C4E0C8BC}' -or
    $record.sdkSha256 -ne 'e34cf0f5c7b5d8f9e48558d4e7145a3faf42698dc822e4dc392685cc82448938' -or
    $record.sourceBinder.host -ne 'x64' -or
    $record.applicationTarget -ne 'x86_64-pc-windows-gnullvm' -or
    $record.sourceBinder.compilerSha256 -ne 'bd135c4886493bde562374afea559c5d19fbe5fd5d7dcfccb1d9622926bfa903' -or
    $record.version -ne '0.2.2511' -or $record.architecture -ne 'x64') {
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
    'repository/docs/rust/windows-division-notice.txt' = '98f5cf62d06475ed574207a73c0abafd645e37dcec46eb810b25d6ad1c71465c'
    'repository/rust/audit/notices/rust-runtime-credits.txt' = '255666dd04fbb2f5549d820ce947ca808b3a89a0ce45910049b66bbb273735e3'
    'repository/rust/audit/notices/native-supplement.md' = '0b941eb4ca6a7058b557598a8aa4682bfbcf65c3f5dbbd775460daa15119c419'
    'repository/rust/audit/notices/mingw-w64-COPYING.MinGW-w64-runtime.txt' = '1db8da07b436c68833c0673ffee3d9fcb2526047f3820b81661865dfedc79a1f'
    'repository/rust/audit/notices/mingw-w64-COPYING' = '99a69660981156c21336fdb5661f89341b013c94e4bf9e1c7467b4745718397f'
    'repository/rust/audit/notices/mingw-w64-DISCLAIMER' = '039ed6b4f31bb7fb97e733170b58cc435335352e4745734fcfd113877fdaf340'
    'repository/rust/audit/notices/mingw-w64-DISCLAIMER.PD' = '87f33608570312a0f2a9745edcb2527275df813b13982e8c3b3f893d88a4141a'
    'repository/rust/audit/notices/mingw-w64-credits.txt' = '5ac099477f676dfe026931bc126040f532dfec38cd1a0eaa0552758289573f49'
    'repository/tools/rust-qa/portal-reference/LICENSE.upstream-LGPL-2.1.txt' = '5749785c8bdefafcb5d798270ed0a967036fe2ca63dcedade1627565dfef81d2'
    'repository/rust/audit/notices/llvm-23.1.8-libunwind-LICENSE.TXT' = 'b5efebcaca80879234098e52d1725e6d9eb8fb96a19fce625d39184b705f7b6d'
    'repository/rust/audit/notices/llvm-23.1.8-clang-LICENSE.TXT' = 'ebcd9bbf783a73d05c53ba4d586b8d5813dcdf3bbec50265860ccc885e606f47'
    'repository/rust/audit/notices/pxfm-credits.txt' = 'e34eb34dd9f9c7c5d76fa45443a39a89b209a22d0201aa26007d1e1fb4fec8e8'
    'repository/rust/audit/notices/vello-credits.txt' = 'ef11e0e5e9647ebbb86aa4ab0780621750965ecdf7f8c3e23ff9d385f633b574'
}
$notices = [IO.Compression.ZipFile]::OpenRead((Join-Path $installed 'third-party-notices.zip'))
try {
    function Get-CreditEntry([string]$name) {
        $items = @($notices.Entries | Where-Object { $_.FullName.Replace('\', '/') -eq $name })
        if ($items.Count -ne 1 -or $items[0].FullName -cne $name) {
            throw "Missing or ambiguous installed attribution for $name"
        }
        return $items[0]
    }
    $index = Get-CreditEntry 'NOTICE.txt'
    $reader = [IO.StreamReader]::new($index.Open())
    try {
        $division = 'repository/docs/rust/windows-division-notice.txt'
        $lines = @($reader.ReadToEnd() -split '\r?\n' | Where-Object { $_.Replace('\', '/') -eq $division })
        if ($lines.Count -ne 1 -or $lines[0] -cne $division) {
            throw 'Missing or ambiguous installed attribution in NOTICE.txt'
        }
    } finally { $reader.Dispose() }
    foreach ($name in $credits.Keys) {
        $stream = (Get-CreditEntry $name).Open()
        try {
            if ((Get-FileHash -InputStream $stream -Algorithm SHA256).Hash -ne $credits[$name]) {
                throw "Changed installed attribution for $name"
            }
        } finally { $stream.Dispose() }
    }
} finally { $notices.Dispose() }
'All twelve installed files match the verified build receipt.'

if (-not [Environment]::Is64BitProcess) { throw "Use 64-bit PowerShell." }
$ErrorActionPreference = 'Stop'
function Assert-DirectItem([string]$path, [bool]$directory = $false) {
    $item = Get-Item -LiteralPath $path -Force
    if ($item.PSIsContainer -ne $directory -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
        throw "Unexpected type or linked path at $path"
    }
}
Assert-DirectItem .\prototype.msi
Assert-DirectItem .\build.json
if ((Get-FileHash -LiteralPath .\prototype.msi).Hash -ne 'ea46cf2f49b6ba6db53ab561aaaa81f4d3d0571d4f0177fcb2d274a463755eff' -or
    (Get-FileHash -LiteralPath .\build.json).Hash -ne '052ddd22895152515ad2541beef7595b7d8b589d46747d838280600ce735c75c') {
    throw 'Unexpected installer input'
}
$record = Get-Content -LiteralPath .\build.json -Raw | ConvertFrom-Json
if ($record.revision -ne 'e2845a6cfe4b4f342c2170cfa41317ab2933a243' -or
    $record.productCode -ne '{A47BC22C-DF79-5202-9C06-FBFCF36AE8DD}' -or
    $record.sdkSha256 -ne '2e82a559aa68abc79d296e0640f0c284ca95f887e24b5356b80d9a4e451e9ce0' -or
    $record.sourceBinder.host -ne 'x64' -or
    $record.PSObject.Properties.Name -contains 'utilSha256' -or
    @($record.sourceBinder.PSObject.Properties).Count -ne 5 -or
    $record.sourceBinder.creator -cne 'WiX Dev Build (6.0.2.0)' -or
    $record.sourceBinder.sourceSha256 -ne '9490a024f2da5140605b87d8a9415e54029f4f2a5d4c7820fdd064a2ee80dd30' -or
    $record.sourceBinder.generatorSha256 -ne '53d3398cb0d43bb597f7cdb1630f43ae87f15d2263e743ba36c4642ac9a21e01' -or
    $record.processGuard.revision -ne $record.revision -or
    $record.processGuard.sha256 -ne '89c249c0f7ae67db9c6d8d1ad84c306a115d2d69895a46e29a4b82e0f3483657' -or
    $record.processGuard.repeatedSha256 -ne $record.processGuard.sha256 -or
    $record.processGuard.importBuilderSha256 -ne '793e2a744bf8b89dfdb07452c9f5915554cfd346835d4951b2b3ec138badac8d' -or
    $record.processGuard.PSObject.Properties.Name -contains 'sdkImportLibrarySha256' -or
    @($record.processGuard.generatedImportSha256.PSObject.Properties).Count -ne 2 -or
    $record.processGuard.generatedImportSha256.'kernel32.dll' -ne 'c1d8938bd0d25552b90fc6658fa7f62ee4526ceb868617828b3f46ef9555011b' -or
    $record.processGuard.generatedImportSha256.'msi.dll' -ne '0604b3c73a69239a1e69189653edf28c4d3b3ccbf6af850587b0ddb415a7917f' -or
    (@($record.processGuard.imports.'msi.dll') -join ',') -cne 'MsiSetPropertyW' -or
    $record.templateSha256 -ne '9d7e9556451fb2d85b1f70559f46e5a073a7f0eea12332a46d62dc80903e8a53' -or
    $record.applicationTarget -ne 'x86_64-pc-windows-gnullvm' -or
    $record.sourceBinder.compilerSha256 -ne 'a4f739ab7144cf1c420dcf3d2c377ea992fedfb72f0abb6b535bd537c5bb6b94' -or
    $record.version -ne '0.2.2526' -or $record.architecture -ne 'x64') {
    throw 'Unexpected installer receipt'
}
$installed = Join-Path $env:ProgramFiles 'Immich Folder Watch Rust Prototype'
Assert-DirectItem $installed $true
$expected = @($record.files.PSObject.Properties)
$actual = @(Get-ChildItem -LiteralPath $installed -Force)
if ($expected.Count -ne 11 -or $actual.Count -ne 11) { throw 'Unexpected file inventory' }
foreach ($entry in $expected) {
    if ($actual.Name -cnotcontains $entry.Name) { throw 'Unexpected file inventory' }
    $file = Join-Path $installed $entry.Name
    Assert-DirectItem $file
    if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $entry.Value) {
        throw "Unexpected file content in $file"
    }
}
$shared = Join-Path $env:CommonProgramFiles 'Immich Folder Watch'
Assert-DirectItem $shared $true
$dll = Join-Path $shared $record.eventMessages.name
Assert-DirectItem $dll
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

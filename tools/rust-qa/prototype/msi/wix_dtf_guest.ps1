# Only run on the disconnected Windows x64 test VM. No installation.
param([Parameter(Mandatory)][string]$Image)
$ErrorActionPreference = 'Stop'
if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT -or
    $env:PROCESSOR_ARCHITECTURE -ne 'AMD64' -or ![Environment]::Is64BitProcess) {
    throw 'Expected Windows x64'
}
if (Get-NetAdapter -IncludeHidden -ErrorAction Stop | Where-Object Status -eq 'Up') {
    throw 'Expected a disconnected guest'
}
if ((Get-FileHash -LiteralPath $Image).Hash -ne '15bc73a9b4bc4ecc88fdc296b009570c10308947e9c41522edd7dd6b1d3235df') {
    throw 'Unexpected DTF image'
}
$assembly = [Reflection.Assembly]::LoadFile($Image)
$installer = $assembly.GetType('WixToolset.Dtf.WindowsInstaller.Installer', $true)
$messages = $installer.GetMethod('GetMessageFromModule', [Reflection.BindingFlags]'NonPublic,Static')
$systemFile = Join-Path ([Environment]::SystemDirectory) 'msimsg.dll'
if (!(Test-Path -LiteralPath $systemFile -PathType Leaf)) { throw 'Missing system message module' }
$available = 0
foreach ($number in 1303, 2864, 65534) {
    foreach ($language in 'de-DE', 'en-US') {
        $culture = [Globalization.CultureInfo]::GetCultureInfo($language)
        $expected = $messages.Invoke($null, [object[]]@($systemFile, $number, $culture))
        $actual = $installer::GetErrorMessage($number, $culture)
        if (![object]::Equals($actual, $expected)) { throw 'System message fallback mismatch' }
        if ($actual) { $available++ }
    }
}
$invalid = Join-Path (Split-Path -Parent $Image) ('invalid-' + [Guid]::NewGuid().ToString('N') + '.msi')
$stream = [IO.File]::Open($invalid, 'CreateNew', 'Write', 'None')
try { $stream.WriteByte(0) } finally { $stream.Dispose() }
$database = $assembly.GetType('WixToolset.Dtf.WindowsInstaller.Database', $true)
$failed = $false
try {
    $db = $database::new($invalid)
    $db.Dispose()
} catch {
    $failure = $_.Exception.GetBaseException()
    if (!($assembly.GetType('WixToolset.Dtf.WindowsInstaller.InstallerException', $true).IsInstanceOfType($failure))) { throw }
    if ([string]::IsNullOrWhiteSpace($failure.Message)) { throw 'Empty error description' }
    $failed = $true
}
if (!$failed) { throw 'Invalid database accepted' }
[pscustomobject]@{ hostVersion = $PSVersionTable.PSVersion.ToString()
    lookups = 6; available = $available; rejected = $failed } | ConvertTo-Json -Compress

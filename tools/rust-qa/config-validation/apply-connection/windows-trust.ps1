# Operate on one newly generated public certificate in the disposable user's root store.
param(
    [Parameter(Mandatory)] [ValidateSet('absent','add','present','remove')] [string] $Operation,
    [Parameter(Mandatory)] [string] $CertificatePath,
    [Parameter(Mandatory)] [ValidatePattern('^[a-fA-F0-9]{64}$')] [string] $ExpectedSha256
)
$ErrorActionPreference = 'Stop'
$bytes = [IO.File]::ReadAllBytes($CertificatePath)
$sha = [Security.Cryptography.SHA256]::Create()
try {
    $digest = [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-', '')
} finally {
    $sha.Dispose()
}
if ($digest -ne $ExpectedSha256) { throw 'The fixture certificate digest changed.' }
$cert = [Security.Cryptography.X509Certificates.X509Certificate2]::new($bytes)
$store = [Security.Cryptography.X509Certificates.X509Store]::new('Root','CurrentUser')
try {
    if ($cert.HasPrivateKey -or $cert.Subject -ne 'CN=RW02-ca' -or
        [Convert]::ToBase64String($cert.RawData) -cne [Convert]::ToBase64String($bytes)) {
        throw 'Expected the new public DER certificate.'
    }
    if ($Operation -eq 'add') {
        $now = [DateTime]::UtcNow
        if ($cert.NotBefore.ToUniversalTime() -gt $now -or $cert.NotAfter.ToUniversalTime() -lt $now -or
            $cert.NotAfter.ToUniversalTime() -gt $now.AddHours(25)) { throw 'Expected a current one-day fixture CA.' }
    }
    $flags = if ($Operation -in @('add','remove')) { 'ReadWrite,OpenExistingOnly' } else { 'ReadOnly,OpenExistingOnly' }
    $store.Open([Security.Cryptography.X509Certificates.OpenFlags]$flags)
    $entries = $store.Certificates.Find('FindByThumbprint', $cert.Thumbprint, $false)
    if ($entries.Count -gt 1) { throw 'Ambiguous fixture certificate in CurrentUser/Root.' }
    if ($entries.Count -eq 1 -and ($entries[0].HasPrivateKey -or
        [Convert]::ToBase64String($entries[0].RawData) -cne [Convert]::ToBase64String($bytes))) {
        throw 'The existing certificate does not match the public fixture.'
    }
    if ($Operation -in @('absent','add') -and $entries.Count -ne 0) { throw 'The new fixture certificate already exists.' }
    if ($Operation -eq 'present' -and $entries.Count -ne 1) { throw 'Imported fixture certificate not found.' }
    if ($Operation -eq 'add') { $store.Add($cert) }
    if ($Operation -eq 'remove' -and $entries.Count -eq 1) { $store.Remove($entries[0]) }
} finally {
    $store.Close()
    $cert.Dispose()
}

$ErrorActionPreference = 'Stop'
$logon = 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon'
foreach ($name in 'DefaultPassword','AutoLogonCount') {
    if ($name -in (Get-Item $logon).GetValueNames()) {
        Remove-ItemProperty $logon -Name $name
    }
}
Set-ItemProperty $logon AutoAdminLogon '0'
foreach ($answer in 'Panther\unattend.xml','Panther\unattend\unattend.xml','System32\Sysprep\unattend.xml') {
    $path = Join-Path $env:SystemRoot $answer
    if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Force }
}
New-Item 'C:\ifw-runtime\session-clean' -ItemType File -Force | Out-Null

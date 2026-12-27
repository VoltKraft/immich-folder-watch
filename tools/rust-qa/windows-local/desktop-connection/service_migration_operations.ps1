param([ValidateSet('Backup','Rollback','Commit')][string]$Mode,[string]$Receipt)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$helper=Join-Path $PSScriptRoot 'service_upgrade.ps1'
if ($Mode -eq 'Backup') { $result=& $helper -Mode Backup }
else { $result=& $helper -Mode $Mode -BuildReceiptSha256 $Receipt }
$result | ConvertTo-Json -Compress -Depth 4

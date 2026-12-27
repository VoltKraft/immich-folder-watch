$ErrorActionPreference = 'Stop'
$root = 'C:\ifw-core-work'
$runtime = 'C:\ifw-core-runtime'
$pythonZip = Join-Path $PSScriptRoot 'python.zip'
if ((Get-FileHash $pythonZip).Hash -ne '9e35319bffedab8b36ad44d8f377cb4f1733bcec257a0b6d04d94f01486ddb38') {
    throw 'Unexpected Python runtime archive.'
}
New-Item $runtime, $root -ItemType Directory -Force | Out-Null
Expand-Archive -LiteralPath $pythonZip -DestinationPath $runtime -Force
Copy-Item (Join-Path $PSScriptRoot 'run_worker.ps1') $runtime -Force
$finishScript = Join-Path $PSScriptRoot 'finish.ps1'
Start-Process -FilePath "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -WindowStyle Hidden -ArgumentList ('-NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File "' + $finishScript + '"')
icacls $root /grant '*S-1-5-19:(OI)(CI)M' | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Could not grant access to the private test directory.' }
$principal = New-ScheduledTaskPrincipal -UserId 'S-1-5-19' -LogonType ServiceAccount -RunLevel Limited
$action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoLogo -NoProfile -ExecutionPolicy Bypass -File C:\ifw-core-runtime\run_worker.ps1'
Register-ScheduledTask -TaskName 'IFWCoreWorker' -Action $action -Principal $principal -Trigger (New-ScheduledTaskTrigger -AtStartup) -Force | Out-Null
Start-ScheduledTask -TaskName 'IFWCoreWorker'

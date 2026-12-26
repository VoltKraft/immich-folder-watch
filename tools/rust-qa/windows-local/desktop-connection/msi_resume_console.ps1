# Read-only observer disc, running as the existing disposable desktop account.
param([Parameter(Mandatory)]$Ready, [Parameter(Mandatory)]$Port)
$ErrorActionPreference = 'Stop'
$before = 'C:\ifw-ui\msi-reboot-before.json'
$marker = 'C:\ifw-ui\msi-reboot-ready'
$upgrade = 'C:\ifw-runtime\msi-state\upgrade.json'
$resume = [IO.File]::Exists($before)
if ($resume) {
    $old = Get-Content -Raw -LiteralPath $upgrade | ConvertFrom-Json
    if ($old.exitCode -ne 3010 -or $old.boot -ge $Ready.boot) { throw 'Unconfirmed Windows restart.' }
} elseif ([IO.File]::Exists($upgrade) -or [IO.File]::Exists($marker)) {
    throw 'Unexpected previous MSI state.'
}
$script = Join-Path $PSScriptRoot 'prototype_msi_reboot_user.py'
$output = if ($resume) { 'C:\ifw-ui\result-1.json' } else { $before }
if ([IO.File]::Exists($output)) { throw 'The MSI observation already exists.' }
$editor = Join-Path $env:ProgramW6432 'Immich Folder Watch Rust Prototype\immich-folder-watch.exe'
$native = [Diagnostics.ProcessStartInfo]::new()
$native.FileName = 'C:\ifw-runtime\python.exe'
$native.Arguments = '-X utf8 -IB "'+$script+'" "'+$editor+'" --output "'+$output+'"'
if ($resume) { $native.Arguments += ' --resume' }
$native.WorkingDirectory = 'C:\ifw-ui'
$native.UseShellExecute = $false
$native.RedirectStandardOutput = $true
$native.RedirectStandardError = $true
$process = [Diagnostics.Process]::Start($native)
$stdout = $process.StandardOutput.ReadToEndAsync()
$stderr = $process.StandardError.ReadToEndAsync()
if (-not $process.WaitForExit(1500000)) { throw 'MSI restart observer timed out.' }
if ($process.ExitCode) {
    $message = $stderr.GetAwaiter().GetResult()
    throw ('MSI restart observer failed: ' + $message.Substring([Math]::Max(0,$message.Length-3500)))
}
$bytes = [IO.File]::ReadAllBytes($output)
if ($bytes.Length -gt 131072) { throw 'Unexpected MSI restart result length.' }
if ($resume) {
    $Port.WriteLine('IFW-DESKTOP RESULT ' + [Convert]::ToBase64String($bytes))
    return
}
$report = [Text.Encoding]::UTF8.GetString($bytes) | ConvertFrom-Json
$old = Get-Content -Raw -LiteralPath $upgrade | ConvertFrom-Json
$Port.WriteLine('IFW-DESKTOP MSI-REBOOT ' + [Convert]::ToBase64String($bytes))
if ($report.msiReboot -ne $true -or $report.phase -cne 'before' -or
    $report.restartRequired -ne $true -or $old.exitCode -ne 3010 -or
    $report.stages.upgrade.exitCode -ne 3010 -or $old.boot -ne $Ready.boot -or
    $report.stages.upgrade.boot -ne $Ready.boot) { return }
$Port.Close()
# Only the protected SYSTEM task can decide to restart the guest.
[IO.File]::Open($marker,[IO.FileMode]::CreateNew).Dispose()

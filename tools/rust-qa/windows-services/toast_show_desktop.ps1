# Invoke the public Explorer operation once after the source-bound native observer authorizes this exact state.
param([Parameter(Mandatory)][ValidateSet('show','restore')][string]$Action, [Parameter(Mandatory)][string]$Python)
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_REPOSITORY -cne 'VoltKraft/immich-folder-watch' -or $env:GITHUB_REF -cne 'refs/heads/rewrite/rust' -or
    $env:GITHUB_WORKFLOW -cne 'Rust Windows ARM64 notification with Show Desktop' -or $env:GITHUB_JOB -cne 'observe' -or
    $env:RUNNER_ENVIRONMENT -cne 'github-hosted' -or $env:RUNNER_ARCH -cne 'ARM64' -or
    $env:IFW_QA_TOAST_ELIGIBILITY -cne 'show-desktop' -or $env:IFW_QA_TOAST_POLICY -cne 'permitted') {
    throw 'The Show Desktop action requires its dedicated disposable ARM64 console.'
}
$shell = New-Object -ComObject Shell.Application
try {
    & $Python -B (Join-Path $PSScriptRoot 'toast_show_desktop.py') --arm $Action
    if ($LASTEXITCODE -ne 0) { throw 'The observer withheld the Shell action.' }
    $shell.ToggleDesktop()
} finally {
    [void][Runtime.InteropServices.Marshal]::FinalReleaseComObject($shell)
}

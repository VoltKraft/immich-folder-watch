# Session zero owns the optional feature. The standard desktop can
# request cleanup, never select an input file or a servicing command.
$ErrorActionPreference = 'Stop'
if ($PSScriptRoot -ine 'C:\ifw-runtime' -or
    [Security.Principal.WindowsIdentity]::GetCurrent().User.Value -ne 'S-1-5-18' -or
    $env:COMPUTERNAME -ine 'IFW-DESKTOP-QA' -or (Get-Process -Id $PID).SessionId -ne 0) {
    throw 'Expected the disposable IME guest system task.'
}
$helper = Join-Path $PSScriptRoot 'product_ime_capability.ps1'
$receipt = Join-Path $PSScriptRoot 'product-ime-capability.json'
function Service-InputMethod($action) {
    $lines = @(& "$PSHOME\powershell.exe" -NoLogo -NoProfile -NonInteractive -ExecutionPolicy Bypass -File $helper -Action $action)
    if ($LASTEXITCODE -ne 0 -or $lines.Count -ne 1) { throw "IME servicing failed during $action." }
    return ($lines[0] | ConvertFrom-Json)
}
$phase = 'Prepare'
try {
    try {
        $record = Service-InputMethod 'Prepare'
        if ($record.state -cne 'ready') { throw 'Japanese input is unavailable.' }
        $until = (Get-Date).AddSeconds(540)
        while (-not [IO.File]::Exists('C:\ifw-ui\ime-complete')) {
            if ((Get-Date) -ge $until) { throw 'The desktop did not request IME cleanup.' }
            Start-Sleep 1
        }
    } finally {
        if ([IO.File]::Exists($receipt)) {
            $phase = 'Restore'
            $restored = Service-InputMethod 'Restore'
            if ($restored.state -cne 'restored') { throw 'Japanese input cleanup failed.' }
        }
    }
    [IO.File]::WriteAllText((Join-Path $PSScriptRoot 'ime-finished'), 'restored')
} catch {
    [IO.File]::WriteAllText((Join-Path $PSScriptRoot 'ime-failed'), $phase)
    throw
}

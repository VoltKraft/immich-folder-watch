$ErrorActionPreference = 'Stop'
$port = [IO.Ports.SerialPort]::new('COM1', 115200, 'None', 8, 'One')
$port.Open()
try {
    $py = "$env:LOCALAPPDATA\IFW-QA\tools-db1f126\python\python.exe"
    if ((Get-FileHash -Algorithm SHA256 $py).Hash.ToLowerInvariant() -cne '7c2fc2b303a4ee3cc14cc17b47bc6e8bca98c78792edd123b846a560da44b203') { throw 'Unexpected guest Python' }
    $env:IFW_TEST_BOOT = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o')
    $port.WriteLine('')
    & $py -IBu "$PSScriptRoot\tools\rust-qa\prototype\shipping-handover\windows\powercut_guest.py" | ForEach-Object { $port.WriteLine('IFW-POWER ' + $_) }
    if ($LASTEXITCODE) { throw "Guest observer exited $LASTEXITCODE" }
} catch {
    $port.WriteLine('IFW-POWER ' + (@{event='error'; error=$_.Exception.Message} | ConvertTo-Json -Compress))
} finally {
    $port.Dispose()
}

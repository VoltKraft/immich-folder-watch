# The host can request just one operation through this private serial channel.
$ErrorActionPreference = 'Stop'
$port = [IO.Ports.SerialPort]::new('COM2', 115200, 'None', 8, 'One')
$port.Open()
try {
    while ($port.ReadLine().Trim() -cne 'IFW-CORE SHUTDOWN') {}
    $port.WriteLine('IFW-CORE SHUTDOWN RECEIVED')
    & "$env:SystemRoot\System32\shutdown.exe" /s /t 0
    if ($LASTEXITCODE -ne 0) { throw 'Windows rejected shutdown.' }
} finally {
    $port.Close()
}

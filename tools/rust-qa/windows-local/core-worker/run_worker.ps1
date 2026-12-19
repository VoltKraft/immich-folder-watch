$ErrorActionPreference = 'Stop'
$root = 'C:\ifw-core-work'
$runtime = 'C:\ifw-core-runtime'
$env:TEMP = $root
$env:TMP = $root
$env:PATH = "$runtime;$env:PATH"
Set-Location $root
$sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
if ($sid -ne 'S-1-5-19') { throw 'Unexpected test account.' }
$port = [IO.Ports.SerialPort]::new('COM1', 115200, 'None', 8, 'One')
$port.Open()
try {
    $port.WriteLine('IFW-CORE READY ' + $sid + ' ' + [Environment]::OSVersion.Version)
    $completed = @{}
    while ($true) {
        foreach ($drive in [IO.DriveInfo]::GetDrives()) {
            if ($drive.DriveType -ne [IO.DriveType]::CDRom -or !$drive.IsReady -or $drive.VolumeLabel -ne 'IFWCORETEST') { continue }
            $id = (Get-Content -Raw (Join-Path $drive.RootDirectory 'job-id.txt')).Trim()
            if ($id -cnotmatch '^[a-f0-9]{64}$') { throw 'Invalid job identifier.' }
            if ($completed.ContainsKey($id)) { continue }
            $completed[$id] = $true
            $port.WriteLine('IFW-CORE START ' + $id)
            $info = [Diagnostics.ProcessStartInfo]::new()
            $info.FileName = Join-Path $runtime 'python.exe'
            $info.Arguments = '-X utf8 -IB "' + (Join-Path $drive.RootDirectory 'run_cases.py') + '"'
            $info.WorkingDirectory = $root
            $info.UseShellExecute = $false
            $info.RedirectStandardOutput = $true
            $info.RedirectStandardError = $true
            $child = [Diagnostics.Process]::Start($info)
            $err = $child.StandardError.ReadToEndAsync()
            while ($null -ne ($line = $child.StandardOutput.ReadLine())) { $port.WriteLine($line) }
            $child.WaitForExit()
            $stderr = $err.GetAwaiter().GetResult()
            if ($stderr) { $port.WriteLine($stderr) }
            $port.WriteLine('IFW-CORE EXIT ' + $id + ' ' + $child.ExitCode)
            $child.Dispose()
        }
        Start-Sleep 2
    }
} catch {
    $port.WriteLine('IFW-CORE ERROR ' + $_.Exception.Message)
    throw
} finally {
    $port.Close()
}

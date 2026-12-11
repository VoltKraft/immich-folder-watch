# Called once in the private guest, before the normal provisioning reboot.
function Send-CheckoutSetupError([string]$line) {
    $serial = [IO.Ports.SerialPort]::new('COM1', 115200, 'None', 8, 'One')
    try {
        $serial.Open()
        $serial.WriteLine($line)
    } finally { $serial.Dispose() }
}

function Initialize-HostedCheckout {
    $ErrorActionPreference = 'Stop'
    try {
        Set-HostedCheckoutVolume
        $seeds = @(Get-Volume -FileSystemLabel IFWGUISEED -ErrorAction Stop)
        if ($seeds.Count -ne 1 -or -not $seeds[0].DriveLetter) { throw 'Cannot locate the provisioning DVD after assigning D.' }
        return ([string]$seeds[0].DriveLetter + ':\')
    } catch {
        # The regular provisioning listener has not opened COM1 yet.
        $reason = ($_.Exception.Message -replace '[\x00-\x1f\x7f]', ' ').Trim()
        if ($reason.Length -gt 220) { $reason = $reason.Substring(0, 220) }
        Send-CheckoutSetupError ('IFW-DESKTOP ERROR checkout-layout ' + $reason)
        throw
    }
}

function Set-HostedCheckoutVolume {
    $ErrorActionPreference = 'Stop'
    $os = Get-Partition -DriveLetter C
    if ($os.DiskNumber -ne 0 -or $os.PartitionNumber -ne 3) { throw 'Unexpected system partition.' }
    $part = Get-Partition -DiskNumber 0 -PartitionNumber 4
    $target = Get-Volume -Partition $part
    if ($part.IsBoot -or $part.IsSystem -or $target.FileSystemLabel -cne 'IFWCHECKOUT' -or
        $target.FileSystem -ne 'NTFS' -or $target.UniqueId -eq (Get-Volume -Partition $os).UniqueId) {
        throw 'Missing dedicated checkout partition on the disposable OS disk.'
    }
    if ($target.DriveLetter -ne 'D') {
        $occupied = Get-CimInstance Win32_Volume -Filter "DriveLetter = 'D:'"
        if ($occupied) {
            $labels = @('SSS_X64FREE_DE-DE_DV9','IFWCOLD','IFWGUISEED')
            if ($occupied.DriveType -ne 5 -or $occupied.Label -notin $labels -or
                (Get-CimInstance Win32_Volume -Filter "DriveLetter = 'R:'")) {
                throw 'D is occupied by a volume other than one of the pinned optical inputs.'
            }
            Set-CimInstance -InputObject $occupied -Property @{DriveLetter='R:'} -ErrorAction Stop | Out-Null
        }
        if ($target.DriveLetter) {
            Set-Partition -DiskNumber 0 -PartitionNumber 4 -NewDriveLetter D -ErrorAction Stop
        } else {
            Add-PartitionAccessPath -DiskNumber 0 -PartitionNumber 4 -AccessPath 'D:\' -ErrorAction Stop
        }
    }
    $verified = Get-Partition -DriveLetter D
    $volume = Get-Volume -Partition $verified
    if ($verified.DiskNumber -ne 0 -or $verified.PartitionNumber -ne 4 -or $volume.UniqueId -ne $target.UniqueId) {
        throw 'D does not identify the new native partition.'
    }
    # Thirteen archived vendor files exceed MAX_PATH at the longer hosted root.
    # Set this only on the newly installed guest before its provisioning reboot.
    $fileSystemKey = 'HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem'
    New-ItemProperty -LiteralPath $fileSystemKey -Name LongPathsEnabled -PropertyType DWord -Value 1 -Force | Out-Null
    if ((Get-ItemPropertyValue -LiteralPath $fileSystemKey -Name LongPathsEnabled) -ne 1) {
        throw 'The archived paths require Win32 long-path support.'
    }
    if (Test-Path -LiteralPath 'D:\a') { throw 'The D checkout parent must be new.' }
    $parent = New-Item 'D:\a\immich-folder-watch' -ItemType Directory -Force
    $account = Get-LocalUser -Name ifw-ui
    & icacls.exe $parent.FullName /grant ('*'+$account.SID.Value+':(OI)(CI)M') | Out-Null
    if ($LASTEXITCODE) { throw 'Cannot prepare the private standard-user checkout parent.' }
    @{disk=$verified.DiskNumber; osPartition=$os.PartitionNumber; checkoutPartition=$verified.PartitionNumber;
      letter=[string]$verified.DriveLetter; fileSystem=$volume.FileSystem; volumeLabel=$volume.FileSystemLabel;
      differentPhysicalVolumes=($volume.UniqueId -ne (Get-Volume -Partition $os).UniqueId)
    } | ConvertTo-Json | Set-Content -Encoding Ascii -LiteralPath 'C:\q\checkout-volume.json'
}

# Called once in the private guest, before the normal provisioning reboot.
function Write-CheckoutSetupLine([string]$line) {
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
        Write-CheckoutSetupLine ('IFW-DESKTOP ERROR checkout-layout ' + $reason)
        throw
    }
}

function Get-CheckoutVolume {
    # Query the native volume GUID, type and filesystem independently of the
    # Storage module's formatted view of partitions during the first logon.
    $all = @(Get-CimInstance Win32_Volume -Filter "Label = 'IFWCHECKOUT'")
    if ($all.Count -ne 1) { throw "Expected one IFWCHECKOUT volume, found $($all.Count)." }
    $volume = $all[0]
    if ($volume.DriveType -ne 3 -or $volume.FileSystem -ne 'NTFS' -or
        $volume.Label -cne 'IFWCHECKOUT' -or -not $volume.DeviceID) {
        throw "Unexpected checkout volume type=$($volume.DriveType), fs=$($volume.FileSystem), label=$($volume.Label)."
    }
    return $volume
}

function Set-HostedCheckoutVolume {
    $ErrorActionPreference = 'Stop'
    $os = Get-Partition -DriveLetter C
    if ($os.DiskNumber -ne 0 -or $os.PartitionNumber -ne 3) { throw 'Unexpected system partition.' }
    $partitions = @(Get-Partition -DiskNumber 0)
    $volumes = @(Get-CimInstance Win32_Volume)
    $layout = foreach ($part in $partitions) {
        $seen = @($volumes | Where-Object { $part.AccessPaths -contains $_.DeviceID })
        @{number=$part.PartitionNumber; sizeMiB=[int]($part.Size / 1MB); type=$part.GptType;
          boot=$part.IsBoot; system=$part.IsSystem; label=($seen.Label -join ',');
          fs=($seen.FileSystem -join ','); letter=($seen.DriveLetter -join ',')}
    }
    Write-CheckoutSetupLine ('IFW-COLD LAYOUT ' + (ConvertTo-Json -InputObject @($layout) -Compress))
    $part = Get-Partition -DiskNumber 0 -PartitionNumber 4
    if ($part.IsBoot -or $part.IsSystem -or $part.Size -ne 8GB -or
        [guid]$part.GptType -ne [guid]'ebd0a0a2-b9e5-4433-87c0-68b6b72699c7') {
        throw "Unexpected data partition: size=$($part.Size), GPT=$($part.GptType), boot=$($part.IsBoot), system=$($part.IsSystem)."
    }
    $target = Get-CheckoutVolume
    if ($part.AccessPaths -notcontains $target.DeviceID -or $os.AccessPaths -contains $target.DeviceID) {
        throw 'Checkout volume GUID is not bound exclusively to the 8-GiB data partition.'
    }
    if ($target.DriveLetter -ne 'D:') {
        $occupied = Get-CimInstance Win32_Volume -Filter "DriveLetter = 'D:'"
        if ($occupied) {
            $labels = @('SSS_X64FREE_DE-DE_DV9','IFWCOLD','IFWGUISEED')
            if ($occupied.DriveType -ne 5 -or $occupied.Label -notin $labels -or
                (Get-CimInstance Win32_Volume -Filter "DriveLetter = 'R:'")) {
                throw "D is occupied by unexpected volume type=$($occupied.DriveType), label=$($occupied.Label)."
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
    $volume = Get-CheckoutVolume
    if ($verified.DiskNumber -ne 0 -or $verified.PartitionNumber -ne 4 -or $volume.DriveLetter -ne 'D:' -or
        $volume.DeviceID -ne $target.DeviceID -or $verified.AccessPaths -notcontains $volume.DeviceID) {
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
      letter=[string]$verified.DriveLetter; fileSystem=$volume.FileSystem; volumeLabel=$volume.Label;
      differentPhysicalVolumes=($os.AccessPaths -notcontains $volume.DeviceID)
    } | ConvertTo-Json | Set-Content -Encoding Ascii -LiteralPath 'C:\q\checkout-volume.json'
}

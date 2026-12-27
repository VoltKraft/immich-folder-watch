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

function Assert-CheckoutReturn($Volume, [string]$Letter, [string]$ExpectedId, [string]$Binding) {
    # The 160 MiB FAT16 test disk has 40915 complete 4096-byte data clusters.
    if ($Volume.DriveLetter -ne $Letter -or $Volume.DriveType -ne 2 -or
        $Volume.Label -cne 'IFWMSIBUILD' -or $Volume.FileSystem -ne 'FAT' -or
        $Volume.Capacity -notin @(167587840, 167772160) -or $Volume.DeviceID -ne $ExpectedId -or
        $Volume.DeviceID -notmatch '^\\\\\?\\Volume\{[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}\}\\$') {
        throw "Unexpected return device at $Letter type=$($Volume.DriveType), fs=$($Volume.FileSystem), label=$($Volume.Label), bytes=$($Volume.Capacity)."
    }
    $marker = Get-Content -LiteralPath ($Letter + '\BOUND.ID') -Raw -Encoding Ascii -ErrorAction Stop
    if ($Binding -cnotmatch '^[a-f0-9]{48}$' -or $marker -cne $Binding) {
        throw "The return volume at $Letter is not bound to this installation."
    }
}

function Move-CheckoutReturn($Volume) {
    $id = $Volume.DeviceID
    $binding = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'BOUND.ID') -Raw -Encoding Ascii
    Assert-CheckoutReturn $Volume 'D:' $id $binding
    if (Get-CimInstance Win32_Volume -Filter "DriveLetter = 'R:'") { throw 'The target R: is already occupied.' }
    # Keep the filesystem mounted. Only the two drive-letter mount points change.
    & mountvol.exe 'D:\' /D | Out-Null
    if ($LASTEXITCODE) { throw "Cannot release the bound return drive letter, exit $LASTEXITCODE." }
    & mountvol.exe 'R:\' $id | Out-Null
    if ($LASTEXITCODE) {
        $errorCode = $LASTEXITCODE
        & mountvol.exe 'D:\' $id | Out-Null
        throw "Cannot assign R: to the bound return volume, exit $errorCode. Restore exit $LASTEXITCODE."
    }
    $until = [DateTime]::UtcNow.AddSeconds(12)
    do {
        $moved = Get-CimInstance Win32_Volume -Filter "DriveLetter = 'R:'"
        $old = Get-CimInstance Win32_Volume -Filter "DriveLetter = 'D:'"
        if ($moved -and -not $old) { break }
        Start-Sleep -Milliseconds 250
    } while ([DateTime]::UtcNow -lt $until)
    if ($old -or -not $moved) { throw 'Return mount change did not complete.' }
    Assert-CheckoutReturn $moved 'R:' $id $binding
    Write-CheckoutSetupLine ('IFW-COLD RETURN ' + (@{from='D:';to='R:';device=$id;
        bytes=$moved.Capacity;fileSystem=$moved.FileSystem;bindingVerified=$true} | ConvertTo-Json -Compress))
}

function Move-CheckoutOccupant($Volume) {
    if ($Volume.DriveType -ne 5) {
        Move-CheckoutReturn $Volume
        return $true
    }
    $labels = @('SSS_X64FREE_DE-DE_DV9','IFWCOLD','IFWGUISEED')
    if ($Volume.DriveLetter -ne 'D:' -or $Volume.Label -cnotin $labels) {
        throw 'D is occupied by an unexpected optical volume.'
    }
    if (Get-CimInstance Win32_Volume -Filter "DriveLetter = 'R:'") { throw 'The target R: is already occupied.' }
    Set-CimInstance -InputObject $Volume -Property @{DriveLetter='R:'} -ErrorAction Stop | Out-Null
    return $false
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
    $movedReturn = $false
    if ($target.DriveLetter -ne 'D:') {
        $occupied = Get-CimInstance Win32_Volume -Filter "DriveLetter = 'D:'"
        if ($occupied) { $movedReturn = Move-CheckoutOccupant $occupied }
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
      movedReturn=$movedReturn;
      letter=[string]$verified.DriveLetter; fileSystem=$volume.FileSystem; volumeLabel=$volume.Label;
      differentPhysicalVolumes=($os.AccessPaths -notcontains $volume.DeviceID)
    } | ConvertTo-Json | Set-Content -Encoding Ascii -LiteralPath 'C:\q\checkout-volume.json'
}

# Exercise the guest functions with simulated volumes and no native mount tools.
$ErrorActionPreference = 'Stop'
if (-not $IsLinux) { throw 'Run this simulation on the Linux test host.' }
. (Join-Path $PSScriptRoot 'guest_checkout_layout.ps1')
$env:PATH = ''

function Write-CheckoutSetupLine([string]$line) { $script:report = $line }

function Get-Content($LiteralPath, [switch]$Raw, $Encoding, $ErrorAction) {
    if ($case -eq 'before' -and $LiteralPath -eq 'D:\BOUND.ID') { return 'b' * 48 }
    if ($case -eq 'after' -and $LiteralPath -eq 'R:\BOUND.ID') { return 'c' * 48 }
    return 'a' * 48
}

function Get-CimInstance($ClassName, $Filter) {
    if ($Filter -like "*'R:'" -and ($case -eq 'busy' -or $volume.DriveLetter -eq 'R:')) { return $volume }
}

function Set-CimInstance($InputObject, $Property, $ErrorAction) {
    $script:ops += 'DVD'
    if ($InputObject.DriveLetter -ne 'D:' -or $Property.DriveLetter -ne 'R:') {
        throw 'Unexpected optical drive move'
    }
    $InputObject.DriveLetter = $Property.DriveLetter
}

function mountvol.exe($point, $target) {
    $script:ops += $point
    $global:LASTEXITCODE = 0
    if ($target -eq '/D') { $volume.DriveLetter = ''; return }
    if ($target -ne $id) { throw 'Unexpected volume GUID' }
    if ($case -eq 'rollback' -and $point -eq 'R:\') { $global:LASTEXITCODE = 1; return }
    $volume.DriveLetter = $point.Substring(0,2)
    if ($case -eq 'replaced') { $volume.DeviceID = 'other' }
}

$id = '\\?\Volume{5d3d7760-4af7-4e44-8cca-403d530b0175}\'
foreach ($case in @('data','full','before','after','wrong-size','wrong-fs','fixed','wrong-label','busy','replaced','rollback')) {
    $script:ops = @()
    $script:report = ''
    $volume = [pscustomobject]@{
        DriveLetter='D:'; DeviceID=$id; DriveType=2; FileSystem='FAT'; Label='IFWMSIBUILD'; Capacity=167587840
    }
    switch ($case) {
        full { $volume.Capacity = 167772160 }
        'wrong-size' { $volume.Capacity = 167587839 }
        'wrong-fs' { $volume.FileSystem = 'NTFS' }
        fixed { $volume.DriveType = 3 }
        'wrong-label' { $volume.Label = 'other' }
    }
    $moved = $null
    try { $moved = Move-CheckoutOccupant $volume } catch { $errorMessage = $_.Exception.Message }
    $positive = $case -in @('data','full')
    if (($moved -eq $true) -ne $positive -or ($report -like 'IFW-COLD RETURN *') -ne $positive) {
        throw "$case produced an unexpected return verdict $errorMessage"
    }
    if (-not $positive -and $null -ne $moved) { throw "Expected a refusal for $case" }
    $expected = if ($case -eq 'rollback') { 'D:\R:\D:\' }
                elseif ($positive -or $case -in @('replaced','after')) { 'D:\R:\' } else { '' }
    if (($ops -join '') -ne $expected) { throw "Unexpected mount operation for $case" }
}

foreach ($case in @('SSS_X64FREE_DE-DE_DV9','IFWCOLD','IFWGUISEED','foreign','busy')) {
    $script:ops = @()
    $volume = [pscustomobject]@{DriveLetter='D:'; DriveType=5; Label=$case; DeviceID=$id}
    if ($case -eq 'busy') { $volume.Label = 'IFWCOLD' }
    $moved = $null
    try { $moved = Move-CheckoutOccupant $volume } catch { $errorMessage = $_.Exception.Message }
    if ($case -in @('foreign','busy')) {
        if ($null -ne $moved -or $ops.Count) { throw "Expected a refusal for DVD $case" }
    } elseif ($moved -ne $false -or ($ops -join '') -ne 'DVD' -or $volume.DriveLetter -ne 'R:') {
        throw "Expected the known DVD on R: $case $errorMessage"
    }
}

# Session zero owns just the temporary share and its immutable probe. No user payload runs here.
param([Parameter(Mandatory)][ValidatePattern('^[0-9a-f]{32}$')][string]$Nonce)
$ErrorActionPreference = 'Stop'
$runtime = 'C:\ifw-runtime'
if ($env:COMPUTERNAME -ine 'IFW-DESKTOP-QA' -or $PSScriptRoot -ine $runtime -or
    [Security.Principal.WindowsIdentity]::GetCurrent().User.Value -ne 'S-1-5-18' -or
    (Get-Process -Id $PID).SessionId -ne 0) { throw 'Expected the disposable SMB controller.' }

function Write-Receipt([string]$Phase, $Data) {
    $target = Join-Path $runtime ('smb-' + $Phase + '.json')
    [IO.File]::WriteAllText(($target + '.tmp'), ($Data | ConvertTo-Json -Depth 4 -Compress))
    [IO.File]::Move(($target + '.tmp'), $target)
}

function Get-EventStatus([xml]$Record) {
    # Never copy rendered text, arbitrary event properties or the XML into the receipt.
    foreach ($field in $Record.Event.EventData.Data) {
        if ($field -isnot [Xml.XmlElement] -or
            $field.GetAttribute('Name') -notin @('Status','NtStatus','ErrorCode','Win32Error','StatusCode')) { continue }
        $text = $field.InnerText
        if ($text -match '^0x[0-9a-f]{1,8}$') { return [Convert]::ToUInt32($text.Substring(2),16) }
        if ($text -match '^-?[0-9]{1,10}$') {
            $number = [long]$text
            if ($number -ge -2147483648 -and $number -le 4294967295) {
                if ($number -lt 0) { return ($number + 4294967296) }
                return $number
            }
        }
    }
    return $null
}

function Get-LocalSmbEvents([string]$Channel, [DateTime]$Since, [DateTime]$Until) {
    $reader = $null
    try {
        $from = $Since.ToUniversalTime().ToString('o')
        $to = $Until.ToUniversalTime().ToString('o')
        $filter = "*[System[TimeCreated[@SystemTime >= '$from' and @SystemTime <= '$to']]]"
        $query = [Diagnostics.Eventing.Reader.EventLogQuery]::new(
            ('Microsoft-Windows-SMB' + $Channel),[Diagnostics.Eventing.Reader.PathType]::LogName,$filter)
        $query.ReverseDirection = $true
        $reader = [Diagnostics.Eventing.Reader.EventLogReader]::new($query)
        $rows = @()
        for ($i = 0; $i -lt 4; $i++) {
            $record = $reader.ReadEvent([TimeSpan]::FromMilliseconds(250))
            if (-not $record) { break }
            try {
                $status = $null
                try { $status = Get-EventStatus ([xml]$record.ToXml()) } catch {}
                $rows += @{id=[int]$record.Id; status=$status}
            } finally { $record.Dispose() }
        }
        return ,$rows
    } catch { return $null }
    finally { if ($reader) { $reader.Dispose() } }
}

function Get-Readiness([DateTime]$Since, [DateTime]$Until) {
    $facts = @{clientService=$null; serverService=$null; ipv4Loopback=$null; ipv6Loopback=$null;
               ipv4Listener=$null; ipv6Listener=$null}
    try { $facts.clientService = [int](Get-Service -Name LanmanWorkstation).Status } catch {}
    try { $facts.serverService = [int](Get-Service -Name LanmanServer).Status } catch {}
    # Read the local interface and listener tables without resolving a name or opening a socket.
    try {
        $addresses = @([Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() |
            Where-Object { $_.NetworkInterfaceType -eq 'Loopback' -and $_.OperationalStatus -eq 'Up' } |
            ForEach-Object { $_.GetIPProperties().UnicastAddresses } | ForEach-Object { $_.Address })
        $facts.ipv4Loopback = $addresses -contains [Net.IPAddress]::Loopback
        $facts.ipv6Loopback = $addresses -contains [Net.IPAddress]::IPv6Loopback
    } catch {}
    try {
        $tables = [Net.NetworkInformation.IPGlobalProperties]::GetIPGlobalProperties()
        $bound = @($tables.GetActiveTcpListeners() | Where-Object Port -eq 445 | ForEach-Object { $_.Address })
        $facts.ipv4Listener = ($bound -contains [Net.IPAddress]::Any -or $bound -contains [Net.IPAddress]::Loopback)
        $facts.ipv6Listener = ($bound -contains [Net.IPAddress]::IPv6Any -or $bound -contains [Net.IPAddress]::IPv6Loopback)
    } catch {}
    foreach ($role in @('Client','Server')) {
        foreach ($kind in @('Connectivity','Security','Operational')) {
            $key = $role.ToLowerInvariant() + $kind
            $facts[$key] = Get-LocalSmbEvents ($role + '/' + $kind) $Since $Until
        }
    }
    return $facts
}

$folder = 'IfwRustQa' + $Nonce
$name = $folder + '$'
$path = Join-Path $runtime $folder
$probe = Join-Path $path 'probe.txt'
$owned = $false
$shared = $false
$since = $null
$failed = $null
$event = $null
$done = @{nonce=$Nonce; shareRemoved=$false; scratchRemoved=$false; signalled=$false}
try {
    if (@(Get-NetAdapter).Count -or (Get-Volume -DriveLetter C).FileSystem -ne 'NTFS' -or
        (Get-Volume -DriveLetter C).FileSystemLabel -ne 'IFWDesktop') { throw 'Expected only the isolated NTFS guest.' }
    if ((Get-Service -Name LanmanServer).Status -ne 'Running' -or
        (Get-Service -Name LanmanWorkstation).Status -ne 'Running') { throw 'The guest SMB services are unavailable.' }
    $user = Get-LocalUser -Name 'ifw-ui'
    $account = $user.SID.Translate([Security.Principal.NTAccount]).Value
    $sid = '*' + $user.SID.Value
    $security = [Security.AccessControl.EventWaitHandleSecurity]::new()
    $security.SetAccessRuleProtection($true, $false)
    foreach ($rule in @(
        [Security.AccessControl.EventWaitHandleAccessRule]::new([Security.Principal.SecurityIdentifier]'S-1-5-18','FullControl','Allow'),
        [Security.AccessControl.EventWaitHandleAccessRule]::new($user.SID,'Modify','Allow')
    )) { $security.AddAccessRule($rule) }
    $created = $false
    $event = [Threading.EventWaitHandle]::new($false,'ManualReset',('Global\IFWSmbDone' + $Nonce),[ref]$created,$security)
    if (-not $created) { throw 'The test completion event was already present.' }
    New-Item -Path $path -ItemType Directory | Out-Null
    $owned = $true
    [IO.File]::WriteAllBytes($probe,[Text.Encoding]::ASCII.GetBytes('ifw-synthetic-' + $Nonce))
    & icacls.exe $probe /inheritance:r /grant:r '*S-1-5-18:F' '*S-1-5-32-544:F' ($sid + ':R') | Out-Null
    if ($LASTEXITCODE) { throw 'Cannot protect the UNC probe.' }
    & icacls.exe $path /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' ($sid + ':(RD,REA,RA,X,RC,S,WD,AD)') | Out-Null
    if ($LASTEXITCODE) { throw 'Cannot isolate the SMB backing directory.' }
    & icacls.exe $path /grant ($sid + ':(OI)(CI)(IO)M') | Out-Null
    if ($LASTEXITCODE) { throw 'Cannot grant access to the private test contents.' }
    $since = [DateTime]::UtcNow
    $share = New-SmbShare -Name $name -Path $path -FullAccess $account -Temporary -EncryptData $true -CachingMode None -FolderEnumerationMode AccessBased
    $shared = $true
    $access = @(Get-SmbShareAccess -Name $name)
    if ($access.Count -ne 1 -or $access[0].AccessControlType -ne 'Allow' -or $access[0].AccessRight -ne 'Full' -or
        $share.Path -ine $path -or -not $share.EncryptData -or -not $share.Temporary -or
        $share.CachingMode -ne 'None' -or $share.FolderEnumerationMode -ne 'AccessBased') {
        throw 'Unexpected temporary share settings.'
    }
    $granted = [Security.Principal.NTAccount]::new($access[0].AccountName)
    if ($granted.Translate([Security.Principal.SecurityIdentifier]).Value -ne $user.SID.Value) {
        throw 'Unexpected SMB access grant.'
    }
    Write-Receipt 'ready' @{nonce=$Nonce; sid=$user.SID.Value; temporary=$true; encryptedShare=$true;
        singleUser=$true; adapters=0; controllerSid='S-1-5-18'; controllerSession=0}
    $deadline = [DateTime]::UtcNow.AddSeconds(150)
    do {
        $opened = @(Get-SmbOpenFile | Where-Object { $_.Path -ieq $probe -and $_.ClientUserName -ieq $account })
        if ($opened.Count -eq 1) { break }
        if ($event.WaitOne(250)) { throw 'The standard desktop stopped before opening the UNC probe.' }
    } until ([DateTime]::UtcNow -gt $deadline)
    if ($opened.Count -ne 1) { throw 'No unique SMB open of the synthetic probe for the test user.' }
    $session = Get-SmbSession -SessionId $opened[0].SessionId
    $connections = @(Get-SmbConnection | Where-Object { $_.ShareName -ieq $name -and $_.UserName -ieq $account })
    $done.observation = @{sessionDialect=[string]$session.Dialect; sessionEncrypted=[bool]$session.Encrypted;
        connections=$connections.Count; encryptedConnections=@($connections | Where-Object Encrypted).Count}
    if ($session.ClientUserName -ine $account -or [string]$session.Dialect -cne '3.1.1' -or
        (@($connections | Where-Object { -not $_.Encrypted -or [string]$_.Dialect -cne '3.1.1' }).Count) -or
        (-not $connections.Count -and -not $session.Encrypted)) { throw 'No confirmed encrypted SMB 3.1.1 connection.' }
    Write-Receipt 'connection' @{nonce=$Nonce; sid=$user.SID.Value; probeOpen=$true; dialect='3.1.1'; encrypted=$true}
    $done.signalled = $event.WaitOne(720000)
    if (-not $done.signalled) { throw 'The fixture deadline expired.' }
} catch {
    $failed = [DateTime]::UtcNow
    $done.error = $true
    $done.errorHResult = [int]$_.Exception.HResult
    $done.errorLine = [int]$_.InvocationInfo.ScriptLineNumber
} finally {
    if ($event) { $event.Dispose() }
    try {
        if ($shared) {
            $current = Get-SmbShare -Name $name
            if ($current.Path -ine $path -or -not $current.Temporary) { throw 'The share identity changed.' }
            Remove-SmbShare -Name $name -Force -Confirm:$false
            if (@(Get-SmbShare | Where-Object Name -eq $name).Count) { throw 'The temporary share survived removal.' }
            $done.shareRemoved = $true
        }
        if ($owned) {
            # Never recursively traverse test-user files as SYSTEM.
            [IO.File]::Delete($probe)
            [IO.Directory]::Delete($path,$false)
            $done.scratchRemoved = -not [IO.Directory]::Exists($path)
        }
    } catch {
        $done.cleanupError = $true
        $done.cleanupHResult = [int]$_.Exception.HResult
        $done.cleanupLine = [int]$_.InvocationInfo.ScriptLineNumber
    }
    if ($since -and $failed) {
        try { $done.diagnostics = Get-Readiness $since $failed }
        catch { $done.diagnostics = $null }
    }
    Write-Receipt 'finished' $done
}

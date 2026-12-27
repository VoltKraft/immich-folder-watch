param([ValidateSet('read','write-wpf','registration','viewer')][string]$Action, [long]$After = 0)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$channel = 'Immich Folder Watch'
$source = 'Immich Folder Watch Rust'
$root = 'HKLM:\SYSTEM\CurrentControlSet\Services\EventLog\' + $channel
if ($env:COMPUTERNAME -ine 'IFW-DESKTOP-QA') { throw 'Expected the disposable MSI test guest.' }
if ($Action -eq 'registration') {
    function Snapshot($path, $names) {
        $subkey = $path.Substring('HKLM:\'.Length)
        $key = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($subkey)
        if (-not $key) { return $null }
        try {
            $data = [ordered]@{}
            foreach ($name in $names) {
                if ($key.GetValueNames() -contains $name) {
                    $data[$name] = @($key.GetValueKind($name).ToString(),
                        $key.GetValue($name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames))
                }
            }
            $security = $key.GetAccessControl()
            return @{values=$data; sddl=$security.GetSecurityDescriptorSddlForm(
                [Security.AccessControl.AccessControlSections]'Owner,Group,Access')}
        } finally { $key.Dispose() }
    }
    $configured = Get-WinEvent -ListLog $channel -ErrorAction SilentlyContinue
    $logfile = if ($configured -and $configured.LogFilePath) {
        [Environment]::ExpandEnvironmentVariables($configured.LogFilePath)
    }
    @{logFile=$logfile; channel=(Snapshot $root @('MaxSize','Retention','(Default)','File','CustomSD'))
      wpf=(Snapshot ($root+'\'+$channel) @('EventMessageFile','TypesSupported'))
      rust=(Snapshot ($root+'\'+$source) @('EventMessageFile','TypesSupported'))} | ConvertTo-Json -Compress -Depth 7
    return
}
$id=[Security.Principal.WindowsIdentity]::GetCurrent()
if ($env:USERNAME -ine 'ifw-ui' -or
    ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Expected an ordinary test account.'
}
if ($Action -eq 'viewer') {
    $mine = (Get-Process -Id $PID).SessionId
    $before = @(Get-Process mmc -ErrorAction SilentlyContinue | ForEach-Object {$_.Id})
    $worker = Join-Path $env:ProgramW6432 'Immich Folder Watch Rust Prototype\immich-folder-watch-worker.exe'
    $destination = (& $worker --profile 'C:\ifw-ui\MSI native event profile' logs --open | ConvertFrom-Json).viewer.target
    if ($LASTEXITCODE -ne 0 -or $destination -ne 'eventLog') { throw 'Installed worker could not open its event channel.' }
    $until = [DateTime]::UtcNow.AddSeconds(115)
    $result = [ordered]@{destination=$destination; standardSid=$id.User.Value; session=$mine; opened=$false}
    do {
        $windows = @(Get-Process mmc -ErrorAction SilentlyContinue | Where-Object {
            $_.SessionId -eq $mine -and $_.Id -notin $before -and $_.MainWindowHandle -and
            $_.MainWindowTitle -match 'Ereignisanzeige|Event Viewer'
        })
        if ($windows.Count -eq 1) {
            $window = $windows[0]
            $result.opened = $true
            $result.pid = $window.Id
            $result.title = $window.MainWindowTitle
            $result.closed = $window.CloseMainWindow() -and $window.WaitForExit(20000)
            break
        }
        Start-Sleep -Milliseconds 500
    } until ([DateTime]::UtcNow -gt $until)
    $result | ConvertTo-Json -Compress
    return
}
if ($Action -eq 'write-wpf') {
    [Diagnostics.EventLog]::WriteEntry($channel, 'Private WPF installation control', [Diagnostics.EventLogEntryType]::Information, 1)
}
$entries = @()
try {
    $entries = @(Get-WinEvent -LogName $channel -MaxEvents 100 -ErrorAction Stop)
} catch {
    if ($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound,*' -and
        $_.FullyQualifiedErrorId -notlike 'NoMatchingLogsFound,*') { throw }
}
$rows = @($entries | Where-Object {
    $_.RecordId -gt $After -and $_.ProviderName -in $source,$channel
} | ForEach-Object {
    $record = $_
    try { $rendered = $record.FormatDescription() } catch { $rendered = $null }
    [ordered]@{record=[long]$record.RecordId; id=$record.Id; provider=$record.ProviderName; level=$record.Level;
        formatted=$rendered; insertions=@($record.Properties | ForEach-Object {$_.Value})}
})
@{sid=$id.User.Value; rows=$rows} | ConvertTo-Json -Compress -Depth 6

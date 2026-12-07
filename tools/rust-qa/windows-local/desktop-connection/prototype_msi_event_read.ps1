param([ValidateSet('read','write-wpf','registration','viewer')][string]$Action, [long]$After = 0)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$channel = 'Immich Folder Watch'
$source = 'Immich Folder Watch Rust'
$root = 'HKLM:\SYSTEM\CurrentControlSet\Services\EventLog\' + $channel
if ($env:COMPUTERNAME -ine 'IFW-DESKTOP-QA') { throw 'Expected the disposable MSI test guest.' }
if ($Action -eq 'registration') {
    function Snapshot($path, $names) {
        if (-not (Test-Path -LiteralPath $path)) { return $null }
        $key = Get-Item -LiteralPath $path
        $data = [ordered]@{}
        foreach ($name in $names) {
            if ($key.GetValueNames() -contains $name) {
                $data[$name] = @($key.GetValueKind($name).ToString(),
                    $key.GetValue($name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames))
            }
        }
        return @{values=$data; sddl=(Get-Acl -LiteralPath $path).Sddl}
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
    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
    $mine = (Get-Process -Id $PID).SessionId
    $before = @(Get-Process mmc -ErrorAction SilentlyContinue | ForEach-Object {$_.Id})
    $worker = Join-Path $env:ProgramW6432 'Immich Folder Watch Rust Prototype\immich-folder-watch-worker.exe'
    $destination = (& $worker --profile 'C:\ifw-ui\MSI native event profile' logs --open | ConvertFrom-Json).viewer.target
    if ($LASTEXITCODE -ne 0 -or $destination -ne 'eventLog') { throw 'Installed worker could not open its event channel.' }
    $until = [DateTime]::UtcNow.AddSeconds(65)
    $mmc = $null
    $result = [ordered]@{destination=$destination; standardSid=$id.User.Value; session=$mine; opened=$false; rendered=$null}
    $attempt = 0
    try {
        do {
            if (-not $mmc) {
                $candidates = @(Get-CimInstance Win32_Process -Filter "Name='mmc.exe'" | Where-Object {
                    $_.SessionId -eq $mine -and $_.ProcessId -notin $before -and $_.CommandLine -match 'eventvwr'
                })
                if ($candidates.Count -eq 1) {
                    $candidate = Get-Process -Id $candidates[0].ProcessId
                    if ($candidate.MainWindowHandle -and $candidate.MainWindowTitle -match 'Ereignisanzeige|Event Viewer') {
                        $mmc = $candidate
                        $result.opened = $true
                        $result.pid = $mmc.Id
                        $result.title = $mmc.MainWindowTitle
                    }
                }
            }
            if ($mmc) {
                $root = [System.Windows.Automation.AutomationElement]::FromHandle($mmc.MainWindowHandle)
                $scope = [System.Windows.Automation.TreeScope]::Descendants
                $controls = $root.FindAll($scope,[System.Windows.Automation.Condition]::TrueCondition)
                $availableRows = @()
                foreach ($c in $controls) {
                    try {
                        if ($c.Current.IsOffscreen) { continue }
                        $text = $c.Current.Name
                        $val = $null
                        if ($c.TryGetCurrentPattern([System.Windows.Automation.ValuePattern]::Pattern,[ref]$val)) {
                            $text += [Environment]::NewLine + $val.Current.Value
                        } elseif ($c.TryGetCurrentPattern([System.Windows.Automation.TextPattern]::Pattern,[ref]$val)) {
                            $text += [Environment]::NewLine + $val.DocumentRange.GetText(8000)
                        }
                        if ($text -match '(?s)Category:\s*Worker\s+EventId:\s*([34])\s+Folder monitoring (started|stopped)\.') {
                            $result.rendered = $Matches[0]
                            break
                        }
                        if ($c.Current.ControlType -in [System.Windows.Automation.ControlType]::ListItem,
                            [System.Windows.Automation.ControlType]::DataItem) {
                            $selected = $null
                            if ($c.TryGetCurrentPattern([System.Windows.Automation.SelectionItemPattern]::Pattern,[ref]$selected)) {
                                $availableRows += $selected
                            }
                        }
                    } catch [System.Windows.Automation.ElementNotAvailableException] { continue }
                }
                if ($result.rendered) { break }
                if ($availableRows.Count -and $attempt -lt 6) {
                    try { $availableRows[$attempt % $availableRows.Count].Select() } catch [InvalidOperationException] {}
                    $attempt++
                }
            }
            Start-Sleep -Milliseconds 500
        } until ([DateTime]::UtcNow -gt $until)
    } finally {
        if ($mmc -and -not $mmc.HasExited) { $closed=$mmc.CloseMainWindow(); $result.closed=$closed -and $mmc.WaitForExit(20000) }
    }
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

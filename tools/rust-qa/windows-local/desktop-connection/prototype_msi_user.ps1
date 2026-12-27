param(
    [Parameter(Mandatory=$true)][ValidateSet('identity','open','inspect','quit','standalone','minor-rollback','minor-update')][string]$Action,
    [string]$Editor,
    [string]$Profile,
    [int]$EditorId = 0,
    [string]$Clock = '',
    [int]$Unchanged = -1,
    [int]$WorkerId = 0
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($identity)
$session = (Get-Process -Id $PID).SessionId
if ($env:COMPUTERNAME -ine 'IFW-DESKTOP-QA' -or $env:USERNAME -ine 'ifw-ui' -or $session -le 0 -or
    $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Expected the disposable standard-user desktop.'
}
$shells = @(Get-Process explorer | Where-Object SessionId -eq $session)
if ($shells.Count -ne 1) {throw 'Expected one Explorer shell in the test session.'}
$linkName = 'Immich Folder Watch Rust Prototype.lnk'
if ((Split-Path (Split-Path $Editor -Parent) -Leaf) -eq 'Immich Folder Watch Rust Successor') {
    $linkName = 'Immich Folder Watch Rust Successor.lnk'
}
$link = Join-Path ([Environment]::GetFolderPath('CommonPrograms')) $linkName
if ($Action -eq 'identity') {
    @{explorerPid=$shells[0].Id;userSid=$identity.User.Value;session=$session;shortcut=$link} | ConvertTo-Json -Compress
    return
}
if ($Action -eq 'standalone') {
    $worker = Join-Path (Split-Path $Editor -Parent) 'immich-folder-watch-worker.exe'
    $filter = "Name='immich-folder-watch-worker.exe' OR Name='immich-folder-watch.exe' OR Name='Start-Immich-Folder-Watch.exe'"
    $found = @(Get-CimInstance Win32_Process -Filter $filter)
    if ($found.Count -ne 1 -or $found[0].ProcessId -ne $WorkerId -or $found[0].SessionId -ne $session -or
        $found[0].ExecutablePath -ine $worker -or -not $found[0].CommandLine.Contains($Profile) -or
        $found[0].CommandLine -notmatch '\s"?watch"?$') {
        throw 'Expected only the installed standalone watcher of the retained profile.'
    }
    $process = Get-Process -Id $WorkerId
    @{workerPid=$process.Id; worker=$process.Path; profile=$Profile; session=$session;
      userSid=$identity.User.Value; startedUtc=$process.StartTime.ToUniversalTime().ToString('o')} |
        ConvertTo-Json -Compress
    return
}
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
. (Join-Path $PSScriptRoot 'launch_controls.ps1')
$gui = $Editor
$mode = "installed prototype $Action"
function Editors {
    @(Get-Process -Name 'immich-folder-watch' -ErrorAction SilentlyContinue | Where-Object {
        $_.SessionId -eq $session -and $_.Path -ieq $gui
    })
}
if ($Action -in 'minor-rollback','minor-update') {
    if (@(Editors).Count -or -not [IO.File]::Exists($link)) { throw 'Expected the installed shortcut and a stopped editor.' }
    $package='C:\ifw-runtime\msi-state\minor\prototype.msi'
    $starts=@{LogName='Application';ProviderName='MsiInstaller';Id=1040}
    $baseline=(Get-WinEvent -FilterHashtable $starts -MaxEvents 1 -ErrorAction Stop).RecordId
    [IO.File]::WriteAllText("C:\ifw-ui\$Action-shortcut-ready",'')
    $end=[DateTime]::UtcNow.AddSeconds(60)
    do {
        $event=Get-WinEvent -FilterHashtable $starts -MaxEvents 1 -ErrorAction Stop
        if ($event.RecordId -gt $baseline -and $event.Properties[0].Value -ieq $package) { break }
        Start-Sleep -Milliseconds 80
    } until ([DateTime]::UtcNow -gt $end)
    if ($event.RecordId -le $baseline -or $event.Properties[0].Value -ine $package) {
        throw 'The Windows Installer transaction did not appear in the Application log.'
    }
    $result=@{session=$session;userSid=$identity.User.Value;explorerPid=$shells[0].Id;shortcut=$link;
              eventRecord=$event.RecordId;requestedUtc=[DateTime]::UtcNow.ToString('o')}
    $receipt="C:\ifw-ui\$Action-shortcut.json"
    try { Start-Process -FilePath $link -ErrorAction Stop }
    catch {
        $base=$_.Exception.GetBaseException()
        $result.launchError=$base.Message
        $result.errorCode=if ($base -is [ComponentModel.Win32Exception]) { $base.NativeErrorCode } else { $base.HResult -band 65535 }
    }
    $result.returnedUtc=[DateTime]::UtcNow.ToString('o')
    [IO.File]::WriteAllText($receipt,($result | ConvertTo-Json -Compress))
    if (-not $result.launchError) {
        $until=[DateTime]::UtcNow.AddSeconds(35)
        do {
            $apps=@(Editors)
            if ($apps.Count -eq 1) { break }
            Start-Sleep -Milliseconds 150
        } until ([DateTime]::UtcNow -ge $until)
        if ($apps.Count -ne 1) { throw 'No installed editor appeared after invoking the Start menu shortcut.' }
        $app=$apps[0]
        $null=$app.Handle
        $result.editor=$app.Path
        $result.editorPid=$app.Id
        $result.editorParentPid=(Get-CimInstance Win32_Process -Filter ('ProcessId='+$app.Id)).ParentProcessId
        $result.editorStartedUtc=$app.StartTime.ToUniversalTime().ToString('o')
        [IO.File]::WriteAllText($receipt,($result | ConvertTo-Json -Compress))
        $result.label=Wait-LabelText $app @('os error 32','Overview',([char]0xDC+'bersicht'))
        $app.Refresh()
        $result.hwnd=$app.MainWindowHandle.ToInt64()
        $until=[DateTime]::UtcNow.AddSeconds(10)
        do {
            $workers=@(Watcher $app)
            if ($workers.Count -or $result.label.Contains('os error 32')) { break }
            Start-Sleep -Milliseconds 150
        } until ([DateTime]::UtcNow -ge $until)
        if ($workers.Count -eq 1) {
            if ($workers[0].SessionId -ne $session -or -not $workers[0].CommandLine.Contains($Profile)) {
                throw 'The shortcut opened a watcher outside the selected profile or session.'
            }
            $child=Get-Process -Id $workers[0].ProcessId -ErrorAction Stop
            $null=$child.Handle
            $result.profile=$Profile
            $result.workerPid=$child.Id
            $result.worker=$child.Path
        } elseif ($workers.Count) {
            throw 'The installed editor has multiple monitoring children.'
        } elseif (-not $result.label.Contains('os error 32')) {
            $result.label=Wait-LabelText $app @('os error 32')
        }
        Quit-Editor $app
        if (-not $app.WaitForExit(20000) -or $app.ExitCode -ne 0) {throw 'The installed editor did not quit normally.'}
        if ($child -and (-not $child.WaitForExit(20000) -or $child.ExitCode -ne 0)) {throw 'The installed watcher failed to quit normally.'}
        $result.quit=$true
        [IO.File]::WriteAllText($receipt,($result | ConvertTo-Json -Compress))
    }
    $result | ConvertTo-Json -Compress
    return
}
if ($Action -eq 'open') {
    if (@(Editors).Count -or -not [IO.File]::Exists($link)) {throw 'Expected the Start menu shortcut and a stopped editor.'}
    Start-Process -FilePath $link
    $until = [DateTime]::UtcNow.AddSeconds(35)
    do {
        $apps = @(Editors)
        if ($apps.Count -eq 1) {break}
        Start-Sleep -Milliseconds 150
    } until ([DateTime]::UtcNow -gt $until)
} else {
    $apps = @(Editors | Where-Object Id -eq $EditorId)
}
if ($apps.Count -ne 1) {throw 'The expected installed editor did not appear in the session.'}
$app = $apps[0]
$null = $app.Handle
$null = Wait-Label $app @('Beenden','Quit') -Exact
$until = [DateTime]::UtcNow.AddSeconds(30)
do {
    $workers = @(Watcher $app)
    if ($workers.Count -eq 1 -and $workers[0].CommandLine.Contains($Profile)) {break}
    Start-Sleep -Milliseconds 150
} until ([DateTime]::UtcNow -gt $until)
if ($workers.Count -ne 1 -or $workers[0].SessionId -ne $session -or -not $workers[0].CommandLine.Contains($Profile)) {
    throw 'Expected the installed watcher in this session with the retained profile.'
}
$worker = Get-Process -Id $workers[0].ProcessId
$null = $worker.Handle
$observation = @{editor=$app.Path;editorPid=$app.Id;worker=$worker.Path;workerPid=$worker.Id;profile=$Profile;session=$session}
if ($Unchanged -ge 0) {
    $scan = Wait-Scan $app @{uploaded=0; downloaded=0; unchanged=$Unchanged; pending=0; failed=0}
    if ($scan.counts.ContainsKey('deleted') -and $scan.counts.deleted -ne 0) {
        throw 'Unexpected deletion after restarting the installed editor.'
    }
    $observation.inventory = $scan.canonical
    $observation.scanHeading = $scan.heading
    $observation.overview = $scan.visible
}
if ($Clock) {$observation.clockLabel = Wait-LabelText $app @($Clock)}
if ($Action -eq 'quit') {
    Quit-Editor $app
    if (-not $worker.WaitForExit(20000) -or $worker.ExitCode -ne 0) {throw 'The installed watcher failed to quit with its editor.'}
    $observation.quit = $true
}
$observation | ConvertTo-Json -Compress

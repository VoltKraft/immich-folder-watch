param(
    [Parameter(Mandatory=$true)][ValidateSet('identity','open','inspect','quit')][string]$Action,
    [string]$Editor,
    [string]$Profile,
    [int]$EditorId = 0,
    [string]$Clock = '',
    [int]$Unchanged = -1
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
    $separator = '  ' + [char]0x00b7 + '  '
    $summary = @('0 uploaded','0 downloaded',"$Unchanged unchanged",'0 pending','0 failed') -join $separator
    $observation.inventory = Wait-LabelText $app @($summary) -Exact
}
if ($Clock) {$observation.clockLabel = Wait-LabelText $app @($Clock)}
if ($Action -eq 'quit') {
    Quit-Editor $app
    if (-not $worker.WaitForExit(20000) -or $worker.ExitCode -ne 0) {throw 'The installed watcher failed to quit with its editor.'}
    $observation.quit = $true
}
$observation | ConvertTo-Json -Compress

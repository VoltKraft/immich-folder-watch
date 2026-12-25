param([ValidateSet('enable','disable')][string]$Action, [string]$Editor, [string]$Profile)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$id=[Security.Principal.WindowsIdentity]::GetCurrent()
$principal=[Security.Principal.WindowsPrincipal]$id
if($env:COMPUTERNAME -ine 'IFW-DESKTOP-QA' -or $env:USERNAME -ine 'ifw-ui' -or
   $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) -or
   $Profile -ine (Join-Path $env:LOCALAPPDATA 'immich-folder-watch-prototype')) {throw 'Expected the disposable standard account and its default profile.'}
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
. (Join-Path $PSScriptRoot 'launch_controls.ps1')
$gui=$Editor
$mode='unused default service import'
$startup=[Environment]::GetFolderPath('Startup')
function LoginEntries { @(Get-ChildItem -LiteralPath $startup -Filter 'Immich Folder Watch Prototype *.lnk' | ForEach-Object FullName) }
function Wait-Toggle([string[]]$names) {
    $end=(Get-Date).AddSeconds(14)
    do {
        $node=Wait-Label $app $names -Exact
        $pattern=$null
        if($node.Current.IsEnabled -and $node.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$pattern)){return $pattern}
        Start-Sleep -Milliseconds 100
    } until((Get-Date) -ge $end)
    throw 'The ordinary settings control was not ready.'
}
$running = @(Get-CimInstance Win32_Process -Filter "Name='immich-folder-watch.exe'")
if ($running.Count) {
    # Keep command lines and profile paths out of the failure report.
    $summary = foreach ($process in $running) {
        $packaged = $process.ExecutablePath -ieq $gui
        $autostart = $process.CommandLine -match '(?:^|\s)"?--autostart"?(?:\s|$)'
        "pid=$($process.ProcessId) session=$($process.SessionId) packaged=$packaged autostart=$autostart"
    }
    throw "An editor was already running before $Action. $($summary -join ', ')"
}
$app=Start-Editor ''
try {
    $null=$app.Handle
    $null=Wait-Label $app @('Beenden','Quit') -Exact
    $proc=Get-CimInstance Win32_Process -Filter ('ProcessId='+$app.Id)
    if($proc.ExecutablePath -ine $gui -or $proc.CommandLine -match '--profile'){throw 'Expected an ordinary packaged launch.'}
    $r=@{sid=$id.User.Value;editorPid=$app.Id;editor=$proc.ExecutablePath;ordinaryCommand=$proc.CommandLine}
    $tab=Wait-Toggle @('Einstellungen','Settings')
    if($tab.Current.ToggleState -ne [Windows.Automation.ToggleState]::On){$tab.Toggle()}
    $names=@('Bei Anmeldung im Hintergrund starten','Start in background at login')
    $toggle=Wait-Toggle $names
    $wanted=($Action -eq 'enable')
    if(($toggle.Current.ToggleState -eq [Windows.Automation.ToggleState]::On) -eq $wanted){throw 'Unexpected original login setting.'}
    $start=@(LoginEntries)
    if($wanted) {
        if($start.Count){throw 'Expected no previous login entry.'}
        $refusal=[Diagnostics.Process]::new()
        $refusal.StartInfo.FileName=$Editor
        $refusal.StartInfo.Arguments='--migrate-legacy-user'
        $refusal.StartInfo.UseShellExecute=$false
        try {
            if(-not $refusal.Start()){throw 'Could not start the explicit migration.'}
            $null=$refusal.Handle
            if(-not $refusal.WaitForExit(35000)){throw 'The explicit migration did not exit.'}
            $code=$refusal.ExitCode
            if($code -isnot [int] -or $code -eq 0){throw 'The open default editor was not protected.'}
            $r.activeRefusal=$code
        } finally {$refusal.Dispose()}
        $app.Refresh()
        if($app.HasExited){throw 'The migration closed the unchanged editor.'}
        $r.stillOpen=$app.Id
        if (Test-Path -LiteralPath 'C:\ifw-runtime\service_rdp.ps1') {
            $r.otherSession = & 'C:\ifw-runtime\service_rdp.ps1' Check -ConsoleEditor $app.Id
        }
    } elseif($start.Count -ne 1) {throw 'Expected exactly the previously enabled shortcut.'}
    $toggle=Wait-Toggle $names
    $toggle.Toggle()
    $until=(Get-Date).AddSeconds(14)
    do {
        $entries=@(LoginEntries)
        if(($wanted -and $entries.Count -eq 1) -or (-not $wanted -and $entries.Count -eq 0)){break}
        Start-Sleep -Milliseconds 100
    }until((Get-Date) -ge $until)
    if($wanted) {
        if($entries.Count -ne 1){throw 'The default shortcut was not created.'}
        $lnk=(New-Object -ComObject WScript.Shell).CreateShortcut($entries[0])
        if($lnk.TargetPath -ine $gui -or $lnk.WorkingDirectory -ine ([IO.Path]::GetDirectoryName($gui)) -or
           $lnk.Description -cne 'Immich Folder Watch Rust prototype autostart' -or
           $lnk.Arguments -cne ('--autostart --profile "'+$Profile+'"')){throw 'Wrong default startup entry.'}
        $r.shortcut=@{path=$entries[0];target=$lnk.TargetPath;arguments=$lnk.Arguments;directory=$lnk.WorkingDirectory}
    } elseif($entries.Count) {throw 'The default shortcut remained after disabling login.'}
    $r.enabled=$wanted
    Quit-Editor $app
    $r.exit=$app.ExitCode
    $r | ConvertTo-Json -Compress -Depth 4
} finally {
    if(-not $app.HasExited){Quit-Editor $app}
    $app.Dispose()
}

param([ValidateSet('launch','shortcuts','foreign')][string]$Action,[string]$Editor,[string]$Profile)
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$identity=[Security.Principal.WindowsIdentity]::GetCurrent()
$admin=([Security.Principal.WindowsPrincipal]$identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if($env:COMPUTERNAME -ine 'IFW-DESKTOP-QA' -or $env:USERNAME -ine 'ifw-ui' -or $admin) { throw 'Expected the disposable standard account.' }
if($Action -in 'shortcuts','foreign') {
    $startup=[Environment]::GetFolderPath('Startup')
    $shell=New-Object -ComObject WScript.Shell
    if($Action -eq 'foreign') {
        $fixture=Join-Path $startup 'Immich Folder Watch.lnk'
        if([IO.File]::Exists($fixture)) { throw 'Unexpected previous WPF shortcut.' }
        $unrelated=$shell.CreateShortcut($fixture)
        $unrelated.TargetPath=Join-Path $env:SystemRoot 'System32\notepad.exe'
        $unrelated.Description='Independent synthetic shortcut'
        $unrelated.Save()
    }
    $links=@(Get-ChildItem -LiteralPath $startup -Filter '*.lnk' | ForEach-Object {
        $item=$shell.CreateShortcut($_.FullName)
        @{path=$_.FullName;target=$item.TargetPath;arguments=$item.Arguments;directory=$item.WorkingDirectory;description=$item.Description;sha256=(Get-FileHash $_.FullName).Hash.ToLowerInvariant()}
    })
    @{sid=$identity.User.Value;links=$links} | ConvertTo-Json -Compress -Depth 4
    return
}
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
. (Join-Path $PSScriptRoot 'launch_controls.ps1')
$gui=$Editor
$mode='ordinary service migration restart'
$app=Start-Editor ''
try {
    $null=Wait-Label $app @('Beenden','Quit') -Exact
    $proc=Get-CimInstance Win32_Process -Filter ('ProcessId='+$app.Id)
    if($proc.ExecutablePath -ine $gui -or $proc.CommandLine -match '--profile') { throw 'Unexpected ordinary launch command.' }
    $workerPath=Join-Path ([IO.Path]::GetDirectoryName($gui)) 'immich-folder-watch-worker.exe'
    $profileArgument='(?:^|\s)"?--profile"?\s+"?'+[Regex]::Escape($Profile)+'"?(?:\s|$)'
    $until=[DateTime]::UtcNow.AddSeconds(35)
    do {
        $children=@(Get-CimInstance Win32_Process -Filter ('ParentProcessId='+$app.Id) | Where-Object {
            $_.ExecutablePath -ieq $workerPath -and $_.CommandLine -match '\s+"?watch"?(?:\s|$)' -and $_.CommandLine -match $profileArgument
        })
        if($children.Count -eq 1){break}
        Start-Sleep -Milliseconds 250
    } until([DateTime]::UtcNow -gt $until)
    if($children.Count -ne 1){throw 'The ordinary window did not run its watcher on the imported profile.'}
    $child=$children[0]
    $report=@{sid=$identity.User.Value;session=$app.SessionId;editorPid=$app.Id;editor=$proc.ExecutablePath;
              command=$proc.CommandLine;workerPid=$child.ProcessId;worker=$child.ExecutablePath;workerCommand=$child.CommandLine;parent=$child.ParentProcessId}
    Quit-Editor $app
    $report.exitCode=$app.ExitCode
    $report | ConvertTo-Json -Compress
} finally {
    if (-not $app.HasExited) {
        try { Quit-Editor $app } catch { if (-not $app.HasExited) { $app.Kill(); $app.WaitForExit() } }
    }
    $app.Dispose()
}

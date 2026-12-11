# Observe the Startup item from the second Explorer login before invoking any product executable.
param([string]$Pending,[hashtable]$Edition,[switch]$CheckLaunchAliases)
$ErrorActionPreference='Stop'
$previous=Get-Content -Raw -LiteralPath $Pending | ConvertFrom-Json
$report=Get-Content -Raw -Encoding UTF8 -LiteralPath $previous.report | ConvertFrom-Json
$python='C:\ifw-runtime\python.exe'
$area=Split-Path $Pending -Parent
$peer=$null
if($report.loginPeerPort){
    $peerResult=Join-Path $area 'portable-online.json'
    $peerProceed=Join-Path $area 'portable-online.request'
    $peerScript=Join-Path $PSScriptRoot 'portable_login_peer.py'
    $peer=[Diagnostics.Process]::new()
    $peer.StartInfo.FileName=$python
    $peer.StartInfo.Arguments='-X utf8 -IB "'+$peerScript+'" "'+$previous.report+'" "'+$peerProceed+'" "'+$peerResult+'"'
    $peer.StartInfo.UseShellExecute=$false
    $peer.StartInfo.CreateNoWindow=$true
    $peer.StartInfo.RedirectStandardError=$true
    if(-not $peer.Start()){throw 'Could not start the post-login observer.'}
    $peerHandle=$peer.Handle
    $peerErrors=$peer.StandardError.ReadToEndAsync()
}
$logonId=(& whoami.exe /logonid | Out-String).Trim()
if($logonId -ceq $previous.logonId -or $Edition.sid -cne $previous.sid){
    throw 'Expected a new interactive logon for the same standard account.'
}
function Read-HeldProcess($process) {
    $record=Get-CimInstance Win32_Process -Filter ('ProcessId='+$process.Id)
    if(-not $record -or $process.HasExited){throw 'The observed sign-in process exited.'}
    return @{pid=$process.Id;started=$process.StartTime.ToUniversalTime().ToFileTimeUtc();session=$record.SessionId
        image=$record.ExecutablePath;parent=$record.ParentProcessId;command=$record.CommandLine}
}
function Read-LoginProcesses {
    return @{explorer=(Read-HeldProcess $shell);editor=(Read-HeldProcess $app);worker=(Read-HeldProcess $child)}
}
$link=$report.sessions[-1].relocation.after
$until=[datetime]::UtcNow.AddSeconds(115)
do{
    $editor=@(Get-CimInstance Win32_Process -Filter "Name='immich-folder-watch.exe'" | Where-Object {
        $_.SessionId -eq $Edition.session -and $_.ExecutablePath -ieq $link.target -and $_.CommandLine.Contains($link.arguments)
    })
    if($editor.Count -eq 1){
        $worker=@(Get-CimInstance Win32_Process -Filter ('ParentProcessId='+$editor[0].ProcessId) | Where-Object {
            $_.ExecutablePath -ieq $report.sessions[-1].relocation.worker -and $_.CommandLine.Contains($report.profile) -and $_.CommandLine -match '\s"?watch"?(?:\s|$)'
        })
        if($worker.Count -eq 1){break}
    }
    Start-Sleep -Milliseconds 250
}until([datetime]::UtcNow -gt $until)
if($editor.Count -ne 1 -or $worker.Count -ne 1){throw 'Windows sign-in did not start the expected portable editor and watcher.'}
$shell=Get-Process -Id $Edition.explorer
$app=Get-Process -Id $editor[0].ProcessId
$child=Get-Process -Id $worker[0].ProcessId
$activation=$null
try{
    $null=$shell.Handle
    $null=$app.Handle
    $null=$child.Handle
    $before=Read-LoginProcesses
    if($before.explorer.session -ne $Edition.session){throw 'Explorer belongs to a different logon session.'}
    $actualHash=(Get-FileHash -LiteralPath $link.path).Hash
    $registered=(New-Object -ComObject WScript.Shell).CreateShortcut($link.path)
    if($registered.TargetPath -ine $link.target -or $registered.WorkingDirectory -ine $link.directory -or
       $registered.Arguments -cne $link.arguments -or $registered.Description -cne $link.description){
        throw 'The login shortcut changed its command across sign-in.'
    }
    $helper=Join-Path $PSScriptRoot 'portable_update.py'
    $history=Join-Path (Split-Path $Pending -Parent) 'portable-login-history.json'
    $sampleFile=Join-Path $area 'portable-processes-before.json'
    [IO.File]::WriteAllText($sampleFile,($before | ConvertTo-Json -Depth 4),[Text.UTF8Encoding]::new($false))
    & $python -IB $helper history $previous.report $sampleFile $history
    if($LASTEXITCODE){throw 'The running watcher did not retain the prior mapping IDs and account clock.'}
    if($peer){
        [IO.File]::WriteAllText($peerProceed,'')
        $exited=$peer.WaitForExit(360000)
        if(-not $exited){$peer.Kill();$peer.WaitForExit()}
        $peerExit=$peer.ExitCode
        $wroteResult=[IO.File]::Exists($peerResult)
        $peerProcess=@{pid=$peer.Id;exit=$peerExit;exitedInTime=$exited;wroteResult=$wroteResult}
        $onlinePassed=$exited -and $null -ne $peerExit -and $peerExit -eq 0 -and $wroteResult
        if(-not $onlinePassed){
            $errorText=$peerErrors.GetAwaiter().GetResult()
            $online=@{error=$errorText.Substring([Math]::Max(0,$errorText.Length-2200));exit=$peerExit}
        }
        $peer.Dispose()
    }
    # Only after observing the spontaneous login process and its history, show that same editor and quit it normally.
    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
    $gui=$link.target
    $mode='Windows sign-in after portable update'
    . (Join-Path $PSScriptRoot 'launch_controls.ps1')
    $after=Read-LoginProcesses
    $activation=Start-Editor $report.profile
    if(-not $activation.WaitForExit(20000) -or $activation.ExitCode -ne 0){throw 'Foreground activation of the signed-in editor failed.'}
    Quit-Editor $app
    if(-not $child.WaitForExit(18000)){throw 'The watcher remained after the signed-in editor quit.'}
}finally{
    $child.Dispose()
    $app.Dispose()
    $shell.Dispose()
    if($activation){$activation.Dispose()}
}
$signin=@{
    previousLogon=$previous.logonId;currentLogon=$logonId;previousSid=$previous.sid;sid=$Edition.sid;previousExplorer=$previous.explorer;quit=$true
    processLifetime=@{before=$before;after=$after}
    explorer=$Edition.explorer;session=$Edition.session;editorPid=$editor[0].ProcessId;workerPid=$worker[0].ProcessId
    editor=$before.editor.image;editorCommand=$before.editor.command;workerCommand=$before.worker.command
    parentPid=$before.editor.parent;shortcutSha256=$actualHash;startupTarget=$registered.TargetPath
    startupArguments=$registered.Arguments;startupDirectory=$registered.WorkingDirectory
}
if($report.loginPeerPort){
    $signin.onlineProcess=$peerProcess
    if(-not $onlinePassed){$signin.online=$online}
}
if($CheckLaunchAliases){
    $observe=Join-Path $PSScriptRoot 'portable_launch_aliases.ps1'
    $signin.launchAliases=@(
        & $observe -Editor $gui -SelectedProfile $report.profile -LaunchFlag '--AUTOSTART' -SessionId $Edition.session
        & $observe -Editor $gui -SelectedProfile $report.profile -LaunchFlag '--BaCkGrOuNd' -SessionId $Edition.session -UseStarter
    )
}
$out=Join-Path (Split-Path $Pending -Parent) 'portable-login-result.json'
$evidence=Join-Path (Split-Path $Pending -Parent) 'portable-signin.json'
[IO.File]::WriteAllText($evidence,($signin | ConvertTo-Json -Compress -Depth 6),[Text.UTF8Encoding]::new($false))
$onlineFile=@()
if($onlinePassed){$onlineFile=@($peerResult)}
$merge='merge'
if($onlinePassed -and (Test-Path -LiteralPath (Join-Path $PSScriptRoot 'encoded_update.py'))){$merge='merge-encoded'}
& $python -X utf8 -IB $helper $merge $previous.report $evidence $history @onlineFile $out | Out-Null
if($LASTEXITCODE){throw 'The sign-in result could not be combined with the original native report.'}
return $out

function Start-Editor([string]$path){
    if ($path) {return Start-Process -FilePath $gui -PassThru -ArgumentList @('--profile',('"'+$path+'"'))}
    return Start-Process -FilePath $gui -PassThru
}
function Wait-Label([Diagnostics.Process]$app,[string[]]$names,[switch]$Exact,[switch]$Text){
    $end=(Get-Date).AddSeconds(26)
    $readFailures=0
    $lastFailure=''
    do{
        $app.Refresh()
        if($app.HasExited){throw "Editor exited before displaying the requested control ($mode)"}
        if($app.MainWindowHandle -ne 0){
            $root=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
            # A frame change can invalidate the UIA tree during enumeration.
            # Reacquire the root in the same wait. Never retry a control action.
            try{
                $all=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
            }catch{
                $cause=$_.Exception.GetBaseException()
                $readFailures++
                $lastFailure='UIA FindAll in {0} (PID {1}, failure {2}): {3} HRESULT 0x{4:X8}' -f
                    $mode,$app.Id,$readFailures,$cause.GetType().FullName,$cause.HResult
                if($readFailures -gt 3 -or -not (
                    $cause -is [Windows.Automation.ElementNotAvailableException] -or
                    ($cause -is [Runtime.InteropServices.COMException] -and $cause.HResult -eq 0x80004005)
                )){throw $lastFailure}
                $all=$null
            }
            foreach($node in $all){
                try{
                    $current=$node.Current
                    if($current.ProcessId -eq $app.Id -and -not $current.IsOffscreen){
                        $seen=$current.Name
                        if(-not $seen){continue}
                        foreach($name in $names){
                            if($seen -ceq $name -or (-not $Exact -and $seen.Contains($name))){
                                if($Text){return $seen}
                                return $node
                            }
                        }
                    }
                }catch [Windows.Automation.ElementNotAvailableException]{}
            }
        }
        Start-Sleep -Milliseconds 120
    } until((Get-Date) -ge $end)
    throw "Missing requested visible control in $mode ($($names -join '/')) $lastFailure"
}
function Wait-LabelText([Diagnostics.Process]$app,[string[]]$names,[switch]$Exact){
    # A subsequent egui frame may reuse a UI Automation node for another label.
    return Wait-Label $app $names -Exact:$Exact -Text
}
function Quit-Editor([Diagnostics.Process]$app){
    $button=Wait-Label $app @('Beenden','Quit') -Exact
    $button.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
    if(-not $app.WaitForExit(12000) -or $app.ExitCode -ne 0){throw 'Ordinary editor Quit failed'}
}
function Click-Label([Diagnostics.Process]$app,[string[]]$names){
    $target=Wait-Label $app $names -Exact
    $shell=New-Object -ComObject WScript.Shell
    $end=(Get-Date).AddSeconds(6)
    while(-not [NativeEditor]::Active($app.Id) -and (Get-Date) -lt $end){
        $null=$shell.AppActivate($app.Id)
        Start-Sleep -Milliseconds 150
    }
    $box=$target.Current.BoundingRectangle
    [NativeEditor]::Click($app.Id,[int]($box.Left+$box.Width/2),[int]($box.Top+$box.Height/2))
}
function Watcher([Diagnostics.Process]$app){
    $worker=Join-Path ([IO.Path]::GetDirectoryName($gui)) 'immich-folder-watch-worker.exe'
    @(Get-CimInstance Win32_Process -Filter ('ParentProcessId = '+$app.Id) | Where-Object {
        $_.ExecutablePath -ieq $worker -and $_.CommandLine -match '\s"?watch"?(?:\s|$)'
    })
}
function Check-StartupLink([Diagnostics.Process]$app,[switch]$UseUIA){
    $folder=[Environment]::GetFolderPath('Startup')
    $pattern='Immich Folder Watch Prototype *.lnk'
    $existing=@(Get-ChildItem -LiteralPath $folder -Filter $pattern | ForEach-Object {$_.FullName})
    function Press-LoginControl([string[]]$names,[bool]$wasOn) {
        if(-not $UseUIA){Click-Label $app $names;return}
        $end=(Get-Date).AddSeconds(12)
        do {
            $node=Wait-Label $app $names -Exact
            $pattern=$null
            if($node.Current.IsEnabled -and $node.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$pattern)){
                if(($pattern.Current.ToggleState -eq [Windows.Automation.ToggleState]::On) -eq $wasOn){$pattern.Toggle();return}
            }
            Start-Sleep -Milliseconds 100
        }until((Get-Date) -ge $end)
        throw 'Expected an enabled visible login control in the original editor'
    }
    Press-LoginControl @('Einstellungen','Settings') $false
    $labels=@('Bei Anmeldung im Hintergrund starten','Start in background at login')
    Press-LoginControl $labels $false
    $end=(Get-Date).AddSeconds(10)
    do {
        $new=@(Get-ChildItem -LiteralPath $folder -Filter $pattern | Where-Object {$_.FullName -notin $existing})
        if($new.Count -ne 1){Start-Sleep -Milliseconds 120}
    } until($new.Count -eq 1 -or (Get-Date) -ge $end)
    if($new.Count -ne 1){throw 'Imported-profile startup shortcut was not created'}
    $entry=$new[0]
    $shell=New-Object -ComObject WScript.Shell
    $actual=$shell.CreateShortcut($entry.FullName)
    $expected='--autostart --profile "'+$profile+'" --expect-profile '+$env:IFW_LAUNCH_SELECTION
    if($actual.TargetPath -ine $gui -or $actual.Arguments -cne $expected -or
       $actual.Description -cne 'Immich Folder Watch Rust prototype autostart'){throw 'Incorrect imported-profile startup command'}
    $observed=@{name=$entry.Name;target=$actual.TargetPath;arguments=$actual.Arguments}
    if($env:IFW_GUIDED_LOGIN_ARCHIVE){
        [IO.File]::Copy($entry.FullName,$env:IFW_GUIDED_LOGIN_ARCHIVE,$true)
        $observed.sha256=(Get-FileHash -LiteralPath $entry.FullName).Hash.ToLowerInvariant()
        $observed.path=$entry.FullName
    }
    Press-LoginControl $labels $true
    $end=(Get-Date).AddSeconds(8)
    while([IO.File]::Exists($entry.FullName) -and (Get-Date) -lt $end){Start-Sleep -Milliseconds 100}
    if([IO.File]::Exists($entry.FullName)){throw 'Disabling startup kept the registered shortcut'}
    if($UseUIA){$observed.disabled=$true}
    return $observed
}

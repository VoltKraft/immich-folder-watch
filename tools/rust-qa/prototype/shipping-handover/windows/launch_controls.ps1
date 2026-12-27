function Start-Editor([string]$path){
    if ($path) {return Start-Process -FilePath $gui -PassThru -ArgumentList @('--profile',('"'+$path+'"'))}
    return Start-Process -FilePath $gui -PassThru
}
function Wait-Label([Diagnostics.Process]$app,[string[]]$names,[switch]$Exact,[switch]$Text,[hashtable]$Scan){
    $end=(Get-Date).AddSeconds(26)
    $readFailures=0
    $lastFailure=''
    if($Scan){
        $legacy=Test-LegacyScan $app.Path
        $observed='none'
    }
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
            $heading=$null
            foreach($node in $all){
                try{
                    $current=$node.Current
                    if($current.ProcessId -eq $app.Id -and -not $current.IsOffscreen){
                        $seen=$current.Name
                        if(-not $seen){continue}
                        if($Scan){
                            if($heading){
                                $row=Read-OverviewScan $heading $seen $legacy
                                if($row){
                                    if(Test-ScanCounts $row.counts $Scan){return $row}
                                    $observed=$row.canonical
                                }
                                break
                            }
                            if($seen -cin $names){$heading=$seen}
                            continue
                        }
                        foreach($name in $names){
                            if($seen -ceq $name -or (-not $Exact -and $seen.Contains($name))){
                                if($Text){return $seen}
                                return $node
                            }
                        }
                    }
                }catch [Windows.Automation.ElementNotAvailableException]{if($Scan){break}}
            }
        }
        Start-Sleep -Milliseconds 120
    } until((Get-Date) -ge $end)
    if($Scan){
        $expected=($Scan.Keys | Sort-Object | ForEach-Object {"$_=$($Scan[$_])"}) -join ','
        throw "Scan mismatch in $mode. Expected $expected. Last visible counts $observed. $lastFailure"
    }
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
function Test-LegacyScan([string]$exe){
    $path=Join-Path ([IO.Path]::GetDirectoryName($exe)) 'REVISION.txt'
    if(-not [IO.File]::Exists($path)){return $false}
    # Archived packages printed English counts even under the German heading.
    return [IO.File]::ReadAllText($path).Trim() -cin @(
        'fea47882d9e42d8743e26b331e1b099eb1ec18bf',
        '6d89e7d45497f7c485250cc57811d31cc8cd56e1',
        '6fb3f71156456944769cf20107ff49a8e343a022',
        '659dcc94dbef2d72ad33e375680aad1db17186ba',
        '473eca1e0359b33561aef7531243c9dc78895991',
        '79b81cc357eaf7b8f952a1cf05a1045775029d1c',
        '182d21a443d1ee9abe0ae5043bfc22d1c87e9c1d',
        '2261254c5fcbe74cb27efbfa78b8369025fac108',
        '81f5b6b017b1d6f78c35fee884c9349f79d9ddec',
        'f283d0e6a8b43f4bc7ac0f4132429d6e5c676a1c',
        '585aef446109c60de744f2f714b605a5a689c3d1',
        '56dfbd890bf3690a614017fdc23fbe450294cb2a',
        '232be0d66636c77c5d8ce756a8c21a63bbc0bd8b',
        'e581dd7649281132d55694a34c761c8917df1f6a',
        '289cac03b18a168014c4303bb42b8476f55056c2',
        '27e52c1f04b6fb208b27ff4e3ff0ab1c4e753e64'
    )
}
function Read-OverviewScan([string]$heading,[string]$line,[bool]$legacy){
    if($heading -cnotin @('Last scan','Letzter Durchlauf')){return}
    $keys=@('uploaded','downloaded','unchanged','pending','deleted','failed')
    $words=$keys
    if($heading -ceq 'Letzter Durchlauf' -and -not $legacy){
        $words=@('hochgeladen','heruntergeladen',('unver'+[char]0xe4+'ndert'),'ausstehend',('gel'+[char]0xf6+'scht'),'fehlgeschlagen')
    }
    $sep='  '+[char]0xb7+'  '
    $last=-1
    $counts=@{}
    $english=@()
    foreach($part in ($line -csplit $sep)){
        if($part -cnotmatch '\A(0|[1-9][0-9]*) ([^ ]+)\z'){return}
        $i=[array]::IndexOf($words,$Matches[2])
        [uint64]$number=0
        if($i -le $last -or -not [uint64]::TryParse($Matches[1],[ref]$number)){return}
        $last=$i
        $counts[$keys[$i]]=$number
        $english+="$number $($keys[$i])"
    }
    return @{heading=$heading;visible=$line;canonical=($english -join $sep);counts=$counts}
}
function Test-ScanCounts([hashtable]$counts,[hashtable]$expected){
    foreach($key in $expected.Keys){
        if(-not $counts.ContainsKey($key) -or $counts[$key] -ne $expected[$key]){return $false}
    }
    return $true
}
function Wait-Scan([Diagnostics.Process]$app,[hashtable]$expected){
    # The next visible label in this traversal must match. Never search the activity log.
    return Wait-Label $app @('Last scan','Letzter Durchlauf') -Scan $expected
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

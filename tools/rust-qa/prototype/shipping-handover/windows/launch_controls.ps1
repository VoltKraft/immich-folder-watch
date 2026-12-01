function Start-Editor([string]$path){
    if ($path) {return Start-Process -FilePath $gui -PassThru -ArgumentList @('--profile',('"'+$path+'"'))}
    return Start-Process -FilePath $gui -PassThru
}
function Wait-Label([Diagnostics.Process]$app,[string[]]$names,[switch]$Exact){
    $end=(Get-Date).AddSeconds(26)
    do{
        $app.Refresh()
        if($app.HasExited){throw "Editor exited before displaying the requested control ($mode)"}
        if($app.MainWindowHandle -ne 0){
            $root=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
            $all=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
            foreach($node in $all){
                try{
                    $current=$node.Current
                    if($current.ProcessId -eq $app.Id -and -not $current.IsOffscreen -and $current.Name){
                        foreach($name in $names){
                            if($current.Name -ceq $name -or (-not $Exact -and $current.Name.Contains($name))){return $node}
                        }
                    }
                }catch [Windows.Automation.ElementNotAvailableException]{}
            }
        }
        Start-Sleep -Milliseconds 120
    } until((Get-Date) -ge $end)
    throw "Missing requested visible control in $mode ($($names -join '/'))"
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

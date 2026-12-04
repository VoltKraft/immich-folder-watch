function Confirm-HttpOff{
    $node=Get-Control 'http' 'CheckBox'
    $p=$node.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern)
    if($p.Current.ToggleState -ne [Windows.Automation.ToggleState]::Off){throw 'The HTTP exception was enabled'}
}
function Test-UntrustedApply{
    Confirm-HttpOff
    Use-Control 'apply'
    $reason=Wait-LabelText $proc @('Verbindungsprüfung fehlgeschlagen','Connection check failed')
    $null=Get-Control 'apply' 'Button'
    if(-not (Field-Shows (Get-Control 'url' 'Edit') $env:IFW_TRIAL_URL)){throw 'The refused draft lost its URL'}
    $watchers=@(Watcher $proc).Count
    if($watchers -ne 0){throw 'A watcher was started for the refused TLS connection'}
    $record=@{reason=$reason;editorPid=$proc.Id;httpOff=$true;watchers=$watchers}
    $temp=Join-Path $env:IFW_TLS_WORK 'untrusted-ui.pending'
    [IO.File]::WriteAllText($temp,($record | ConvertTo-Json -Compress))
    [IO.File]::Move($temp,(Join-Path $env:IFW_TLS_WORK 'untrusted-ui.json'))
    $until=(Get-Date).AddSeconds(180)
    while(-not [IO.File]::Exists((Join-Path $env:IFW_TLS_WORK 'user-trust-ready'))){
        if([IO.File]::Exists((Join-Path $env:IFW_TLS_WORK 'abort-https-observer')) -or (Get-Date) -ge $until){
            throw 'The verification of the private account trust did not finish'
        }
        Start-Sleep -Milliseconds 150
    }
    Confirm-HttpOff
    return $reason
}
function Invoke-UserRoot([string]$stage){
    Add-Type -AssemblyName UIAutomationClient
    Add-Type -AssemblyName UIAutomationTypes
    $argsText='-NoProfile -NonInteractive -ExecutionPolicy Bypass -File "'+$env:IFW_ROOT_HELPER+'" '+$stage+
        ' "'+$env:IFW_ROOT_DER+'" '+$env:IFW_ROOT_SHA
    $err=Join-Path $env:IFW_TLS_WORK ("trust-"+$stage+"-error.txt")
    $process=Start-Process -FilePath "$PSHOME\powershell.exe" -ArgumentList $argsText -PassThru -WindowStyle Hidden -RedirectStandardError $err
    $null=$process.Handle
    $cert=[Security.Cryptography.X509Certificates.X509Certificate2]::new($env:IFW_ROOT_DER)
    try{
        $clicked=$false
        $until=(Get-Date).AddSeconds(125)
        while(-not $process.WaitForExit(200)){
            if((Get-Date) -ge $until){throw "Timed out waiting for the Windows user root store ($stage)"}
            if($stage -notin @('add','remove') -or $clicked){continue}
            $byPid=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ProcessIdProperty,$process.Id)
            $windows=[Windows.Automation.AutomationElement]::RootElement.FindAll([Windows.Automation.TreeScope]::Children,$byPid)
            foreach($window in $windows){
                if($window.Current.ClassName -cne '#32770' -or $window.Current.IsOffscreen){continue}
                $items=$window.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
                $text=($items | ForEach-Object {$_.Current.Name}) -join ' '
                if(-not $text.Contains('RW02-ca')){continue}
                if($stage -eq 'add' -and -not (($text -replace '[^a-fA-F0-9]','').ToUpperInvariant().Contains($cert.Thumbprint.ToUpperInvariant()))){
                    continue
                }
                $yes=@($items | Where-Object {$_.Current.AutomationId -ceq '6' -and $_.Current.Name -in @('Yes','Ja','&Yes','&Ja') -and $_.Current.IsEnabled})
                if($yes.Count -eq 1){
                    $yes[0].GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
                    $clicked=$true
                    break
                }
            }
        }
        $process.Refresh()
        if($process.ExitCode -ne 0){throw "The scoped Windows store operation failed ($stage): $([IO.File]::ReadAllText($err))"}
        @{operation=$stage;thumbprint=$cert.Thumbprint;confirmedWindowsPrompt=$clicked} | ConvertTo-Json -Compress
    }finally{
        if(-not $process.HasExited){$process.Kill();$process.WaitForExit()}
        $process.Dispose();$cert.Dispose()
    }
}

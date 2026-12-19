# Read and temporarily permit the existing notification switches in the disposable console.
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$root=[Windows.Automation.AutomationElement]::RootElement
$session=(Get-Process -Id $PID).SessionId
$allowed=@("$env:SystemRoot\ImmersiveControlPanel\SystemSettings.exe","$env:SystemRoot\System32\ApplicationFrameHost.exe")
function Windows-Settings {
    $items=$root.FindAll([Windows.Automation.TreeScope]::Children,[Windows.Automation.Condition]::TrueCondition)
    foreach($item in $items){
        try {
            $s=$item.Current
            if($s.Name -notin @('Settings','Einstellungen') -or $s.IsOffscreen -or -not $s.NativeWindowHandle){continue}
            $p=Get-Process -Id $s.ProcessId -ErrorAction SilentlyContinue
            if($p -and $p.SessionId -eq $session -and $p.Path -in $allowed){$item}
        }catch [Windows.Automation.ElementNotAvailableException]{}
    }
}
if(@(Windows-Settings).Count){throw 'Settings was already open before the fixture'}
Start-Process 'ms-settings:notifications'
$end=(Get-Date).AddSeconds(24)
do {$win=@(Windows-Settings);if($win.Count -eq 1){break};Start-Sleep -Milliseconds 180} until((Get-Date) -ge $end)
if($win.Count -ne 1){throw 'Did not find the requested notification Settings window'}
$win=$win[0]
function Read-Switch([string]$id) {
    $selector=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::AutomationIdProperty,$id)
    $node=$win.FindFirst([Windows.Automation.TreeScope]::Descendants,$selector)
    if($node -and -not $node.Current.IsOffscreen){
        $p=$null
        if($node.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$p)){return $p}
    }
}
try {
    $ids=@{master='SystemSettings_Notifications_ShowAppNotifications_ToggleSwitch';dnd='SystemSettings_Notifications_QuietHours_MuteNotification_Enabled_ToggleSwitch'}
    $before=@{};$after=@{};$expected=if($env:IFW_NOTICE_RESTORE){$env:IFW_NOTICE_RESTORE|ConvertFrom-Json}else{[pscustomobject]@{master='On';dnd='Off'}}
    foreach($key in @('master','dnd')){
        $end=(Get-Date).AddSeconds(8)
        do{$provider=Read-Switch $ids[$key];if($provider){break};Start-Sleep -Milliseconds 170} until((Get-Date) -ge $end)
        if(-not $provider){throw "No native Settings control for $key"}
        $before[$key]=$provider.Current.ToggleState.ToString()
        if($before[$key] -ne $expected.$key){
            $provider.Toggle()
            $end=(Get-Date).AddSeconds(5)
            do {Start-Sleep -Milliseconds 130;$provider=Read-Switch $ids[$key]} until(($provider -and $provider.Current.ToggleState.ToString() -ceq $expected.$key) -or (Get-Date) -ge $end)
        }
        $after[$key]=$provider.Current.ToggleState.ToString()
        if($after[$key] -cne $expected.$key){throw "Notification switch $key did not reach requested state"}
    }
    @{before=$before;after=$after;pid=$win.Current.ProcessId}|ConvertTo-Json -Compress
}finally{
    $win.GetCurrentPattern([Windows.Automation.WindowPattern]::Pattern).Close()
}

$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
$gui=$env:IFW_EDITOR_EXE
$profile=$env:IFW_TEST_PROFILE
$mode='offline version and saved language'
$de=$env:IFW_TEST_LANGUAGE -ceq 'DE'
$settings=if($de){'Einstellungen'}else{'Settings'}
$language=if($de){'Sprache'}else{'Language'}
$selected=if($de){'Deutsch'}else{'English'}
$check=if($de){'Nach Updates suchen'}else{'Check for updates'}
$version=$env:IFW_TEST_VERSION
$app=if($de){Start-Editor $profile}else{Start-Editor ''}
function Find-Control([string]$name,[string]$kind) {
    $root=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
    $query=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$name)
    foreach($node in $root.FindAll([Windows.Automation.TreeScope]::Descendants,$query)){
        try {
            $s=$node.Current
            if($s.ProcessId -eq $app.Id -and -not $s.IsOffscreen -and $s.IsEnabled -and
               ($kind -eq '' -or $s.ControlType.ProgrammaticName -eq "ControlType.$kind")){return $node}
        }catch [Windows.Automation.ElementNotAvailableException]{}
    }
}
function Scroll-To([string]$name,[string]$kind) {
    for($i=0;$i -lt 24;$i++){
        $node=Find-Control $name $kind
        if($node){return $node}
        $r=([Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)).Current.BoundingRectangle
        $x=[int]($r.Left+.73*$r.Width)
        $y=[int]($r.Top+.65*$r.Height)
        if(-not [NativeEditor]::Active($app.Id)){throw 'The observed window lost foreground focus'}
        $delta=if($i -lt 12){-360}else{360}
        if(-not [NativeEditor]::Wheel($app.Id,$x,$y,$delta)){throw 'The editor does not own the scroll point'}
        Start-Sleep -Milliseconds 180
    }
    throw "Missing $kind $name in current editor"
}
function Use-SettingsControl($node,[string]$action) {
    $s=$node.Current
    if($s.ProcessId -ne $app.Id -or $s.IsOffscreen -or -not $s.IsEnabled){
        throw "The $action control does not belong to the visible test editor"
    }
    $pattern=$null
    if($action -in 'Expand','Collapse' -and
       $node.TryGetCurrentPattern([Windows.Automation.ExpandCollapsePattern]::Pattern,[ref]$pattern)){
        if($action -eq 'Expand'){$pattern.Expand()}else{$pattern.Collapse()}
    }elseif($action -eq 'Select' -and
            $node.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$pattern)){
        if($pattern.Current.ToggleState -ne [Windows.Automation.ToggleState]::On){$pattern.Toggle()}
    }elseif($action -eq 'Select' -and
            $node.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern,[ref]$pattern)){
        $pattern.Select()
    }elseif($node.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$pattern)){
        $pattern.Invoke()
    }else{throw "The $action action is unavailable on $($s.Name)"}
}
try {
    $null=$app.Handle
    $initial=Wait-LabelText $app @($version) -Exact
    $shell=New-Object -ComObject WScript.Shell
    $null=$shell.AppActivate($app.Id)
    Use-SettingsControl (Wait-Label $app @($settings) -Exact) 'Select'
    $combo=Scroll-To $language 'ComboBox'
    Use-SettingsControl $combo 'Expand'
    $choice=Wait-Label $app @($selected) -Exact
    $pattern=$null
    if($choice.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$pattern)){
        $state=[string]$pattern.Current.ToggleState
    }elseif($choice.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern,[ref]$pattern)){
        $state=if($pattern.Current.IsSelected){'Selected'}else{'Unselected'}
    }else{throw "The saved language option $selected has no selectable state"}
    if($state -notin 'On','Selected'){throw "Expected $selected to be selected, saw $state"}
    Use-SettingsControl (Scroll-To $language 'ComboBox') 'Collapse'
    Start-Sleep -Milliseconds 150
    $profileSeen=(Scroll-To $profile 'Text').Current.Name
    $node=Scroll-To $check 'Button'
    $attempts=@(Get-Content -LiteralPath $env:IFW_PROXY_LOG).Count
    if($attempts -lt 1){throw 'Initial release lookup did not reach the private proxy'}
    $before=Wait-LabelText $app @($version) -Exact
    (Scroll-To $check 'Button').GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
    $until=(Get-Date).AddSeconds(16)
    do{
        Start-Sleep -Milliseconds 100
        $requests=@(Get-Content -LiteralPath $env:IFW_PROXY_LOG).Count
        $idle=Find-Control $check 'Button'
    }until(($requests -gt $attempts -and $idle) -or (Get-Date) -ge $until)
    if($requests -le $attempts -or -not $idle){throw 'The manual release check did not finish through the refusing proxy'}
    $after=Wait-LabelText $app @($version) -Exact
    $process=Get-CimInstance Win32_Process -Filter ('ProcessId='+$app.Id)
    if($process.ExecutablePath -ine $gui){throw 'Unexpected observed editor image'}
    $evidence=@{saved=$env:IFW_TEST_LANGUAGE;profile=$profileSeen;selection=$selected;state=$state;
        header=$initial;before=$before;after=$after;editor=$process.ExecutablePath;editorPid=$app.Id;
        session=$process.SessionId;command=$process.CommandLine;initialRequests=$attempts;manualRequests=($requests-$attempts)}
    Quit-Editor $app
    $evidence | ConvertTo-Json -Compress
}finally{
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit()}
    $app.Dispose()
}

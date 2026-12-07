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
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class LanguageWindow {
    [StructLayout(LayoutKind.Sequential)] struct Point {public int X,Y;}
    [StructLayout(LayoutKind.Sequential)] struct Rect {public int Left,Top,Right,Bottom;}
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr window,out uint process);
    [DllImport("user32")] static extern bool GetClientRect(IntPtr window,out Rect bounds);
    [DllImport("user32")] static extern bool ClientToScreen(IntPtr window,ref Point point);
    [DllImport("user32")] static extern bool PostMessage(IntPtr window,uint msg,IntPtr wp,IntPtr lp);
    static IntPtr Coordinates(Point p) {return (IntPtr)((p.X & 65535) | ((p.Y & 65535) << 16));}
    public static bool Scroll(IntPtr window,uint expected,int delta) {
        uint pid;
        Rect bounds;
        if(GetWindowThreadProcessId(window,out pid)==0 || pid!=expected || !GetClientRect(window,out bounds))return false;
        Point p=new Point {X=bounds.Right*3/4,Y=bounds.Bottom*2/3};
        if(!PostMessage(window,0x0200,IntPtr.Zero,Coordinates(p)) || !ClientToScreen(window,ref p))return false;
        return PostMessage(window,0x020a,(IntPtr)(delta<<16),Coordinates(p));
    }
}
'@
function Find-Control([string]$name,[string]$kind) {
    $root=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
    $query=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$name)
    foreach($node in $root.FindAll([Windows.Automation.TreeScope]::Descendants,$query)){
        try {
            $s=$node.Current
            if($s.ProcessId -ne $app.Id -or -not $s.IsEnabled -or
               ($kind -ne '' -and $s.ControlType.ProgrammaticName -ne "ControlType.$kind")){continue}
            if(-not $s.IsOffscreen){return $node}
            $scroll=$null
            if($node.TryGetCurrentPattern([Windows.Automation.ScrollItemPattern]::Pattern,[ref]$scroll)){
                $scroll.ScrollIntoView()
            }
        }catch [Windows.Automation.ElementNotAvailableException]{}
    }
}
function Scroll-To([string]$name,[string]$kind) {
    for($i=0;$i -lt 24;$i++){
        $node=Find-Control $name $kind
        if($node){return $node}
        # Wait for the next layout before scrolling below the fold. Send navigation
        # only to the measured editor HWND, including when Explorer owns foreground focus.
        if($i -ge 3){
            $delta=if($i -lt 14){-360}else{360}
            if(-not [LanguageWindow]::Scroll($app.MainWindowHandle,$app.Id,$delta)){throw 'The observed editor window changed'}
        }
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
    $phase='opening the selected profile'
    $initial=Wait-LabelText $app @($version) -Exact
    $window=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
    $pattern=$null
    if($window.TryGetCurrentPattern([Windows.Automation.WindowPattern]::Pattern,[ref]$pattern) -and $pattern.Current.CanMaximize){
        $pattern.SetWindowVisualState([Windows.Automation.WindowVisualState]::Maximized)
    }
    $phase='opening Settings'
    Use-SettingsControl (Wait-Label $app @($settings) -Exact) 'Select'
    $phase='reading the Language combo box'
    $combo=Scroll-To $language 'ComboBox'
    $pattern=$null
    if($combo.TryGetCurrentPattern([Windows.Automation.ValuePattern]::Pattern,[ref]$pattern)){
        $observedChoice=$pattern.Current.Value
        if($observedChoice -cne $selected){throw "Expected visible $selected, read $observedChoice"}
        $state='Value'
    }else{
        Use-SettingsControl $combo 'Expand'
        $choice=Wait-Label $app @($selected) -Exact
        $observedChoice=$choice.Current.Name
        if($choice.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$pattern)){
            $state=[string]$pattern.Current.ToggleState
        }elseif($choice.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern,[ref]$pattern)){
            $state=if($pattern.Current.IsSelected){'Selected'}else{'Unselected'}
        }else{throw "The saved language option $selected has no selectable state"}
        if($state -notin 'On','Selected'){throw "Expected $selected to be selected, saw $state"}
        Use-SettingsControl (Scroll-To $language 'ComboBox') 'Collapse'
    }
    Start-Sleep -Milliseconds 150
    $phase='reading the profile path'
    $profileSeen=(Scroll-To $profile 'Text').Current.Name
    $phase='repeating the offline release lookup'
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
    $evidence=@{saved=$env:IFW_TEST_LANGUAGE;profile=$profileSeen;selection=$observedChoice;state=$state;
        header=$initial;before=$before;after=$after;editor=$process.ExecutablePath;editorPid=$app.Id;
        session=$process.SessionId;userUiCulture=[Globalization.CultureInfo]::CurrentUICulture.Name;command=$process.CommandLine;initialRequests=$attempts;manualRequests=($requests-$attempts)}
    $phase='quitting the editor'
    Quit-Editor $app
    $evidence | ConvertTo-Json -Compress
}catch{
    $reason=$_.Exception.Message
    try {
        $root=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
        $rows=foreach($node in $root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)){
            try {
                $s=$node.Current
                if($s.ProcessId -eq $app.Id -and $s.Name -and $s.Name.Length -lt 85){
                    "$($s.ControlType.ProgrammaticName.Replace('ControlType.',''))=$($s.Name) (off=$($s.IsOffscreen))"
                }
            }catch [Windows.Automation.ElementNotAvailableException]{}
        }
        $tree=($rows | Select-Object -Last 32) -join ', '
    } catch {$tree='UI Automation unavailable'}
    [Console]::Error.WriteLine("$phase / $($env:IFW_TEST_LANGUAGE) in PID $($app.Id): $reason. Controls: $tree")
    exit 1
}finally{
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit()}
    $app.Dispose()
}

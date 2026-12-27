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
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class LanguageKeys {
    [StructLayout(LayoutKind.Sequential)] struct Key { public ushort Vk,Scan; public uint Flags,Time; public UIntPtr Extra; }
    [StructLayout(LayoutKind.Explicit,Size=40)] struct Input {
        [FieldOffset(0)] public uint Type;
        [FieldOffset(8)] public Key Key;
    }
    [DllImport("user32")] static extern uint SendInput(uint count,Input[] input,int size);
    [DllImport("user32")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr window,out uint process);
    [DllImport("user32")] static extern short GetAsyncKeyState(int key);
    [DllImport("kernel32")] public static extern uint WTSGetActiveConsoleSessionId();
    static Input Event(ushort key,bool up) {
        return new Input {Type=1,Key=new Key {Vk=key,Flags=up ? 2u : 0u}};
    }
    public static void Press(IntPtr window,uint expected,string action) {
        Input[] keys;
        switch(action) {
            case "Tab": keys=new[]{Event(9,false),Event(9,true)};break;
            case "Shift+Tab": keys=new[]{Event(16,false),Event(9,false),Event(9,true),Event(16,true)};break;
            case "Space": keys=new[]{Event(32,false),Event(32,true)};break;
            default: throw new ArgumentException("Unexpected navigation key");
        }
        foreach (int vk in new[]{9,16,17,18,32,91,92})
            if(GetAsyncKeyState(vk)<0)throw new InvalidOperationException("Keyboard already in use");
        uint pid;
        if(window==IntPtr.Zero || GetWindowThreadProcessId(window,out pid)==0 || pid!=expected ||
           GetForegroundWindow()!=window)throw new InvalidOperationException("Lost the foreground editor");
        if(SendInput((uint)keys.Length,keys,Marshal.SizeOf(typeof(Input)))!=keys.Length)
            throw new InvalidOperationException("Incomplete navigation input");
    }
}
'@
function Read-Focus([string]$action,[string]$name,[string]$kind,[bool]$password=$false) {
    $until=[DateTime]::UtcNow.AddSeconds(8)
    $requested=$false
    do {
        try {
            if(-not [NativeEditor]::Foreground($app.Id,$hwnd)){
                if($action -ne 'Focus'){throw 'Editor lost foreground during keyboard navigation'}
                $null=$shell.AppActivate($app.Id)
            }
            $node=Find-Control $name $kind
            if($node){
                $s=$node.Current
                if($s.HasKeyboardFocus -and [NativeEditor]::Foreground($app.Id,$hwnd)){
                    if(-not $s.IsKeyboardFocusable -or $s.IsPassword -ne $password){throw "Wrong focus or password flags on $name"}
                    return @{action=$action; name=$s.Name; kind=$s.ControlType.ProgrammaticName;
                             pid=$s.ProcessId; masked=$s.IsPassword; focused=$s.HasKeyboardFocus}
                }
                # Only the two anchors may receive programmatic focus.
                if($action -eq 'Focus' -and -not $requested -and [NativeEditor]::Foreground($app.Id,$hwnd)){
                    try{$node.SetFocus();$requested=$true}catch [InvalidOperationException]{}
                }
            }
        }catch [Windows.Automation.ElementNotAvailableException]{}
        Start-Sleep -Milliseconds 100
    }until([DateTime]::UtcNow -ge $until)
    throw "No visible focused $kind '$name' after $action"
}
function Check-Navigation {
    $hwnd=$app.MainWindowHandle
    if($app.SessionId -le 0 -or $app.SessionId -ne [LanguageKeys]::WTSGetActiveConsoleSessionId()){
        throw 'Expected the active local console session'
    }
    $shell=New-Object -ComObject WScript.Shell
    if($de){
        $overview='Übersicht';$folders='Ordner';$connection='Verbindung'
        $url='Immich-API-Adresse';$key='API-Schlüssel'
    }else{
        $overview='Overview';$folders='Folders';$connection='Connection'
        $url='Immich API URL';$key='API key'
    }
    Read-Focus 'Focus' $overview 'Button'
    [LanguageKeys]::Press($hwnd,$app.Id,'Tab')
    Read-Focus 'Tab' $folders 'Button'
    [LanguageKeys]::Press($hwnd,$app.Id,'Tab')
    Read-Focus 'Tab' $connection 'Button'
    if(Find-Control $url 'Edit'){throw 'Connection already open before Space'}
    [LanguageKeys]::Press($hwnd,$app.Id,'Space')
    $field=(Scroll-To $url 'Edit').Current
    @{action='Space'; name=$field.Name; kind=$field.ControlType.ProgrammaticName;
      pid=$field.ProcessId; masked=$field.IsPassword}
    Read-Focus 'Focus' $url 'Edit'
    [LanguageKeys]::Press($hwnd,$app.Id,'Tab')
    Read-Focus 'Tab' $key 'Edit' $true
    [LanguageKeys]::Press($hwnd,$app.Id,'Shift+Tab')
    Read-Focus 'Shift+Tab' $url 'Edit'
}
$app=if($de){Start-Editor $profile}else{Start-Editor ''}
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
    $phase='checking keyboard navigation and localized accessible fields'
    $navigation=@(Check-Navigation)
    $process=Get-CimInstance Win32_Process -Filter ('ProcessId='+$app.Id)
    if($process.ExecutablePath -ine $gui){throw 'Unexpected observed editor image'}
    $evidence=@{saved=$env:IFW_TEST_LANGUAGE;profile=$profileSeen;selection=$observedChoice;state=$state;navigation=$navigation;
        consoleSession=[LanguageKeys]::WTSGetActiveConsoleSessionId();
        header=$initial;before=$before;after=$after;editor=$process.ExecutablePath;editorPid=$app.Id;
        session=$process.SessionId;userUiCulture=[Globalization.CultureInfo]::CurrentUICulture.Name;command=$process.CommandLine;initialRequests=$attempts;manualRequests=($requests-$attempts)}
    $phase='quitting the editor'
    Quit-Editor $app
    $evidence | ConvertTo-Json -Depth 5 -Compress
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

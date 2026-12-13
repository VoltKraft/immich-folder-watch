# The observer prepends the redacted status writer, NativeEditor and UIA helpers.
function Assert-Reader($process,[int]$session) {
    # NVDA's proxy DLL can outlive the private profile. The fixed program
    # directory is created separately on the same disposable guest disk.
    Set-ReaderStage 'reader-image'
    if ($process.Path -ine 'C:\ifw-ui\nvda-program\portable\nvda.exe' -or $process.HasExited){
        throw 'Unexpected portable reader'
    }
    Set-ReaderStage 'reader-session'
    if ($process.SessionId -ne $session -or $session -le 0){throw 'Wrong reader session'}
}
function Wait-Cue([string]$name) {
    if ($name.EndsWith('.spoken')){Set-ReaderStage 'speech'}
    $end=[DateTime]::UtcNow.AddSeconds(12)
    do {
        if ($app.HasExited -or $reader.HasExited -or [IO.File]::Exists((Join-Path $cues 'abort'))){throw 'Stopped'}
        if ([IO.File]::Exists((Join-Path $cues $name))){return}
        Start-Sleep -Milliseconds 50
    }until([DateTime]::UtcNow -gt $end)
    throw 'Timed out waiting for the speech observer'
}
function Arm-Cue([string]$name) {
    Set-ReaderStage 'cue-ready'
    [IO.File]::WriteAllText((Join-Path $cues ($name+'.ready')),'')
    Wait-Cue ($name+'.go')
    Set-ReaderStage 'input'
}
function Focused([string]$name,[string]$role,[bool]$masked) {
    $end=[DateTime]::UtcNow.AddSeconds(8)
    do {
        if (-not [NativeEditor]::Foreground($app.Id,$hwnd)){throw 'Lost foreground window'}
        try {
            $node=Find-Control $name $role
            if ($node) {
                $s=$node.Current
                if ($s.HasKeyboardFocus -and $s.IsKeyboardFocusable -and $s.ProcessId -eq $app.Id -and
                    $s.Name -ceq $name -and $s.IsPassword -eq $masked){return $node}
            }
        }catch [Windows.Automation.ElementNotAvailableException]{}
        Start-Sleep -Milliseconds 60
    }until([DateTime]::UtcNow -gt $end)
    throw 'Missing focused editor control'
}
function Observe-Focus([string]$action,[string]$name,[string]$role,[bool]$masked) {
    Set-ReaderStage 'focus'
    $s=(Focused $name $role $masked).Current
    return @{name=$s.Name;role=$s.ControlType.ProgrammaticName;pid=$s.ProcessId;
             focused=$s.HasKeyboardFocus;masked=$s.IsPassword;action=$action}
}
function Press([string]$name,[string]$keys) {
    $null=Focused $name 'Edit' ($name -ceq $password)
    if (-not [NativeEditor]::Foreground($app.Id,$hwnd) -or $reader.HasExited -or
        [Windows.Forms.Control]::ModifierKeys -ne [Windows.Forms.Keys]::None){throw 'Not ready for keyboard input'}
    [Windows.Forms.SendKeys]::SendWait($keys)
}
function Providers {
    $field=Focused $password 'Edit' $true
    $result=@{}
    foreach ($kind in @('Value','Text')) {
        $pattern=$null
        $id=if ($kind -eq 'Value'){[Windows.Automation.ValuePattern]::Pattern}else{[Windows.Automation.TextPattern]::Pattern}
        if (-not $field.TryGetCurrentPattern($id,[ref]$pattern)){
            $result[$kind]='unavailable'
            continue
        }
        try {
            $value=if ($kind -eq 'Value'){$pattern.Current.Value}else{$pattern.DocumentRange.GetText(8)}
        }catch [InvalidOperationException]{
            $result[$kind]='refused'
            continue
        }
        if ($value -and $value -cne ([string][char]0x2022 * 3)){throw 'Unexpected protected provider output'}
        $result[$kind]=if ($value){'three-masks'}else{'empty'}
    }
    return $result
}
function Invoke-Button([string]$name) {
    $button=Wait-Label $app @($name) -Exact
    $button.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
}
function Read-PagePoint {
    $app.Refresh()
    if ($app.HasExited -or $reader.HasExited -or $app.MainWindowHandle -ne $hwnd){
        throw 'Editor or reader changed during selection'
    }
    $state=(Find-Control $page 'Button').Current
    $box=$state.BoundingRectangle
    if (-not $state -or $state.ProcessId -ne $app.Id -or $state.Name -cne $page -or
        $state.ControlType.ProgrammaticName -cne 'ControlType.Button' -or
        $state.IsOffscreen -or -not $state.IsEnabled -or $box.Width -lt 4 -or $box.Height -lt 4){
        throw 'No visible Connection button for this editor'
    }
    return @{X=[int]($box.Left+$box.Width/2);Y=[int]($box.Top+$box.Height/2)}
}
function Test-IdlePointer {
    return ([Windows.Forms.Control]::ModifierKeys -eq [Windows.Forms.Keys]::None -and
            [Windows.Forms.Control]::MouseButtons -eq [Windows.Forms.MouseButtons]::None)
}
function Select-ReaderWindow {
    # A previous editor can own the last input. Use a single ordinary click
    # on this editor's Connection tab before arming any speech observations.
    if ([NativeEditor]::Foreground($app.Id,$hwnd)){return 'initial'}
    Start-Sleep -Milliseconds 500
    if ([NativeEditor]::Foreground($app.Id,$hwnd)){return 'initial'}
    Set-ReaderStage 'page-point'
    $target=Read-PagePoint
    $saved=New-Object NativeEditor+Point
    if ($prior -eq [IntPtr]::Zero -or -not (Test-IdlePointer) -or -not [NativeEditor]::GetCursorPos([ref]$saved)){
        throw 'No physical cursor position'
    }
    try {
        Set-ReaderStage 'page-aim'
        if (-not [ReaderPointer]::Aim($app.Id,$hwnd,$target.X,$target.Y)){throw 'Button covered'}
        Start-Sleep -Milliseconds 180
        Set-ReaderStage 'page-click'
        $now=Read-PagePoint
        if ($now.X -ne $target.X -or $now.Y -ne $target.Y -or -not (Test-IdlePointer) -or
            -not [ReaderPointer]::Click($app.Id,$hwnd,$now.X,$now.Y)){throw 'Click target changed'}
        Set-ReaderStage 'foreground'
        $end=[DateTime]::UtcNow.AddSeconds(6)
        while (-not [NativeEditor]::Foreground($app.Id,$hwnd)){
            if ($app.HasExited -or $reader.HasExited -or [DateTime]::UtcNow -gt $end){throw 'No initial foreground editor'}
            Start-Sleep -Milliseconds 100
        }
        return 'page-click'
    } finally {
        [NativeEditor]::Restore($saved)
    }
}
$app=$null
$reader=$null
try {
    Set-ReaderStage 'identity'
    [Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class ReaderPointer {
    [StructLayout(LayoutKind.Sequential)] struct Point {public int X,Y;}
    [DllImport("user32")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr window,out uint process);
    [DllImport("user32")] static extern bool IsIconic(IntPtr window);
    [DllImport("user32")] static extern bool IsWindowVisible(IntPtr window);
    [DllImport("user32")] static extern IntPtr WindowFromPoint(Point pt);
    [DllImport("user32")] static extern bool GetCursorPos(out Point pt);
    [DllImport("user32")] static extern bool SetCursorPos(int x,int y);
    [DllImport("user32")] static extern void mouse_event(uint flags,uint x,uint y,uint data,UIntPtr extra);
    static uint Owner(IntPtr h) {
        uint pid;
        return GetWindowThreadProcessId(h,out pid)==0 ? 0 : pid;
    }
    public static string State(uint app,IntPtr h,uint reader) {
        IntPtr front=GetForegroundWindow();
        uint owner=Owner(front);
        string target=Owner(h)!=app ? "changed" : !IsWindowVisible(h) ? "hidden" : IsIconic(h) ? "iconic" : "visible";
        string active=front==IntPtr.Zero ? "none" : front==h ? "editor" :
                      owner==app ? "sibling" : owner==reader ? "reader" : "other";
        return target+"/"+active;
    }
    static bool Hit(uint app,IntPtr h,Point p) {
        return h!=IntPtr.Zero && Owner(h)==app && IsWindowVisible(h) && !IsIconic(h) && WindowFromPoint(p)==h;
    }
    public static bool Aim(uint app,IntPtr h,int x,int y) {
        return Hit(app,h,new Point {X=x,Y=y}) && SetCursorPos(x,y);
    }
    public static bool Click(uint app,IntPtr h,int x,int y) {
        Point p;
        if(!GetCursorPos(out p) || p.X!=x || p.Y!=y || !Hit(app,h,p))return false;
        mouse_event(2,0,0,0,UIntPtr.Zero);
        mouse_event(4,0,0,0,UIntPtr.Zero);
        return true;
    }
}
'@
    $mode='private NVDA'
    $gui=$env:IFW_EDITOR_EXE
    $language=$env:IFW_READER_LANGUAGE
    $profile=Join-Path $cues 'profile'
    if ($env:USERNAME -ine 'ifw-ui' -or $env:COMPUTERNAME -ine 'IFW-DESKTOP-QA' -or
        $gui -ine 'C:\ifw-ui\app\immich-folder-watch.exe'){throw 'Wrong guest or editor'}
    $reader=Get-Process -Id ([int]$env:IFW_READER_PID)
    $session=(Get-Process -Id $PID).SessionId
    Assert-Reader $reader $session
    Set-ReaderStage 'language'
    if ($language -ceq 'de'){
        $page='Verbindung';$address='Immich-API-Adresse';$password='API-Schlüssel'
        $show='API-Schlüssel anzeigen';$quit='Beenden';$discard='Verwerfen und beenden'
    }elseif ($language -ceq 'en'){
        $page='Connection';$address='Immich API URL';$password='API key'
        $show='Show API key';$quit='Quit';$discard='Discard and quit'
    }else{throw 'Wrong editor language'}
    Set-ReaderStage 'editor-start'
    $app=Start-Editor $profile
    $null=$app.Handle
    Set-ReaderStage 'editor-window'
    $null=Wait-Label $app @($page) -Exact
    if ($app.SessionId -ne $session -or $app.Path -ine $gui){throw 'Unexpected product image'}
    $hwnd=$app.MainWindowHandle
    Set-ReaderStage 'foreground'
    $selection=Select-ReaderWindow
    if (-not [NativeEditor]::Foreground($app.Id,$hwnd)){throw 'Foreground changed after selection'}
    Set-ReaderStage 'select-page'
    Use-SettingsControl (Scroll-To $page 'Button') 'Select'
    $null=Scroll-To $address 'Edit'
    # Even if the page selected the first editor, require fresh focus speech.
    Set-ReaderStage 'page-focus'
    (Scroll-To $page 'Button').SetFocus()
    $null=Focused $page 'Button' $false
    $focus=@()
    Arm-Cue 'address'
    (Scroll-To $address 'Edit').SetFocus()
    $focus+=Observe-Focus 'Focus' $address 'Edit' $false
    Wait-Cue 'address.spoken'
    Arm-Cue 'password'
    Press $address '{TAB}'
    $focus+=Observe-Focus 'Tab' $password 'Edit' $true
    Wait-Cue 'password.spoken'
    $count=0
    foreach ($letter in @('x','y','z')){
        $count++
        Arm-Cue "mask-$count"
        Press $password $letter
        Wait-Cue "mask-$count.spoken"
    }
    Set-ReaderStage 'providers'
    $checks=Providers
    Arm-Cue 'reveal'
    Press $password '{TAB}'
    $focus+=Observe-Focus 'Tab' $show 'CheckBox' $false
    Wait-Cue 'reveal.spoken'
    Set-ReaderStage 'toggle'
    $toggle=(Focused $show 'CheckBox' $false).GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern)
    if ($toggle.Current.ToggleState -ne [Windows.Automation.ToggleState]::Off){throw 'Replacement was revealed'}
    if (-not (Scroll-To $password 'Edit').Current.IsPassword){throw 'Password protection lost on Tab'}
    Set-ReaderStage 'quit'
    Invoke-Button $quit
    Set-ReaderStage 'discard'
    Invoke-Button $discard
    Set-ReaderStage 'exit'
    if (-not $app.WaitForExit(15000) -or $app.ExitCode -ne 0){throw 'Dirty editor did not Quit normally'}
    @{language=$language;session=$session;readerPid=$reader.Id;editorPid=$app.Id;focus=$focus;selection=$selection;
      providers=$checks;revealChecked=$false;quitExit=$app.ExitCode} | ConvertTo-Json -Depth 5 -Compress
}catch{
    Save-ReaderFault $_
    if ($app -and $reader -and $hwnd){
        try {
            $state=[ReaderPointer]::State($app.Id,$hwnd,$reader.Id)
            [IO.File]::WriteAllText((Join-Path $cues 'window'),$state,[Text.Encoding]::ASCII)
        }catch{}
    }
    throw
}finally{
    if ($app){
        if (-not $app.HasExited){$app.Kill();$app.WaitForExit()}
        $app.Dispose()
    }
    if ($reader){$reader.Dispose()}
}

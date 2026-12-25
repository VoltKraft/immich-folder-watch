Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class SettingsWindow {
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
            if(-not [SettingsWindow]::Scroll($app.MainWindowHandle,$app.Id,$delta)){throw 'The observed editor window changed'}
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

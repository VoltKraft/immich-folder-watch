Add-Type -AssemblyName System.Drawing
Add-Type -AssemblyName System.Windows.Forms
Add-Type -TypeDefinition @"
using System;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Text;
public static class NoticeSurface {
    public struct Row { public IntPtr Handle; public int Pid; public string Class, Title; public int Left,Top,Right,Bottom; }
    delegate bool Each(IntPtr h, IntPtr param);
    [StructLayout(LayoutKind.Sequential)] struct Rect {public int Left,Top,Right,Bottom;}
    [StructLayout(LayoutKind.Sequential)] struct Pixel {public int X,Y;}
    [DllImport("user32")] static extern bool EnumWindows(Each f,IntPtr p);
    [DllImport("user32")] static extern IntPtr WindowFromPoint(Pixel p);
    [DllImport("user32")] static extern IntPtr GetAncestor(IntPtr h,uint flags);
    [DllImport("user32")] static extern int GetSystemMetrics(int index);
    [DllImport("user32")] static extern void keybd_event(byte key, byte scan, uint flags, UIntPtr extra);
    public static void OpenNotificationCenter() {
        keybd_event(0x5b,0,0,UIntPtr.Zero);
        try {keybd_event(0x4e,0,0,UIntPtr.Zero);keybd_event(0x4e,0,2,UIntPtr.Zero);}
        finally {keybd_event(0x5b,0,2,UIntPtr.Zero);}
    }
    [DllImport("user32")] static extern bool IsWindowVisible(IntPtr h);
    [DllImport("user32")] static extern bool GetWindowRect(IntPtr h,out Rect r);
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr h,out int pid);
    [DllImport("user32",CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h,StringBuilder s,int n);
    [DllImport("user32",CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr h,StringBuilder s,int n);
    public static Row[] Visible(int[] owners) {
        var rows=new List<Row>();
        var seen=new HashSet<IntPtr>();
        Each sample=delegate(IntPtr h,IntPtr p) {
            if(!seen.Add(h))return true;
            int pid; GetWindowThreadProcessId(h,out pid);
            if(Array.IndexOf(owners,pid)<0 || !IsWindowVisible(h))return true;
            Rect r;if(!GetWindowRect(h,out r)||r.Right<=r.Left||r.Bottom<=r.Top)return true;
            var n=new StringBuilder(160);var title=new StringBuilder(512);
            GetClassName(h,n,n.Capacity);GetWindowText(h,title,title.Capacity);
            rows.Add(new Row{Handle=h,Pid=pid,Class=n.ToString(),Title=title.ToString(),
                             Left=r.Left,Top=r.Top,Right=r.Right,Bottom=r.Bottom});
            return true;
        };
        EnumWindows(sample,IntPtr.Zero);
        int right=GetSystemMetrics(0),bottom=GetSystemMetrics(1);
        for(int x=right-20;x>Math.Max(0,right-540);x-=60)
            for(int y=bottom-58;y>Math.Max(0,bottom-430);y-=32)
                sample(GetAncestor(WindowFromPoint(new Pixel{X=x,Y=y}),2),IntPtr.Zero);
        return rows.ToArray();
    }
}
"@
$gui=$env:IFW_NOTICE_GUI
$mode='notification activation'
$expect=$env:IFW_NOTICE_EXPECT
$dir=$env:IFW_NOTICE_AREA
$stderr=Join-Path $dir 'stderr'
$old=$env:IFW_NOTICE_OLD -eq '1'
$owners=@(Get-Process explorer,ShellExperienceHost,ShellHost -ErrorAction SilentlyContinue | Where-Object SessionId -eq (Get-Process -Id $PID).SessionId | Select-Object -ExpandProperty Id)
function Snapshot([string]$name) {
    $bounds=[Windows.Forms.Screen]::PrimaryScreen.Bounds
    $bmp=[Drawing.Bitmap]::new($bounds.Width,$bounds.Height)
    $g=[Drawing.Graphics]::FromImage($bmp)
    try {$g.CopyFromScreen($bounds.Location,[Drawing.Point]::Empty,$bounds.Size);$bmp.Save($name,[Drawing.Imaging.ImageFormat]::Jpeg)}
    finally {$g.Dispose();$bmp.Dispose()}
}
function Select-Page([string]$name) {
    $item=Wait-Label $app @($name) -Exact
    $pattern=$null
    if($item.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$pattern)){$pattern.Invoke();return}
    if($item.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern,[ref]$pattern)){$pattern.Select();return}
    Click-Label $app @($name)
}
function Focus-ReopenedEditor {
    if([NativeEditor]::Active($app.Id)){return}
    $window=[Windows.Automation.AutomationElement]::FromHandle($hwnd)
    $window.GetCurrentPattern([Windows.Automation.WindowPattern]::Pattern).SetWindowVisualState([Windows.Automation.WindowVisualState]::Maximized)
    $end=(Get-Date).AddSeconds(6)
    do{
        $rect=$window.Current.BoundingRectangle
        $point=[ProductTray+Pt]::new();$point.X=[int]($rect.Left+170);$point.Y=[int]($rect.Top+20)
        if([ProductTray]::Hover($point,$app.Id)){
            [ProductTray]::Click($point,$app.Id,$false)
            if([NativeEditor]::Active($app.Id)){return}
        }
        Start-Sleep -Milliseconds 150
    }until((Get-Date) -ge $end)
    throw 'The previously verified editor could not acquire the foreground'
}
function Draft-Http {
    $checkbox=Wait-Label $app @('Allow an unencrypted HTTP connection') -Exact
    $checkbox.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern).Current.ToggleState.ToString()
}
function Find-Popup($surfaces) {
    foreach($r in $surfaces) {
        if($r.Class -in @('Shell_TrayWnd','Progman','WorkerW','NotifyIconOverflowWindow')){continue}
        try{
            $root=[Windows.Automation.AutomationElement]::FromHandle($r.Handle)
            $all=$root.FindAll([Windows.Automation.TreeScope]::Subtree,[Windows.Automation.Condition]::TrueCondition)
            $displayed=@(foreach($child in $all){
                $v=$child.Current
                if(-not $v.IsOffscreen -and $v.ProcessId -eq $r.Pid){$v.Name;$v.HelpText}
            })
            foreach($n in $all) {
                $c=$n.Current
                if($c.IsOffscreen -or $c.ProcessId -ne $r.Pid){continue}
                $text=@($c.Name,$c.HelpText)
                $rect=$c.BoundingRectangle
                if((-not ($text -ccontains $expect)) -or $rect.IsEmpty -or $rect.Width -lt 4 -or $rect.Height -lt 4){continue}
                $point=[ProductTray+Pt]::new()
                $point.X=[int]($rect.Left+$rect.Width/2);$point.Y=[int]($rect.Top+$rect.Height/2)
                if(-not [ProductTray]::Hover($point,$r.Pid)){continue}
                if(-not ($displayed -match 'Immich Folder Watch')){continue}
                foreach($private in @($env:IFW_NOTICE_MEDIA,[IO.Path]::GetFileName($env:IFW_NOTICE_MEDIA),'127.0.0.1',$env:IFW_NOTICE_TEST_KEY,'503')){
                    if(($displayed -join [Environment]::NewLine).Contains($private)){throw 'The visible notification included private test data'}
                }
                return @{message=$expect;pid=$r.Pid;hwnd=$r.Handle.ToInt64();class=$r.Class;point=$point;
                         text=$text;surface='visible Shell accessibility element'}
            }
            if($r.Class -eq 'tooltips_class32' -and $r.Title -ceq $expect){
                $point=[ProductTray+Pt]::new();$point.X=[int](($r.Left+$r.Right)/2);$point.Y=[int](($r.Top+$r.Bottom)/2)
                if([ProductTray]::Hover($point,$r.Pid)){
                    return @{message=$r.Title;pid=$r.Pid;hwnd=$r.Handle.ToInt64();class=$r.Class;point=$point;text=@($r.Title);surface='visible Shell balloon'}
                }
            }
        } catch [Windows.Automation.ElementNotAvailableException]{}
    }
}

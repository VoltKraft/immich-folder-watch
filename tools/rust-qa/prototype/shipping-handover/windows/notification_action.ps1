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
$app=Start-Process -PassThru -FilePath $gui -ArgumentList @('--profile',('"'+$env:IFW_NOTICE_PROFILE+'"')) -RedirectStandardError $stderr
$identity=Get-Process -Id $app.Id -ErrorAction Stop
$held=$identity.Handle
try {
    $null=Wait-Label $app @('0 failed')
    $hwnd=$app.MainWindowHandle
    $watch=@(Watcher $app);if($watch.Count -ne 1){throw 'Expected one active watcher'}
    if(-not $old){
        Select-Page 'Connection'
        if((Draft-Http) -cne 'On'){throw 'Expected the active loopback profile to permit HTTP'}
        Click-Label $app @('Allow an unencrypted HTTP connection')
        $null=Wait-Label $app @('Unsaved changes') -Exact
        if((Draft-Http) -cne 'Off'){throw 'The draft checkbox did not change'}
    }
    Select-Page 'Settings'
    $before=Wait-Label $app @('Start in background at login') -Exact
    if(-not $app.CloseMainWindow()){throw 'Could not hide the connected editor'}
    $end=(Get-Date).AddSeconds(6)
    while([ProductTray]::IsWindowVisible($hwnd) -and (Get-Date) -lt $end){Start-Sleep -Milliseconds 100}
    if(-not [ProductTray]::IsWindow($hwnd) -or [ProductTray]::IsWindowVisible($hwnd)){throw 'Editor window was not retained while hidden'}
    [IO.File]::WriteAllText((Join-Path $dir 'hidden'),'ready')
    $gate=Join-Path $dir 'ready';$end=(Get-Date).AddSeconds(65)
    while(-not (Test-Path -LiteralPath $gate) -and (Get-Date) -lt $end){Start-Sleep -Milliseconds 120}
    if(-not (Test-Path -LiteralPath $gate)){throw 'Notification preferences were not verified before the failure'}
    $state=0;$hr=[NativeEditor]::SHQueryUserNotificationState([ref]$state)
    $end=(Get-Date).AddSeconds(38);$history=@{notificationState=@($hr,$state)};$popup=$null;$firstShown=$null;$shot=$false;$center=$false;$centerShot=$false
    do{
        $owners=@(Get-Process explorer,ShellExperienceHost,ShellHost -ErrorAction SilentlyContinue | Where-Object SessionId -eq $app.SessionId | Select-Object -ExpandProperty Id)
        $surfaces=[NoticeSurface]::Visible([int[]]$owners)
        $shown=Select-String -LiteralPath $stderr -SimpleMatch 'Explorer notification: shown' -Quiet -ErrorAction SilentlyContinue
        if($shown -and $null -eq $firstShown){$firstShown=Get-Date;Snapshot (Join-Path $dir 'shell.jpg')}
        if($shown -and -not $shot -and ((Get-Date)-$firstShown).TotalMilliseconds -gt 600){
            Snapshot (Join-Path $dir 'shell.jpg');$shot=$true
        }
        foreach($r in $surfaces){$history["$($r.Pid):$($r.Handle)"]=@($r.Class,$r.Title,$r.Left,$r.Top,$r.Right,$r.Bottom)}
        $popup=Find-Popup $surfaces
        if($popup){Snapshot (Join-Path $dir 'shell.jpg');break}
        if($firstShown -and -not $center -and ((Get-Date)-$firstShown).TotalSeconds -gt 12){
            [NoticeSurface]::OpenNotificationCenter();$center=$true;$history['openedNotificationCenter']=$true
        }
        if($center -and -not $centerShot -and ((Get-Date)-$firstShown).TotalSeconds -gt 14){
            Snapshot (Join-Path $dir 'center.jpg');$centerShot=$true
        }
        Start-Sleep -Milliseconds 60
    } while((Get-Date) -lt $end)
    $history | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 (Join-Path $dir 'shell.json')
    if([ProductTray]::IsWindowVisible($hwnd)){throw 'The editor opened without an activation'}
    if($popup){
        [ProductTray]::Click($popup.point,$popup.pid,$false)
        $after=if($old){'Settings'}else{'Overview'}
        $history['clicked']=@($popup.message,$popup.class,$popup.pid,$popup.hwnd,$popup.point.X,$popup.point.Y)
        $history | ConvertTo-Json -Depth 4 | Set-Content -Encoding UTF8 (Join-Path $dir 'shell.json')
    }else{
        if(-not $shown){throw 'Explorer did not confirm delivery'}
        if($center){[NoticeSurface]::OpenNotificationCenter();Start-Sleep -Milliseconds 350}
        $secondary=Start-Editor $env:IFW_NOTICE_PROFILE
        if(-not $secondary.WaitForExit(12000) -or $secondary.ExitCode -ne 0){throw 'Ordinary editor relaunch failed'}
        $after='Settings'
    }
    $app.Refresh()
    $err=$null
    if($after -eq 'Settings'){
        $null=Wait-Label $app @('Start in background at login') -Exact
    }else{
        $null=Wait-Label $app @('Sync error') -Exact
        $err=(Wait-Label $app @($env:IFW_NOTICE_MEDIA+': ')).Current.Name
        if($err -notmatch '503'){throw 'Overview did not contain the refused file and HTTP status'}
    }
    $app.Refresh();$running=@(Watcher $app)
    if($app.MainWindowHandle -ne $hwnd -or $running.Count -ne 1 -or $running[0].ProcessId -ne $watch[0].ProcessId){
        throw 'Shell activation changed editor or watcher identity'
    }
    [IO.File]::WriteAllText((Join-Path $dir 'release'),'recover')
    if($after -eq 'Overview'){
        $null=Wait-Label $app @('0 failed')
        $null=Wait-Label $app @('1 unchanged')
    }else{
        $end=(Get-Date).AddSeconds(25)
        while(-not (Test-Path -LiteralPath $env:IFW_NOTICE_MEDIA) -and (Get-Date) -lt $end){Start-Sleep -Milliseconds 120}
        if(-not (Test-Path -LiteralPath $env:IFW_NOTICE_MEDIA)){throw 'Original did not recover while Settings was visible'}
    }
    if(-not $old){
        $null=Wait-Label $app @('Unsaved changes') -Exact
        Focus-ReopenedEditor
        Select-Page 'Connection'
        if((Draft-Http) -cne 'Off'){throw 'The notification displaced the unsaved draft'}
    }
    $quit=Wait-Label $app @('Quit') -Exact
    $quit.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
    if(-not $old){
        $discard=Wait-Label $app @('Discard and quit') -Exact
        $discard.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
    }
    $exit=[NativeEditor]::ExitCode($held,15000)
    if($exit -ne 0){throw "Native Quit returned $exit"}
    $result=@{editorPid=$app.Id;editorHwnd=$hwnd.ToInt64();watcherPid=$watch[0].ProcessId;uiAfterActivation=$after;
      wasHidden=$true;activatedByShellClick=[bool]$popup;error=$err;notificationCenterOpened=$center;nativeShown=$shown;recovered=$true;exit=$exit}
    if(-not $old){$result.savedHttp='On';$result.draftHttpBefore='Off';$result.draftHttpAfter='Off'}
    if($popup){
        $result.message=$popup.message;$result.shellPid=$popup.pid;$result.shellHwnd=$popup.hwnd
        $result.shellClass=$popup.class;$result.surface=$popup.surface;$result.click=@($popup.point.X,$popup.point.Y)
    }
    $result | ConvertTo-Json -Compress
} finally {
    if(-not $app.HasExited){$app.Kill();$app.WaitForExit(8000)|Out-Null}
    $identity.Dispose()
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}

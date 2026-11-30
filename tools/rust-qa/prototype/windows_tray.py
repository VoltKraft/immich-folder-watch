"""Observe retained editor activation and physical Explorer menu input in the disposable console."""
import os
from pathlib import Path
import runpy


def trial(program, profile):
    host = runpy.run_path(str(Path(__file__).with_name("windows_guest.py")))
    host["preflight"]()
    program, profile = Path(program).resolve(), Path(profile).resolve()
    if program.name != "immich-folder-watch.exe" or profile.parent != program.parent or profile.exists():
        raise ValueError("Expected the staged prototype and a new sibling disposable profile")
    env = {**os.environ, "IFW_TRAY_GUI": str(program), "IFW_TRAY_PROFILE": str(profile)}
    return host["run_ps"](SCRIPT, timeout=150, env=env)


SCRIPT = r'''
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -AssemblyName WindowsBase
Add-Type -TypeDefinition @"
using System;
using System.ComponentModel;
using System.Runtime.InteropServices;
using System.Text;
public static class ProductTray {
  public delegate bool EnumFunc(IntPtr hwnd, IntPtr arg);
  [DllImport("user32")] static extern bool EnumWindows(EnumFunc f, IntPtr arg);
  [DllImport("user32", CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr hwnd, StringBuilder n, int count);
  [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr hwnd, out uint pid);
  [DllImport("user32")] public static extern bool IsWindow(IntPtr hwnd);
  [DllImport("user32")] public static extern bool IsWindowVisible(IntPtr hwnd);
  [DllImport("user32", CharSet=CharSet.Unicode)] public static extern IntPtr FindWindow(string cls, string n);
  [DllImport("user32")] static extern IntPtr WindowFromPoint(Pt pt);
  [DllImport("user32")] static extern IntPtr GetAncestor(IntPtr hwnd,uint kind);
  [DllImport("user32")] static extern bool SetCursorPos(int x, int y);
  [DllImport("user32")] public static extern bool GetCursorPos(out Pt pt);
  [DllImport("user32")] static extern uint SendInput(uint count, Input[] input, int size);
  [DllImport("user32")] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr ctx);
  [DllImport("user32")] static extern IntPtr SendMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  [DllImport("user32")] static extern int GetMenuItemCount(IntPtr m);
  [DllImport("user32")] static extern uint GetMenuItemID(IntPtr m,int pos);
  [DllImport("user32",CharSet=CharSet.Unicode)] static extern int GetMenuString(IntPtr m,uint id,StringBuilder s,int cap,uint flags);
  [DllImport("user32")] static extern bool GetMenuItemRect(IntPtr h,IntPtr menu,uint pos,out Rect r);
  [DllImport("shell32")] static extern int Shell_NotifyIconGetRect(ref Identifier id,out Rect r);
  [StructLayout(LayoutKind.Sequential)] public struct Pt {public int X,Y;}
  [StructLayout(LayoutKind.Sequential)] public struct Rect {public int Left,Top,Right,Bottom;}
  [StructLayout(LayoutKind.Sequential)] struct Identifier {public int Size; public IntPtr Window; public uint Id; public Guid Guid;}
  [StructLayout(LayoutKind.Sequential)] struct Mouse {public int X,Y;public uint Data,Flags,Time;public UIntPtr Extra;}
  [StructLayout(LayoutKind.Sequential)] struct Input {public uint Type;public Mouse Mouse;}
  public static string Class(IntPtr h) {var s=new StringBuilder(256);GetClassName(h,s,s.Capacity);return s.ToString();}
  public static uint Pid(IntPtr h) {uint p;GetWindowThreadProcessId(h,out p);return p;}
  public static IntPtr Owned(uint pid,string cls) {
    IntPtr found=IntPtr.Zero;
    EnumWindows(delegate(IntPtr h,IntPtr unused) {if(Pid(h)==pid && Class(h)==cls) {found=h; return false;}return true;},IntPtr.Zero);
    return found;
  }
  public static bool IconPoint(IntPtr owner, uint shell,out Pt p) {
    p=new Pt(); var id=new Identifier {Size=Marshal.SizeOf(typeof(Identifier)),Window=owner,Id=23};Rect r;
    if (Shell_NotifyIconGetRect(ref id,out r)!=0 || r.Right<=r.Left || r.Bottom<=r.Top) return false;
    p.X=(r.Left+r.Right)/2;p.Y=(r.Top+r.Bottom)/2;
    IntPtr surface=WindowFromPoint(p); IntPtr root=GetAncestor(surface,2);
    string cls=Class(root);
    return Pid(surface)==shell && Pid(root)==shell && IsWindowVisible(root) &&
      (cls=="Shell_TrayWnd" || cls=="NotifyIconOverflowWindow" || cls=="TopLevelWindowForOverflowXamlIsland");
  }
  public static bool MenuPoint(uint pid, uint command,out Pt p) {
    p=new Pt(); IntPtr popup=Owned(pid,"#32768");
    if(popup==IntPtr.Zero || !IsWindowVisible(popup)) return false;
    IntPtr m=SendMessage(popup,0x1e1,IntPtr.Zero,IntPtr.Zero);
    if(m==IntPtr.Zero)return false;
    var text=new StringBuilder(64); if(GetMenuString(m,command,text,text.Capacity,0)==0)return false;
    string label=text.ToString();
    if(command==1 && label!="Open GUI" && label!="GUI öffnen")return false;
    if(command==3 && label!="Quit" && label!="Beenden")return false;
    for(int i=0;i<GetMenuItemCount(m);i++){if(GetMenuItemID(m,i)!=command)continue;
      Rect r;if(!GetMenuItemRect(IntPtr.Zero,m,(uint)i,out r)||r.Right<=r.Left||r.Bottom<=r.Top)return false;
      p.X=(r.Left+r.Right)/2;p.Y=(r.Top+r.Bottom)/2;
      return GetAncestor(WindowFromPoint(p),2)==popup && Pid(popup)==pid;}
    return false;
  }
  public static void Click(Pt p, uint pid, bool right) {
    if(!SetCursorPos(p.X,p.Y)||Pid(WindowFromPoint(p))!=pid)throw new InvalidOperationException("Pointer did not hit expected process");
    var v=new Input[2];v[0].Mouse.Flags=right?8u:2u;v[1].Mouse.Flags=right?16u:4u;
    if(SendInput(2,v,Marshal.SizeOf(typeof(Input)))!=2)throw new Win32Exception();
  }
  public static void Restore(Pt p) {SetCursorPos(p.X,p.Y);}
}
"@
$before=[ProductTray]::SetThreadDpiAwarenessContext([IntPtr](-4))
if($before -eq [IntPtr]::Zero){throw 'Cannot bind the observer to the physical-pixel DPI context'}
$saved=[ProductTray+Pt]::new()
if(-not [ProductTray]::GetCursorPos([ref]$saved)){throw 'Cannot read pointer position'}
$proc=$null
$profileArgs=@('--profile',('"' + $env:IFW_TRAY_PROFILE + '"'))
function Until([scriptblock]$check,[string]$step,[int]$seconds=12){
    $deadline=[DateTime]::UtcNow.AddSeconds($seconds)
    do { $value= & $check; if($value){return $value};Start-Sleep -Milliseconds 100 } while([DateTime]::UtcNow -lt $deadline)
    throw "Timed out observing $step"
}
function Show-Overflow([IntPtr]$bar, [uint32]$explorerProcessId){
    $root=[Windows.Automation.AutomationElement]::FromHandle($bar)
    foreach($name in @('Show hidden icons','Show hidden icons.','Ausgeblendete Symbole einblenden','Ausgeblendete Symbole anzeigen')){
        $cond=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$name)
        $buttons=@($root.FindAll([Windows.Automation.TreeScope]::Descendants,$cond) | Where-Object {
          $_.Current.ProcessId -eq $explorerProcessId -and -not $_.Current.IsOffscreen -and $_.Current.IsEnabled -and
          $_.Current.ControlType -eq [Windows.Automation.ControlType]::Button })
        if($buttons.Count -ne 1){continue}
        $provider=$null
        if($buttons[0].TryGetCurrentPattern([Windows.Automation.ExpandCollapsePattern]::Pattern,[ref]$provider)){
            if($provider.Current.ExpandCollapseState -eq [Windows.Automation.ExpandCollapseState]::Collapsed){$provider.Expand()}; return
        }
        if($buttons[0].TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$provider)){$provider.Invoke();return}
        if($buttons[0].TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$provider)){$provider.Toggle();return}
    }
    throw 'Original Explorer did not expose a unique enabled overflow control'
}
function Owned-Icon([IntPtr]$owner,[uint32]$explorerProcessId){
    $pt=[ProductTray+Pt]::new()
    if(-not [ProductTray]::IconPoint($owner,$explorerProcessId,[ref]$pt)){return}
    $at=[Windows.Automation.AutomationElement]::FromPoint([Windows.Point]::new($pt.X,$pt.Y))
    for($i=0;$i -lt 8 -and $at;$i++){
        if($at.Current.ProcessId -ne $explorerProcessId){return}
        if(-not $at.Current.IsOffscreen -and ($at.Current.Name -like 'Immich Folder Watch*' -or $at.Current.HelpText -like 'Immich Folder Watch*')){return $pt}
        $at=[Windows.Automation.TreeWalker]::RawViewWalker.GetParent($at)
    }
}
function Select-Tray([uint32]$command){
    $point=Owned-Icon $receiver $explorer
    if(-not $point){Show-Overflow $bar $explorer; $point=Until {Owned-Icon $receiver $explorer} 'the product icon in Explorer'}
    [ProductTray]::Click($point,$explorer,$true)
    $position=Until {
        $pt=[ProductTray+Pt]::new()
        if([ProductTray]::MenuPoint($proc.Id,$command,[ref]$pt)){return $pt}
    } 'the verified product-owned native menu item'
    [ProductTray]::Click($position,$proc.Id,$false)
}
try {
    $bar=[ProductTray]::FindWindow('Shell_TrayWnd',$null)
    $explorer=[ProductTray]::Pid($bar)
    if($bar -eq [IntPtr]::Zero -or (Get-Process -Id $explorer).ProcessName -ine 'explorer'){throw 'Missing console Explorer'}
    $proc=Start-Process -FilePath $env:IFW_TRAY_GUI -ArgumentList $profileArgs -PassThru
    $hwnd=Until {$proc.Refresh(); if($proc.HasExited){throw "GUI exited before showing its window ($($proc.ExitCode))"}
        if($proc.MainWindowTitle -eq 'Immich Folder Watch' -and $proc.MainWindowHandle -ne 0){$proc.MainWindowHandle}} 'the visible editor' 40
    $receiver=Until {$h=[ProductTray]::Owned($proc.Id,'ImmichFolderWatch.Prototype.Tray'); if($h -ne [IntPtr]::Zero){$h}} 'the hidden tray receiver'
    if(-not $proc.CloseMainWindow()){throw 'Original window rejected close'}
    $null=Until { [ProductTray]::IsWindow($hwnd) -and -not [ProductTray]::IsWindowVisible($hwnd) } 'the retained hidden HWND'
    $quiet=Start-Process -FilePath $env:IFW_TRAY_GUI -ArgumentList ($profileArgs + '--background') -PassThru
    if(-not $quiet.WaitForExit(10000) -or $quiet.ExitCode -ne 0){throw 'Secondary background launch failed'}
    Start-Sleep -Milliseconds 400
    if([ProductTray]::IsWindowVisible($hwnd)){throw 'Background secondary opened the hidden editor'}
    $second=Start-Process -FilePath $env:IFW_TRAY_GUI -ArgumentList $profileArgs -PassThru
    if(-not $second.WaitForExit(10000) -or $second.ExitCode -ne 0){throw 'Secondary foreground launch failed'}
    $null=Until {[ProductTray]::IsWindowVisible($hwnd) -and [ProductTray]::Pid($hwnd) -eq $proc.Id} 'the original reopened editor'
    $proc.Refresh()
    if($proc.MainWindowHandle -ne $hwnd -or -not $proc.CloseMainWindow()){throw 'Reopened editor changed its HWND'}
    $null=Until {-not [ProductTray]::IsWindowVisible($hwnd)} 'second healthy close'
    Select-Tray 1
    $null=Until {[ProductTray]::IsWindowVisible($hwnd)} 'Open from native menu'
    Select-Tray 3
    if(-not $proc.WaitForExit(15000) -or $proc.ExitCode -ne 0){throw 'Native Quit did not drain the desktop'}
    @{pid=$proc.Id;hwnd=$hwnd.ToInt64();receiver=$receiver.ToInt64();explorer=$explorer;
      secondaryPid=$second.Id;quietSecondaryPid=$quiet.Id;retainedAfterClose=$true;
      ordinarySecondaryReopened=$true;backgroundSecondaryStayedHidden=$true;nativeMenuOpen=$true;
      nativeMenuQuit=$true;exit=$proc.ExitCode} | ConvertTo-Json -Compress
} finally {
    [ProductTray]::Restore($saved)
    $null=[ProductTray]::SetThreadDpiAwarenessContext($before)
    if($proc -and -not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(10000)}
}
'''

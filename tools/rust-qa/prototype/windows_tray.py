"""Observe retained editor activation and physical Explorer menu input in the disposable console."""
import hashlib
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import threading
import time
from contextlib import closing


def trial(program, profile, live_status=False):
    host = runpy.run_path(str(Path(__file__).with_name("windows_guest.py")))
    host["preflight"]()
    program, profile = Path(program).resolve(), Path(profile).resolve()
    if program.name != "immich-folder-watch.exe" or profile.parent != program.parent or profile.exists():
        raise ValueError("Expected the staged prototype and a new sibling disposable profile")
    env = {**os.environ, "IFW_TRAY_GUI": str(program), "IFW_TRAY_PROFILE": str(profile)}
    if not live_status:
        return host["run_ps"](SCRIPT, timeout=150, env=env)
    fixture = runpy.run_path(str(Path(__file__).with_name("worker_flow.py")))
    media = profile.with_name("tray-media")
    markers = profile.with_name("tray-observer")
    media.mkdir()
    markers.mkdir()
    payload = b"synthetic local original while the editor is hidden"
    worker = program.with_name(host["WORKER"])
    env = {k: v for k, v in env.items() if not k.lower().endswith("_proxy")}
    env.update(NO_PROXY="127.0.0.1", IFW_TRAY_MARKERS=str(markers), IFW_TRAY_MEDIA=str(media),
               IFW_TRAY_PAYLOAD=payload.decode("ascii"))

    def command(action, draft=None):
        result = subprocess.run([worker, "--profile", profile, action], env=env, check=True,
                                text=True, encoding="utf-8", capture_output=True, timeout=20,
                                input=json.dumps(draft) if draft else None)
        return json.loads(result.stdout)

    class Uploads(list):
        def append(self, data):
            super().append(data)
            (markers / "received").write_bytes(b"1")
            deadline = time.monotonic() + 45
            while not (markers / "release").exists():
                if time.monotonic() >= deadline:
                    raise TimeoutError("Explorer did not expose its active transfer")
                time.sleep(0.05)

    class TrayPeer(fixture["Peer"]):
        def do_GET(self):
            if self.path == "/api/server/ping" and self.headers.get("x-api-key") == fixture["KEY"]:
                self.server.pings += 1
            super().do_GET()

    with ThreadingHTTPServer(("127.0.0.1", 0), TrayPeer) as peer:
        peer.uploads, peer.pings, peer.rejected_key_requests = Uploads(), 0, 0
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            draft = command("describe")
            command("save", dict(draft, serverUrl=f"http://127.0.0.1:{peer.server_port}/api", apiKey=fixture["KEY"],
                                 allowInsecureHttp=True, localization=dict(draft["localization"], language="en"),
                                 batchIntervalSeconds=1, maxAttempts=1,
                                 sources=[{"path": str(media), "mode": "uploadAll", "extensions": [".jpg"]}]))
            result = host["run_ps"](SCRIPT, timeout=205, env=env)
            with closing(sqlite3.connect((profile / "active/sync-state.db").as_uri() + "?mode=ro", uri=True)) as db:
                clock, = db.execute("SELECT last_successful_sync_utc FROM sync_account_status").fetchone()
                assert db.execute("SELECT count(*) FROM sync_account_status").fetchone() == (1,)
            minute = clock.split("T")[1][:5] + " UTC"
            expected = f"Immich Folder Watch Server Connection: OK Last Sync: {minute} Queue: 0"
            assert result["completedTip"] == expected and command("describe")["lastSuccessfulSync"] == clock
            assert peer.pings >= 1 and peer.uploads == [payload] and (media / "tray.jpg").read_bytes() == payload
            return {**result, "profileClockUtc": clock, "authenticatedPings": peer.pings,
                    "multipartSha256": hashlib.sha256(payload).hexdigest()}
        finally:
            (markers / "release").touch(exist_ok=True)
            peer.shutdown()
            thread.join()


TRAY_NATIVE = r'''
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
  public static IntPtr VisibleTooltip(uint pid) {
    IntPtr found=IntPtr.Zero;
    EnumWindows(delegate(IntPtr h,IntPtr unused) {
      if(Pid(h)==pid && Class(h)=="tooltips_class32" && IsWindowVisible(h)){found=h;return false;}
      return true;
    },IntPtr.Zero);
    return found;
  }
  public static string MenuState(uint pid) {
    var result=new StringBuilder();
    EnumWindows(delegate(IntPtr h,IntPtr unused) {
      if(Class(h)!="#32768"||!IsWindowVisible(h))return true;
      var m=SendMessage(h,0x1e1,IntPtr.Zero,IntPtr.Zero);int count=GetMenuItemCount(m);
      result.AppendFormat("popup={0},owner={1},expected={2},count={3},items=",h,Pid(h),pid,count);
      for(int i=0;i<Math.Min(count,8);i++){
        var label=new StringBuilder(60); GetMenuString(m,(uint)i,label,label.Capacity,0x400);
        result.Append(GetMenuItemID(m,i)).Append('/').Append(label).Append(' ');
      }
      return true;
    },IntPtr.Zero);
    return result.Length==0?"no visible native menu":result.ToString();
  }
  public static bool IconPoint(IntPtr owner, uint shell,out Pt p) {
    return IconPoint(owner,23,shell,out p);
  }
  public static bool IconPoint(IntPtr owner,uint icon,uint shell,out Pt p) {
    p=new Pt(); var id=new Identifier {Size=Marshal.SizeOf(typeof(Identifier)),Window=owner,Id=icon};Rect r;
    if (Shell_NotifyIconGetRect(ref id,out r)!=0 || r.Right<=r.Left || r.Bottom<=r.Top) return false;
    p.X=(r.Left+r.Right)/2;p.Y=(r.Top+r.Bottom)/2;
    IntPtr surface=WindowFromPoint(p); IntPtr root=GetAncestor(surface,2);
    string cls=Class(root);
    return Pid(surface)==shell && Pid(root)==shell && IsWindowVisible(root) &&
      (cls=="Shell_TrayWnd" || cls=="NotifyIconOverflowWindow" || cls=="TopLevelWindowForOverflowXamlIsland");
  }
  public static bool MenuPoint(uint pid, uint command,out Pt p) {
    return MenuPoint(pid,command,command==1?"Open GUI":command==2?"Restart":"Quit",command==1?"GUI öffnen":command==2?"Neustart":"Beenden",out p);
  }
  public static bool MenuPoint(uint pid,uint command,string expected,string translated,out Pt p) {
    p=new Pt(); IntPtr popup=Owned(pid,"#32768");
    if(popup==IntPtr.Zero || !IsWindowVisible(popup)) return false;
    IntPtr m=SendMessage(popup,0x1e1,IntPtr.Zero,IntPtr.Zero);
    if(m==IntPtr.Zero)return false;
    var text=new StringBuilder(64); if(GetMenuString(m,command,text,text.Capacity,0)==0)return false;
    string label=text.ToString();
    if(label!=expected && label!=translated)return false;
    for(int i=0;i<GetMenuItemCount(m);i++){if(GetMenuItemID(m,i)!=command)continue;
      Rect r;if(!GetMenuItemRect(IntPtr.Zero,m,(uint)i,out r)||r.Right<=r.Left||r.Bottom<=r.Top)return false;
      p.X=(r.Left+r.Right)/2;p.Y=(r.Top+r.Bottom)/2;
      return GetAncestor(WindowFromPoint(p),2)==popup && Pid(popup)==pid;}
    return false;
  }
  public static void Click(Pt p, uint pid, bool right) {
    if(!SetCursorPos(p.X,p.Y)||Pid(WindowFromPoint(p))!=pid)throw new InvalidOperationException("Pointer did not hit expected process");
    System.Threading.Thread.Sleep(160);
    var v=new Input[1];v[0].Mouse.Flags=right?8u:2u;
    if(SendInput(1,v,Marshal.SizeOf(typeof(Input)))!=1)throw new Win32Exception();
    System.Threading.Thread.Sleep(70);
    v[0].Mouse.Flags=right?16u:4u;
    if(SendInput(1,v,Marshal.SizeOf(typeof(Input)))!=1)throw new Win32Exception();
  }
  public static bool Hover(Pt p, uint pid) {
    return Pid(WindowFromPoint(p))==pid && SetCursorPos(p.X,p.Y) && Pid(WindowFromPoint(p))==pid;
  }
  public static void Restore(Pt p) {SetCursorPos(p.X,p.Y);}
}
"@
'''
TRAY_CONTROLS = r'''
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
        $rect=$buttons[0].Current.BoundingRectangle
        if($rect.Width -le 0 -or $rect.Height -le 0){continue}
        $point=[ProductTray+Pt]::new()
        $point.X=[int]($rect.Left + $rect.Width/2); $point.Y=[int]($rect.Top + $rect.Height/2)
        [ProductTray]::Click($point,$explorerProcessId,$false)
        return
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
function Overflow-Button([uint32]$explorerProcessId,$hit){
    foreach($class in @('NotifyIconOverflowWindow','TopLevelWindowForOverflowXamlIsland')){
        $window=[ProductTray]::Owned($explorerProcessId,$class)
        if($window -eq [IntPtr]::Zero -or -not [ProductTray]::IsWindowVisible($window)){continue}
        $root=[Windows.Automation.AutomationElement]::FromHandle($window)
        $buttons=@($root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition) | Where-Object {
                 $v=$_.Current
                 -not $v.IsOffscreen -and $v.ProcessId -eq $explorerProcessId -and $v.ControlType -eq [Windows.Automation.ControlType]::Button -and
                 ($v.Name -like 'Immich Folder Watch*' -or $v.HelpText -like 'Immich Folder Watch*') })
        if($buttons.Count -ne 1){continue}
        $rect=$buttons[0].Current.BoundingRectangle
        if($rect.Width -le 0 -or $rect.Height -le 0){continue}
        if($hit -and -not $rect.Contains([double]$hit.X,[double]$hit.Y)){continue}
        return $buttons[0]
    }
}
function Overflow-Icon([uint32]$explorerProcessId) {
    $button=Overflow-Button $explorerProcessId $null
    if($button){
        $rect=$button.Current.BoundingRectangle
        $point=[ProductTray+Pt]::new()
        $point.X=[int]($rect.Left+$rect.Width/2); $point.Y=[int]($rect.Top+$rect.Height/2)
        return $point
    }
}
function Find-ProductIcon {
    $point=Owned-Icon $receiver $explorer
    if(-not $point){$point=Overflow-Icon $explorer}
    if(-not $point){
        Show-Overflow $bar $explorer
        $point=Until { $icon=Owned-Icon $receiver $explorer; if($icon){return $icon};Overflow-Icon $explorer } 'the product icon in Explorer'
    }
    return $point
}
function Match-TrayTip([string]$text,[string]$pattern,[string]$surface) {
    $normalized=[regex]::Replace($text,'\s+',' ').Trim()
    # Explorer's XAML accessibility name can prefix the current tooltip with
    # the original registration title. Only the last complete product title
    # can attest the current status after this particular worker transition.
    $last=$normalized.LastIndexOf('Immich Folder Watch ',[StringComparison]::Ordinal)
    if($last -lt 0){return}
    $current=$normalized.Substring($last)
    if($current -cmatch $pattern){
        # The guest COM1 harness can encode its outer JSON as ASCII.
        $encoded=[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($text))
        $tipObservations.Add(@{surface=$surface; explorer=$explorer; raw=$text; rawUtf8Base64=$encoded; current=$current})
        return $current
    }
}
function Read-TrayTip([string]$pattern,[bool]$visible) {
    $point=Find-ProductIcon
    if(-not [ProductTray]::Hover($point,$explorer)){throw 'The pointer did not hit the Explorer icon surface'}
    return Until {
        if(-not [ProductTray]::IsWindow($hwnd) -or [ProductTray]::IsWindowVisible($hwnd) -ne $visible -or [ProductTray]::Pid($hwnd) -ne $proc.Id){
            throw 'The retained product editor changed its visibility or ownership while reading the Explorer tooltip'
        }
        $at=[Windows.Automation.AutomationElement]::FromPoint([Windows.Point]::new($point.X,$point.Y))
        $product=$false
        for($i=0;$i -lt 8 -and $at;$i++){
            $current=$at.Current
            if($current.ProcessId -ne $explorer){break}
            if(-not $current.IsOffscreen){
                foreach($text in @($current.Name,$current.HelpText)){
                    if($text -like 'Immich Folder Watch*'){$product=$true}
                    $matched=Match-TrayTip $text $pattern 'element at pointer'
                    if($matched){return $matched}
                }
            }
            $at=[Windows.Automation.TreeWalker]::RawViewWalker.GetParent($at)
        }
        # On Server 2025, FromPoint can identify the XAML overflow island itself.
        # Its UIA button still exposes the icon text and its on-screen rectangle.
        $button=Overflow-Button $explorer $point
        if($button){
            $product=$true
            foreach($text in @($button.Current.Name,$button.Current.HelpText)){
                $matched=Match-TrayTip $text $pattern 'overflow button at pointer'
                if($matched){return $matched}
            }
        }
        if($product){
            # Classic Explorer can expose the text on its visible tooltip instead of its button.
            $tip=[ProductTray]::VisibleTooltip($explorer)
            if($tip -ne [IntPtr]::Zero -and [ProductTray]::IsWindowVisible($tip)){
                $popup=[Windows.Automation.AutomationElement]::FromHandle($tip).Current
                foreach($text in @($popup.Name,$popup.HelpText)){
                    if($popup.ProcessId -eq $explorer -and -not $popup.IsOffscreen){
                        $matched=Match-TrayTip $text $pattern 'visible Explorer tooltip'
                        if($matched){return $matched}
                    }
                }
            }
        }
    } "the live Explorer tooltip matching $pattern" 22
}
function Select-Tray([uint32]$command){
    for($attempt=0;$attempt -lt 3;$attempt++){
        $point=Find-ProductIcon
        [ProductTray]::Click($point,$explorer,$true)
        try {
            $position=Until {
                $pt=[ProductTray+Pt]::new()
                if([ProductTray]::MenuPoint($proc.Id,$command,[ref]$pt)){return $pt}
            } 'the verified product-owned native menu item' 3
            [ProductTray]::Click($position,$proc.Id,$false)
            return
        } catch {
            $state=[ProductTray]::MenuState($proc.Id)
            if($state -ne 'no visible native menu' -or $attempt -eq 2){throw "Explorer click at $($point.X),$($point.Y), command $command. $state"}
            Start-Sleep -Milliseconds 250
        }
    }
}
'''
SCRIPT = TRAY_NATIVE + r'''
$before=[ProductTray]::SetThreadDpiAwarenessContext([IntPtr](-4))
if($before -eq [IntPtr]::Zero){throw 'Cannot bind the observer to the physical-pixel DPI context'}
$saved=[ProductTray+Pt]::new()
if(-not [ProductTray]::GetCursorPos([ref]$saved)){throw 'Cannot read pointer position'}
$proc=$null
$profileArgs=@('--profile',('"' + $env:IFW_TRAY_PROFILE + '"'))
''' + TRAY_CONTROLS + r'''
try {
    $bar=[ProductTray]::FindWindow('Shell_TrayWnd',$null)
    $explorer=[ProductTray]::Pid($bar)
    if($bar -eq [IntPtr]::Zero -or (Get-Process -Id $explorer).ProcessName -ine 'explorer'){throw 'Missing console Explorer'}
    $proc=Start-Process -FilePath $env:IFW_TRAY_GUI -ArgumentList $profileArgs -PassThru
    $hwnd=Until {$proc.Refresh(); if($proc.HasExited){throw "GUI exited before showing its window ($($proc.ExitCode))"}
        if($proc.MainWindowTitle -eq 'Immich Folder Watch' -and $proc.MainWindowHandle -ne 0){$proc.MainWindowHandle}} 'the visible editor' 40
    $receiver=Until {$h=[ProductTray]::Owned($proc.Id,'ImmichFolderWatch.Prototype.Tray'); if($h -ne [IntPtr]::Zero){$h}} 'the hidden tray receiver'
    $tips=@{}
    $tipObservations=[System.Collections.Generic.List[object]]::new()
    if($env:IFW_TRAY_MARKERS){
        $prefix='^Immich Folder Watch Server Connection: OK Last Sync: '
        $empty=[char]0x2014
        $tips.visibleTip=Read-TrayTip ($prefix + $empty + ' Queue: 0$') $true
    }
    if(-not $proc.CloseMainWindow()){throw 'Original window rejected close'}
    $null=Until { [ProductTray]::IsWindow($hwnd) -and -not [ProductTray]::IsWindowVisible($hwnd) } 'the retained hidden HWND'
    if($env:IFW_TRAY_MARKERS){
        $tips.idleTip=Read-TrayTip ($prefix + $empty + ' Queue: 0$') $false
        [IO.File]::WriteAllBytes((Join-Path $env:IFW_TRAY_MEDIA 'tray.jpg'),[Text.Encoding]::ASCII.GetBytes($env:IFW_TRAY_PAYLOAD))
        $null=Until {Test-Path -LiteralPath (Join-Path $env:IFW_TRAY_MARKERS 'received')} 'the held authenticated upload' 25
        $tips.activeTip=Read-TrayTip ($prefix + $empty + ' Queue: 1$') $false
        [IO.File]::WriteAllText((Join-Path $env:IFW_TRAY_MARKERS 'release'),'1')
        $tips.completedTip=Read-TrayTip ($prefix + '\d{2}:\d{2} UTC Queue: 0$') $false
        $tips.explorerTipObservations=$tipObservations.ToArray()
    }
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
    $result=@{pid=$proc.Id;hwnd=$hwnd.ToInt64();receiver=$receiver.ToInt64();explorer=$explorer;
      secondaryPid=$second.Id;quietSecondaryPid=$quiet.Id;retainedAfterClose=$true;
      ordinarySecondaryReopened=$true;backgroundSecondaryStayedHidden=$true;nativeMenuOpen=$true;
      nativeMenuQuit=$true;exit=$proc.ExitCode}
    ($result + $tips) | ConvertTo-Json -Depth 4 -Compress
} finally {
    [ProductTray]::Restore($saved)
    $null=[ProductTray]::SetThreadDpiAwarenessContext($before)
    if($proc -and -not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(10000)}
}
'''

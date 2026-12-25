"""Drive a rejected and an accepted Save and Apply through the ordinary Windows editor."""
import json
import os
from pathlib import Path
import runpy
import sqlite3
import subprocess
import threading
from http.server import ThreadingHTTPServer

HERE = Path(__file__).resolve().parent
EDITOR_INPUT = r"""
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class NativeEditor {
    [StructLayout(LayoutKind.Sequential)] public struct Point {public int X, Y;}
    [DllImport("user32")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
    [DllImport("user32")] static extern IntPtr WindowFromPoint(Point point);
    [DllImport("user32")] static extern bool SetCursorPos(int x,int y);
    [DllImport("user32")] static extern void mouse_event(uint flags,uint x,uint y,uint data,UIntPtr extra);
    [DllImport("user32")] public static extern bool GetCursorPos(out Point pt);
    [DllImport("user32")] public static extern IntPtr SetThreadDpiAwarenessContext(IntPtr ctx);
    [DllImport("shell32")] public static extern int SHQueryUserNotificationState(out int state);
    [DllImport("kernel32", SetLastError=true)] static extern bool GetExitCodeProcess(IntPtr process,out uint code);
    [DllImport("kernel32")] static extern uint WaitForSingleObject(IntPtr process,uint millis);
    public static uint ExitCode(IntPtr process,uint millis) {
        uint wait=WaitForSingleObject(process,millis);
        if(wait!=0 && wait!=258)throw new InvalidOperationException("Unexpected process wait status");
        uint code;if(!GetExitCodeProcess(process,out code))throw new InvalidOperationException("Failed to read process exit code");
        return code;
    }
    [StructLayout(LayoutKind.Sequential)] struct Key {public ushort Vk,Scan;public uint Flags,Time;public UIntPtr Extra;}
    [StructLayout(LayoutKind.Explicit, Size=40)] struct Input {
        [FieldOffset(0)] public uint Type;[FieldOffset(8)] public Key Key;
    }
    [DllImport("user32",SetLastError=true)] static extern uint SendInput(uint count,Input[] input,int size);
    [DllImport("user32")] static extern IntPtr GetKeyboardLayout(uint thread);
    [DllImport("user32",CharSet=CharSet.Unicode)] static extern short VkKeyScanExW(char ch,IntPtr layout);
    [DllImport("user32")] static extern uint MapVirtualKeyExW(uint vk,uint kind,IntPtr layout);
    static void KeyEvent(uint pid,ushort vk,ushort scan,uint flags) {
        if(!Active(pid))throw new InvalidOperationException("Lost foreground editor");
        var input=new Input {Type=1,Key=new Key {Vk=vk,Scan=scan,Flags=flags}};
        if(SendInput(1,new[]{input},Marshal.SizeOf(typeof(Input)))!=1)throw new InvalidOperationException("Keyboard input failed");
    }
    public static void Paste(uint pid) {
        KeyEvent(pid,17,0,0);KeyEvent(pid,65,0,0);KeyEvent(pid,65,0,2);
        KeyEvent(pid,86,0,0);KeyEvent(pid,86,0,2);KeyEvent(pid,17,0,2);
    }
    public static void Replace(uint pid,string text) {
        KeyEvent(pid,17,0,0);KeyEvent(pid,65,0,0);KeyEvent(pid,65,0,2);KeyEvent(pid,17,0,2);
        KeyEvent(pid,8,0,0);KeyEvent(pid,8,0,2);
        uint owner;var layout=GetKeyboardLayout(GetWindowThreadProcessId(GetForegroundWindow(),out owner));
        foreach(char c in text){
            short vk=VkKeyScanExW(c,layout);
            if(vk<0||(vk&0xff00)!=0)throw new InvalidOperationException("Unsupported fixture key");
            ushort scan=(ushort)MapVirtualKeyExW((ushort)vk,0,layout);
            if(scan==0)throw new InvalidOperationException("Missing layout scan code");
            KeyEvent(pid,0,scan,8);KeyEvent(pid,0,scan,10);System.Threading.Thread.Sleep(45);
        }
    }
    static uint Owner(IntPtr h) {uint pid;GetWindowThreadProcessId(h,out pid);return pid;}
    public static bool Active(uint pid) {return Owner(GetForegroundWindow())==pid;}
    public static bool Foreground(uint pid,IntPtr window) {
        return window!=IntPtr.Zero && GetForegroundWindow()==window && Owner(window)==pid;
    }
    public static bool Aim(uint pid,IntPtr window,int x,int y) {
        return Foreground(pid,window) && WindowFromPoint(new Point {X=x,Y=y})==window && SetCursorPos(x,y);
    }
    // The observer re-reads the UI Automation target between positioning and dispatch.
    public static bool TryClickOrScroll(uint pid,IntPtr window,int x,int y,int delta) {
        Point p;
        if(!GetCursorPos(out p)||p.X!=x||p.Y!=y||WindowFromPoint(p)!=window||!Foreground(pid,window))return false;
        if(delta==0)ClickHere();
        else mouse_event(0x0800,0,0,unchecked((uint)delta),UIntPtr.Zero);
        return true;
    }
    public static bool Wheel(uint pid,int x,int y,int delta) {
        Point point=new Point {X=x,Y=y};
        if(!Active(pid)||Owner(WindowFromPoint(point))!=pid||!SetCursorPos(x,y))return false;
        if(!Active(pid)||Owner(WindowFromPoint(point))!=pid)return false;
        mouse_event(0x0800,0,0,unchecked((uint)delta),UIntPtr.Zero);
        return true;
    }
    public static void Click(uint pid,int x,int y) {
        Point point=new Point {X=x,Y=y};
        if(!Active(pid)||Owner(WindowFromPoint(point))!=pid||!SetCursorPos(x,y))
            throw new InvalidOperationException("Input requires the foreground editor");
        System.Threading.Thread.Sleep(180);
        ClickHere();
    }
    static void ClickHere() {
        mouse_event(2,0,0,0,UIntPtr.Zero);
        System.Threading.Thread.Sleep(80);
        mouse_event(4,0,0,0,UIntPtr.Zero);
    }
    public static void Restore(Point point) {SetCursorPos(point.X,point.Y);}
}
"@
$prior=[NativeEditor]::SetThreadDpiAwarenessContext([IntPtr](-4))
$cursor=New-Object NativeEditor+Point
$null=[NativeEditor]::GetCursorPos([ref]$cursor)
"""
EDITOR_HOST = EDITOR_INPUT + r"""
$errorFile=Join-Path $env:IFW_EDITOR_PROFILE 'desktop-test-stderr.txt'
$proc=Start-Process -PassThru -FilePath $env:IFW_EDITOR_EXE -ArgumentList @('--profile',('"'+$env:IFW_EDITOR_PROFILE+'"')) -RedirectStandardError $errorFile
$identity=Get-Process -Id $proc.Id -ErrorAction Stop
$heldProcess=$identity.Handle
function Find-Control([string]$name,[string]$kind='any') {
    $end=(Get-Date).AddSeconds(18)
    do {
        $proc.Refresh()
        if ($proc.HasExited) {throw "Editor exited early"}
        if ($proc.MainWindowHandle -ne 0) {
            $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
            $nodes=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
            foreach($node in $nodes) {
                try {
                    $state=$node.Current
                    # Current reads the live UIA provider. Its name can disappear between reads.
                    $label=$state.Name
                    if($label -and $label.StartsWith($name) -and $state.ProcessId -eq $proc.Id -and -not $state.IsOffscreen -and
                       ($kind -eq 'any' -or $state.ControlType.ProgrammaticName -eq "ControlType.$kind")) {return $node}
                } catch [Windows.Automation.ElementNotAvailableException] {continue}
            }
        }
        Start-Sleep -Milliseconds 160
    } while ((Get-Date) -lt $end)
    $known=@('Check saved connection','Save and apply','Immich did not accept','Connection verified and configuration applied')
    $visible=@($nodes | ForEach-Object {$_.Current.Name} | Where-Object {$_ -in $known}) -join ','
    throw "Missing editor control $name ($kind) in $phase. Visible actions: $visible"
}
function Click-Control([string]$name,[string]$kind='any') {
    $node=Find-Control $name $kind
    $bounds=$node.Current.BoundingRectangle
    [NativeEditor]::Click($proc.Id,[int]($bounds.Left+$bounds.Width/2),[int]($bounds.Top+$bounds.Height/2))
    Start-Sleep -Milliseconds 150
}
function Type-Key([string]$value) {
    Click-Control 'API key' 'Edit'
    $field=Find-Control 'API key' 'Edit'
    try {$field.SetFocus()} catch [InvalidOperationException] {}
    Start-Sleep -Milliseconds 300
    if(-not [NativeEditor]::Active($proc.Id)){throw 'Lost editor focus'}
    $provider=$null
    if($field.TryGetCurrentPattern([Windows.Automation.ValuePattern]::Pattern,[ref]$provider) -and -not $provider.Current.IsReadOnly) {
        try {$provider.SetValue($value);Start-Sleep -Milliseconds 250} catch {}
    }
    if(-not $field.Current.HasKeyboardFocus){throw 'Password field did not acquire UIA keyboard focus'}
    [NativeEditor]::Replace($proc.Id,$value)
    Start-Sleep -Milliseconds 180
}
"""

SCRIPT = EDITOR_HOST + r"""
$services=@{}
$startupLink=$null
$shortcutOriginallyAbsent=$false
function Our-Shortcut {
    if(-not $startupLink -or -not (Test-Path -LiteralPath $startupLink)){return $false}
    $ws=New-Object -ComObject WScript.Shell
    $link=$ws.CreateShortcut($startupLink)
    return $link.TargetPath -ieq $env:IFW_EDITOR_EXE -and
       $link.Description -ceq 'Immich Folder Watch Rust prototype autostart' -and
       $link.Arguments -ceq ('--autostart --profile "'+$env:IFW_EDITOR_PROFILE+'"')
}
try {
    $phase='open profile'
    $null=Find-Control 'Profile opened'
    Click-Control 'Connection'
    $phase='first edit'
    Type-Key $env:IFW_EDITOR_BAD
    Click-Control 'Save and apply' 'Button'
    $null=Find-Control 'Immich did not accept'
    $config=Join-Path $env:IFW_EDITOR_PROFILE 'active\config.yaml'
    if((Get-FileHash -Algorithm SHA256 -LiteralPath $config).Hash -ine $env:IFW_EDITOR_PRIOR){throw 'Rejected edit changed YAML'}
    $phase='second edit'
    Type-Key $env:IFW_EDITOR_GOOD
    Click-Control 'Save and apply' 'Button'
    $null=Find-Control 'Connection verified and configuration applied'
    if($env:IFW_EDITOR_SERVICES -eq 'yes'){
        $phase='startup shortcut'
        Click-Control 'Settings'
        $startupLink=Join-Path ([Environment]::GetFolderPath('Startup')) $env:IFW_EDITOR_LINK
        if(Test-Path -LiteralPath $startupLink){throw 'Startup entry already existed before test'}
        $shortcutOriginallyAbsent=$true
        Click-Control 'Start in background at login' 'CheckBox'
        $end=(Get-Date).AddSeconds(10)
        while (-not (Our-Shortcut) -and (Get-Date) -lt $end) {Start-Sleep -Milliseconds 200}
        if(-not (Our-Shortcut)){throw 'Missing verified per-profile startup link'}
        $services.startupLinkVerified=$true
        Click-Control 'Start in background at login' 'CheckBox'
        $end=(Get-Date).AddSeconds(10)
        while ((Test-Path -LiteralPath $startupLink) -and (Get-Date) -lt $end) {Start-Sleep -Milliseconds 200}
        if(Test-Path -LiteralPath $startupLink){throw 'Disabled startup link persists'}
        $services.startupDisabled=$true
        $phase='notification'
        Click-Control 'Overview'
        Click-Control 'Stop watching' 'Button'
        $null=Find-Control 'Watching stopped'
        $state=0
        $null=[NativeEditor]::SHQueryUserNotificationState([ref]$state)
        $services.shellNotificationState=$state
        $shownBefore=@(Select-String -LiteralPath $errorFile -Pattern '^Explorer notification: shown$' -ErrorAction SilentlyContinue).Count
        Click-Control 'Scan once' 'Button'
        $end=(Get-Date).AddSeconds(10)
        $services.notificationVisible=$false
        while ((Get-Date) -lt $end) {
            $parents=[Windows.Automation.AutomationElement]::RootElement.FindAll([Windows.Automation.TreeScope]::Children,[Windows.Automation.Condition]::TrueCondition)
            foreach($parent in $parents){
                try {
                    $v=$parent.Current
                    if($v.IsOffscreen -or (Get-Process -Id $v.ProcessId -ErrorAction SilentlyContinue).ProcessName -notin @('explorer','ShellExperienceHost','ShellHost')){continue}
                    $nodes=$parent.FindAll([Windows.Automation.TreeScope]::Subtree,[Windows.Automation.Condition]::TrueCondition)
                    foreach($node in $nodes){
                        $el=$node.Current
                        if(-not $el.IsOffscreen -and $el.Name -like '*Your requested scan has finished*'){$services.notificationVisible=$true;break}
                    }
                } catch [Windows.Automation.ElementNotAvailableException] {continue}
                if($services.notificationVisible){break}
            }
            if($services.notificationVisible){break}
            Start-Sleep -Milliseconds 180
        }
        $null=Find-Control '0 uploaded'
        $services.scanReported=$true
        $prefs=Get-ItemProperty 'HKCU:\Software\Microsoft\Windows\CurrentVersion\PushNotifications' -Name ToastEnabled -ErrorAction SilentlyContinue
        $services.toastPolicy=$prefs.ToastEnabled
    }
    $quit=Find-Control 'Quit' 'Button'
    $provider=$null
    if($quit.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$provider)) {$provider.Invoke()}
    else {Click-Control 'Quit' 'Button'}
    if([NativeEditor]::ExitCode($heldProcess,3000) -eq 259){
        $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
        $selector=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,'Discard and quit')
        $discard=$root.FindFirst([Windows.Automation.TreeScope]::Descendants,$selector)
        if($discard -and -not $discard.Current.IsOffscreen){Click-Control 'Discard and quit' 'Button'}
        else{Click-Control 'Quit' 'Button'}
    }
    $nativeExit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($env:IFW_EDITOR_SERVICES -eq 'yes'){
        $services.explorerRejectedNotification=[bool](Select-String -LiteralPath $errorFile -SimpleMatch 'Explorer did not accept a desktop notification.' -Quiet)
        $services.notificationShownCallbacks=@(Select-String -LiteralPath $errorFile -Pattern '^Explorer notification: shown$').Count
        $services.additionalShownCallbacksSinceScan=$services.notificationShownCallbacks - $shownBefore
        $services.notificationHiddenCallbacks=@(Select-String -LiteralPath $errorFile -Pattern '^Explorer notification: hidden$').Count
        $services.notificationTimeoutCallbacks=@(Select-String -LiteralPath $errorFile -Pattern '^Explorer notification: timed out$').Count
    }
    @{nativePid=$proc.Id;rejectedVisible=$true;yamlPreserved=$true;acceptedVisible=$true;quitExit=$nativeExit;
      desktopServices=$services} | ConvertTo-Json -Compress
} finally {
    if($shortcutOriginallyAbsent -and (Our-Shortcut)){Remove-Item -LiteralPath $startupLink}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    $identity.Dispose()
}
"""


def notification_id():
    path = Path(os.environ["LOCALAPPDATA"]) / "Microsoft/Windows/Notifications/wpndatabase.db"
    if not path.is_file():
        return None
    db = None
    try:
        db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=1)
        db.execute("PRAGMA query_only=ON")
        text = "Your requested scan has finished."
        return db.execute("SELECT coalesce(max(Id),0) FROM Notification WHERE instr(Payload,?) OR instr(Payload,?)",
                          (text.encode(), text.encode("utf-16-le"))).fetchone()[0]
    except sqlite3.Error:
        return None
    finally:
        if db is not None:
            db.close()


def trial(gui, worker, profile, services=False):
    import hashlib
    host = runpy.run_path(str(HERE / "windows_guest.py"))
    host["preflight"]()
    fixture = runpy.run_path(str(HERE / "worker_flow.py"))
    media = profile.with_name("editor-media")
    media.mkdir()

    def invoke(verb, payload=None):
        proc = subprocess.run([worker, "--profile", profile, verb], capture_output=True, text=True,
                              input=json.dumps(payload) if payload else "", timeout=50, check=True)
        return json.loads(proc.stdout)

    with ThreadingHTTPServer(("127.0.0.1", 0), fixture["Peer"]) as peer:
        peer.uploads, peer.rejected_key_requests = [], 0
        thread = threading.Thread(target=peer.serve_forever, daemon=True)
        thread.start()
        try:
            profile_doc = invoke("describe")
            api = f"http://127.0.0.1:{peer.server_port}/api"
            draft = dict(profile_doc, serverUrl=api, apiKey="synthetic-draft-seed", allowInsecureHttp=True,
                         localization=dict(profile_doc["localization"], language="en"),
                         sources=[{"path": str(media), "mode": "uploadNew", "extensions": [".jpg"]}])
            saved = invoke("save", draft)
            original = (profile / "active/config.yaml").read_bytes()
            suffix = 0xcbf29ce484222325
            units = str(profile).encode("utf-16-le")
            for index in range(0, len(units), 2):
                suffix = ((suffix ^ int.from_bytes(units[index:index + 2], "little")) * 0x100000001b3) % 2**64
            prior_notice = notification_id() if services else None
            report = host["run_ps"](SCRIPT, env={**os.environ, "IFW_EDITOR_EXE": str(gui),
                                    "IFW_EDITOR_PROFILE": str(profile), "IFW_EDITOR_GOOD": fixture["KEY"],
                                    "IFW_EDITOR_BAD": fixture["INVALID_KEY"],
                                    "IFW_EDITOR_SERVICES": "yes" if services else "no",
                                    "IFW_OBSERVE_NOTIFICATION": "1" if services else "0",
                                    "IFW_EDITOR_LINK": f"Immich Folder Watch Prototype {suffix:016x}.lnk",
                                    "IFW_EDITOR_PRIOR": hashlib.sha256(original).hexdigest()}, timeout=150)
            if services:
                current = notification_id()
                report["desktopServices"]["windowsHistoryReadable"] = prior_notice is not None and current is not None
                report["desktopServices"]["newNotificationInWindowsHistory"] = (
                    prior_notice is not None and current is not None and current > prior_notice)
            reopened = invoke("describe")
            if (not peer.rejected_key_requests or not reopened["hasApiKey"] or reopened["revision"] == saved["revision"]
                    or reopened["serverUrl"] != api or not invoke("check")["ok"]):
                raise RuntimeError("The independently reopened editor profile did not match the peer")
            return {**report, "invalidKeyRejectedByPeer": True, "newProcessVerifiedKey": True}
        finally:
            peer.shutdown()
            thread.join()

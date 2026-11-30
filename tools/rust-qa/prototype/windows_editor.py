"""Drive a rejected and an accepted Save and Apply through the ordinary Windows editor."""
import json
import os
from pathlib import Path
import runpy
import subprocess
import threading
from http.server import ThreadingHTTPServer

HERE = Path(__file__).resolve().parent
SCRIPT = r"""
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type -AssemblyName System.Windows.Forms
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
    [StructLayout(LayoutKind.Sequential)] struct Key {public ushort Vk,Scan;public uint Flags,Time;public UIntPtr Extra;}
    [StructLayout(LayoutKind.Explicit, Size=40)] struct Input {
        [FieldOffset(0)] public uint Type;[FieldOffset(8)] public Key Key;
    }
    [DllImport("user32",SetLastError=true)] static extern uint SendInput(uint count,Input[] input,int size);
    static void KeyEvent(uint pid,ushort vk,ushort scan,uint flags) {
        if(!Active(pid))throw new InvalidOperationException("Lost foreground editor");
        var input=new Input {Type=1,Key=new Key {Vk=vk,Scan=scan,Flags=flags}};
        if(SendInput(1,new[]{input},Marshal.SizeOf(typeof(Input)))!=1)throw new InvalidOperationException("Keyboard input failed");
    }
    public static void Replace(uint pid,string text) {
        KeyEvent(pid,17,0,0);KeyEvent(pid,65,0,0);KeyEvent(pid,65,0,2);KeyEvent(pid,17,0,2);
        KeyEvent(pid,8,0,0);KeyEvent(pid,8,0,2);
        foreach(char c in text){KeyEvent(pid,0,c,4);KeyEvent(pid,0,c,6);System.Threading.Thread.Sleep(18);}
    }
    static uint Owner(IntPtr h) {uint pid;GetWindowThreadProcessId(h,out pid);return pid;}
    public static bool Active(uint pid) {return Owner(GetForegroundWindow())==pid;}
    public static void Click(uint pid,int x,int y) {
        Point point=new Point {X=x,Y=y};
        if(!Active(pid)||Owner(WindowFromPoint(point))!=pid||!SetCursorPos(x,y))
            throw new InvalidOperationException("Input requires the foreground editor");
        mouse_event(2,0,0,0,UIntPtr.Zero);
        mouse_event(4,0,0,0,UIntPtr.Zero);
    }
    public static void Restore(Point point) {SetCursorPos(point.X,point.Y);}
}
"@
$prior=[NativeEditor]::SetThreadDpiAwarenessContext([IntPtr](-4))
$cursor=New-Object NativeEditor+Point
$null=[NativeEditor]::GetCursorPos([ref]$cursor)
$proc=Start-Process -PassThru -FilePath $env:IFW_EDITOR_EXE -ArgumentList @('--profile',('"'+$env:IFW_EDITOR_PROFILE+'"'))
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
                    if($state.Name -and $state.Name.StartsWith($name) -and $state.ProcessId -eq $proc.Id -and -not $state.IsOffscreen -and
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
    if(-not [NativeEditor]::Active($proc.Id)){throw 'Lost editor focus'}
    [NativeEditor]::Replace($proc.Id,$value)
    Start-Sleep -Milliseconds 180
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
    Click-Control 'Quit' 'Button'
    if(-not $proc.WaitForExit(12000) -or $proc.ExitCode -ne 0){throw 'Quit did not finish'}
    @{nativePid=$proc.Id;rejectedVisible=$true;yamlPreserved=$true;acceptedVisible=$true;quitExit=$proc.ExitCode} | ConvertTo-Json -Compress
} finally {
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
}
"""


def trial(gui, worker, profile):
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
            report = host["run_ps"](SCRIPT, env={**os.environ, "IFW_EDITOR_EXE": str(gui),
                                    "IFW_EDITOR_PROFILE": str(profile), "IFW_EDITOR_GOOD": fixture["KEY"],
                                    "IFW_EDITOR_BAD": fixture["INVALID_KEY"],
                                    "IFW_EDITOR_PRIOR": hashlib.sha256(original).hexdigest()}, timeout=150)
            reopened = invoke("describe")
            if (not peer.rejected_key_requests or not reopened["hasApiKey"] or reopened["revision"] == saved["revision"]
                    or reopened["serverUrl"] != api or not invoke("check")["ok"]):
                raise RuntimeError("The independently reopened editor profile did not match the peer")
            return {**report, "invalidKeyRejectedByPeer": True, "newProcessVerifiedKey": True}
        finally:
            peer.shutdown()
            thread.join()

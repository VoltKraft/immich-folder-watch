param([Parameter(Mandatory)][string]$Launcher, [ValidateSet('Cancel','Open')][string]$Action='Cancel')
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
Add-Type @'
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class RuntimeDialog {
    delegate bool Child(IntPtr window, IntPtr context);
    [DllImport("user32.dll")] static extern bool EnumChildWindows(IntPtr parent, Child visit, IntPtr context);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr w, StringBuilder s, int size);
    [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr w, StringBuilder s, int size);
    [DllImport("user32.dll")] public static extern IntPtr GetDlgItem(IntPtr window, int id);
    [DllImport("user32.dll")] public static extern bool PostMessage(IntPtr w, uint msg, IntPtr wp, IntPtr lp);
    public static string Text(IntPtr w) { var s=new StringBuilder(2048); GetWindowText(w,s,s.Capacity); return s.ToString(); }
    public static string Message(IntPtr window) {
        var texts=new List<string>();
        EnumChildWindows(window, delegate(IntPtr w, IntPtr _) {
            var c=new StringBuilder(64); GetClassName(w,c,c.Capacity);
            if (c.ToString()=="Static") texts.Add(Text(w)); return true;
        },IntPtr.Zero);
        return String.Join(" ",texts.ToArray()).Trim();
    }
}
'@
$process = Start-Process -PassThru -FilePath $Launcher -WorkingDirectory (Get-Location).Path
$null=$process.Handle
$url='https://learn.microsoft.com/cpp/windows/latest-supported-vc-redist'
try {
    $deadline = [DateTime]::UtcNow.AddSeconds(25)
    do {
        $process.Refresh()
        if ($process.HasExited) { throw ('Launcher exited before showing the runtime dialog: '+$process.ExitCode) }
        if ($process.MainWindowHandle -ne [IntPtr]::Zero) { break }
        Start-Sleep -Milliseconds 100
    } while ([DateTime]::UtcNow -lt $deadline)
    $hwnd=$process.MainWindowHandle
    if ($hwnd -eq [IntPtr]::Zero -or [RuntimeDialog]::Text($hwnd) -cne 'Immich Folder Watch') {
        throw 'Expected the native runtime dialog of this launcher.'
    }
    do {
        $message=[RuntimeDialog]::Message($hwnd)
        $open=[RuntimeDialog]::GetDlgItem($hwnd,1)
        $cancel=[RuntimeDialog]::GetDlgItem($hwnd,2)
        $names=@([RuntimeDialog]::Text($open),[RuntimeDialog]::Text($cancel))
        if ($message -and $names[0] -and $names[1]) {break}
        Start-Sleep -Milliseconds 150
    } while ([DateTime]::UtcNow -lt $deadline)
    if ($names[1].Replace('&','') -notin 'Abbrechen','Cancel' -or $message -notmatch 'Visual C\+\+' -or
        $message -notmatch 'x64' -or $message -notmatch 'Microsoft' -or $names[0].Replace('&','') -ne 'OK') {
        throw "Unexpected runtime dialog: $message / $names"
    }
    if ($Action -eq 'Open') {
        if (-not [RuntimeDialog]::PostMessage($open,0xF5,[IntPtr]::Zero,[IntPtr]::Zero)) {throw 'Could not click OK.'}
        $destination=$null
        $method='not observed'
        $end=[DateTime]::UtcNow.AddSeconds(12)
        do {
            # ShellExecute may offer the URL to the browser or report a missing association.
            if (-not $process.HasExited) {
                $process.Refresh()
                if ($process.MainWindowHandle -ne [IntPtr]::Zero) {
                    if ([RuntimeDialog]::Message($process.MainWindowHandle).Contains($url)) {
                        $method='launcher fallback dialog'
                        $destination=$url
                        $confirm=[RuntimeDialog]::GetDlgItem($process.MainWindowHandle,1)
                        $null=[RuntimeDialog]::PostMessage($confirm,0xF5,[IntPtr]::Zero,[IntPtr]::Zero)
                        break
                    }
                }
            }
            $browsers=@(Get-CimInstance Win32_Process -Filter "Name='msedge.exe' OR Name='iexplore.exe'")
            if (@($browsers | Where-Object { $_.CommandLine -match ([regex]::Escape($url)+'(["\s]|$)') }).Count) {
                $method='browser command line'
                $destination=$url
                break
            }
            foreach ($browser in $browsers) {
                $bp=Get-Process -Id $browser.ProcessId -ErrorAction SilentlyContinue
                if (-not $bp -or $bp.MainWindowHandle -eq [IntPtr]::Zero) {continue}
                try {
                    $bw=[Windows.Automation.AutomationElement]::FromHandle($bp.MainWindowHandle)
                    $edits=$bw.FindAll([Windows.Automation.TreeScope]::Descendants,
                        [Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::ControlTypeProperty,
                                                                 [Windows.Automation.ControlType]::Edit))
                    foreach ($edit in $edits) {
                        $value=$null
                        if ($edit.TryGetCurrentPattern([Windows.Automation.ValuePattern]::Pattern,[ref]$value) -and
                            $value.Current.Value -ceq $url) {$method='browser address field';$destination=$url;break}
                    }
                } catch [Windows.Automation.ElementNotAvailableException] {continue}
                if ($destination) {break}
            }
            if ($destination) {break}
            Start-Sleep -Milliseconds 150
        } while ([DateTime]::UtcNow -lt $end)
        $finished=$process.WaitForExit(1500)
        @{title='Immich Folder Watch';method=$method;destination=$destination;exited=$finished} | ConvertTo-Json -Compress
        return
    }
    if (-not [RuntimeDialog]::PostMessage($cancel,0xF5,[IntPtr]::Zero,[IntPtr]::Zero)) {throw 'Could not click Cancel.'}
    if (-not $process.WaitForExit(8000) -or $process.ExitCode -ne 2) { throw 'Cancel on the runtime dialog failed.' }
    @{title='Immich Folder Watch';message=$message;buttons=$names;exit=$process.ExitCode} | ConvertTo-Json -Compress
} finally {
    if (-not $process.HasExited) { $process.Kill(); $null=$process.WaitForExit(5000) }
    $process.Dispose()
}

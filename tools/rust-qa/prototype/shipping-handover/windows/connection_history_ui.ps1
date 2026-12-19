$phase=$env:IFW_HISTORY_PHASE
$area=$env:IFW_HISTORY_AREA
$success='[Information] Worker: Immich connectivity verified using endpoint server/ping.'
$firstWarning='[Warning] Worker: Ping check failed for endpoint server/ping with HTTP 503.'
$secondWarning='[Warning] Worker: Ping check failed for endpoint server-info/ping with HTTP 503.'
$failure='[Error] Worker: Immich fallback connectivity check failed for endpoint server-info with HTTP 503.'
$timestamp='^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3} \+00:00 '
$actions=[Collections.Generic.List[object]]::new()
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class HistoryWheel {
    [StructLayout(LayoutKind.Sequential)] struct Point {public int X,Y;}
    [DllImport("user32")] static extern IntPtr WindowFromPoint(Point pt);
    [DllImport("user32")] static extern IntPtr GetForegroundWindow();
    [DllImport("user32")] static extern uint GetWindowThreadProcessId(IntPtr hwnd,out uint pid);
    [DllImport("user32")] static extern bool SetCursorPos(int x,int y);
    [DllImport("user32")] static extern void mouse_event(uint flags,uint x,uint y,int data,UIntPtr extra);
    static uint Owner(IntPtr hwnd) {uint pid; GetWindowThreadProcessId(hwnd,out pid); return pid;}
    public static bool Scroll(uint pid,int x,int y,int delta) {
        Point pt=new Point {X=x,Y=y};
        if(Owner(GetForegroundWindow())!=pid || Owner(WindowFromPoint(pt))!=pid || !SetCursorPos(x,y))return false;
        if(Owner(GetForegroundWindow())!=pid || Owner(WindowFromPoint(pt))!=pid)return false;
        mouse_event(0x0800,0,0,delta,UIntPtr.Zero);
        return true;
    }
}
'@

function Use-Control([string]$name,[string]$kind='any') {
    $tree=[Windows.Automation.TreeScope]::Descendants
    $query=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$name)
    $focus=New-Object -ComObject WScript.Shell
    $end=(Get-Date).AddSeconds(18)
    do {
        $proc.Refresh()
        if($proc.HasExited){throw "Editor closed before $name"}
        $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
        foreach($node in $root.FindAll($tree,$query)){
            try {
                $state=$node.Current
                if($state.ProcessId -ne $proc.Id -or $state.IsOffscreen -or -not $state.IsEnabled -or
                   ($kind -ne 'any' -and $state.ControlType.ProgrammaticName -ne "ControlType.$kind")){continue}
                $pattern=$null
                if($node.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$pattern)){
                    $pattern.Invoke()
                    $method='UIA Invoke'
                } elseif($node.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern,[ref]$pattern)){
                    $pattern.Select()
                    $method='UIA Select'
                } elseif($name -eq 'Connection' -and $node.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$pattern)){
                    if($pattern.Current.ToggleState -ne [Windows.Automation.ToggleState]::On){$pattern.Toggle()}
                    $method='UIA Toggle'
                } else {
                    if(-not [NativeEditor]::Active($proc.Id)){
                        $null=$focus.AppActivate($proc.Id)
                        try {$node.SetFocus()} catch [InvalidOperationException] {}
                        continue
                    }
                    $point=[Windows.Point]::new(0.0,0.0)
                    if(-not $node.TryGetClickablePoint([ref]$point)){
                        $bounds=$state.BoundingRectangle
                        if($bounds.Width -le 0 -or $bounds.Height -le 0){continue}
                        $point=[Windows.Point]::new($bounds.Left+$bounds.Width/2,$bounds.Top+$bounds.Height/2)
                    }
                    try {[NativeEditor]::Click($proc.Id,[int]$point.X,[int]$point.Y)}
                    catch [System.Management.Automation.MethodInvocationException] {
                        if($_.Exception.InnerException -isnot [InvalidOperationException]){throw}
                        continue
                    }
                    $method='Foreground click'
                }
                $actions.Add(@{control=$name;method=$method})
                return
            } catch [Windows.Automation.ElementNotAvailableException] {continue}
        }
        Start-Sleep -Milliseconds 160
    } until((Get-Date) -ge $end)
    throw "No actionable visible control '$name' in $phase editor (foreground=$([NativeEditor]::Active($proc.Id)))"
}

function Get-Watcher {
    $worker=Join-Path (Split-Path -Parent $env:IFW_EDITOR_EXE) 'immich-folder-watch-worker.exe'
    $end=(Get-Date).AddSeconds(25)
    do {
        $found=@(Get-CimInstance Win32_Process -Filter ("ParentProcessId = "+$proc.Id) | Where-Object {
            $_.ExecutablePath -ieq $worker -and $_.CommandLine -and
            $_.CommandLine.IndexOf($env:IFW_EDITOR_PROFILE,[StringComparison]::OrdinalIgnoreCase) -ge 0 -and
            $_.CommandLine -match '\s"?watch"?(?:\s|$)' -and $_.CommandLine.Contains('--connection-status')
        })
        if($found.Count -eq 1){return (Get-Process -Id $found[0].ProcessId -ErrorAction Stop)}
        if($proc.HasExited){throw 'Editor closed while identifying its watcher'}
        Start-Sleep -Milliseconds 200
    } until((Get-Date) -ge $end)
    throw 'Missing monitoring child of the packaged editor'
}

function Wait-Row([string]$message,[string]$after='',[switch]$exact) {
    $end=(Get-Date).AddSeconds(50)
    $tree=[Windows.Automation.TreeScope]::Descendants
    $frame=Find-Control 'Session log' 'Window'
    $close=Find-Control 'Close log' 'Button'
    $query=[Windows.Automation.Condition]::TrueCondition
    if($exact){
        $query=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$message)
    }
    do {
        $proc.Refresh()
        if($proc.HasExited){throw 'Editor exited while reading connection history'}
        $box=$frame.Current.BoundingRectangle
        $clipTop=$close.Current.BoundingRectangle.Bottom
        $wheel=0
        $matches=@(foreach($node in $frame.FindAll($tree,$query)){
            try {
                $state=$node.Current
                $line=$state.Name
                if($state.ProcessId -ne $proc.Id -or $line -notmatch $timestamp){continue}
                if(-not $line.Contains($message) -or ($exact -and $line -cne $message)){continue}
                if($after -and [string]::CompareOrdinal($line.Substring(0,23),$after.Substring(0,23)) -le 0){continue}
                $row=$state.BoundingRectangle
                if($row.Width -le 0 -or $row.Height -le 0 -or $row.Right -le $box.Left -or $row.Left -ge $box.Right){continue}
                $center=$row.Top+$row.Height/2
                if($center -lt $clipTop){$wheel=120;continue}
                if($center -ge $box.Bottom){$wheel=-120;continue}
                if($state.IsOffscreen){continue}
                $line
            } catch [Windows.Automation.ElementNotAvailableException] {continue}
        })
        if($exact -and $matches.Count -gt 1){throw "Duplicate original row in the reopened session log: $message"}
        if($matches.Count){return $matches[-1]}
        if($wheel -ne 0){
            $null=(New-Object -ComObject WScript.Shell).AppActivate($proc.Id)
            $null=[HistoryWheel]::Scroll($proc.Id,[int]($box.Left+$box.Width/2),[int](($clipTop+$box.Bottom)/2),$wheel)
        }
        Start-Sleep -Milliseconds 200
    } until((Get-Date) -ge $end)
    throw "Missing timestamped UIA row during $phase session: $message"
}

$watcher=$null
try {
    $null=Find-Control 'Connection'
    $window=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $pattern=$null
    if($window.TryGetCurrentPattern([Windows.Automation.WindowPattern]::Pattern,[ref]$pattern) -and $pattern.Current.CanMaximize){
        $pattern.SetWindowVisualState([Windows.Automation.WindowVisualState]::Maximized)
    }
    $null=(New-Object -ComObject WScript.Shell).AppActivate($proc.Id)
    $watcher=Get-Watcher
    $null=$watcher.Handle
    if($phase -eq 'overview'){
        . (Join-Path $area 'connection_details_ui.ps1')
        return
    }
    Use-Control 'Connection'
    Use-Control 'Open logs' 'Button'
    $null=Find-Control 'Close log' 'Button'
    if($phase -eq 'live'){
        $initial=Wait-Row $success
        [IO.File]::WriteAllText((Join-Path $area 'outage'),'')
        $failed=Wait-Row $failure
        [IO.File]::WriteAllText((Join-Path $area 'recovered'),'')
        $warnings=@((Wait-Row $firstWarning),(Wait-Row $secondWarning))
        $restored=Wait-Row $success $failed
        $entries=@($initial)+$warnings+@($failed,$restored)
        $times=@($entries | ForEach-Object {$_.Substring(0,23)})
        if(($times -join ',') -cne (($times | Sort-Object) -join ',') -or $times[0] -eq $times[1]){
            throw 'The displayed connection checks did not follow the observed outage and recovery'
        }
    } else {
        $originals=Get-Content -Raw -LiteralPath (Join-Path $area 'originals.json') | ConvertFrom-Json
        $null=Wait-Row $success $originals[-1]
        $entries=@(foreach($row in $originals){Wait-Row $row -exact})
    }
    if($watcher.HasExited){throw 'The original editor watcher stopped during its session'}
    Use-Control 'Close log' 'Button'
    $result=@{editorPid=$proc.Id;watcherPid=$watcher.Id;hwnd=$proc.MainWindowHandle.ToInt64()
              sessionId=$proc.SessionId;entries=$entries}
    Use-Control 'Quit' 'Button'
    $result.actions=$actions.ToArray()
    $result.quitExit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($result.quitExit -ne 0 -or -not $watcher.WaitForExit(12000)){throw 'Ordinary Quit did not stop the editor and watcher'}
    $result | ConvertTo-Json -Depth 4 -Compress
} finally {
    if($watcher){$watcher.Dispose()}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    $identity.Dispose()
}

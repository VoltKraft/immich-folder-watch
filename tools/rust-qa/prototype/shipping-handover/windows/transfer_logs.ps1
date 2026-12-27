$phase=$env:IFW_LOG_PHASE
$gui=$env:IFW_EDITOR_EXE
function Read-TransferRows($close,$wanted) {
    Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class LogWheel {
    [DllImport("user32.dll")] static extern bool SetCursorPos(int x,int y);
    [DllImport("user32.dll")] static extern void mouse_event(uint flags,uint dx,uint dy,int data,UIntPtr info);
    public static void Up(int x,int y) {
        if(!SetCursorPos(x,y))throw new InvalidOperationException("Could not point at the log");
        mouse_event(0x0800,0,0,240,UIntPtr.Zero);
    }
}
'@
    $seen=@{}
    $box=$close.Current.BoundingRectangle
    for($i=0;$i -lt 12;$i++){
        $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
        $nodes=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
        foreach($node in $nodes){
            try{
                $v=$node.Current
                if($v.ProcessId -eq $proc.Id -and -not $v.IsOffscreen -and $wanted -ccontains $v.Name){$seen[$v.Name]=$v.Name}
            }catch [Windows.Automation.ElementNotAvailableException]{continue}
        }
        if($seen.Count -eq $wanted.Count){return @(foreach($name in $wanted){$seen[$name]})}
        if(-not [NativeEditor]::Active($proc.Id)){throw 'The log viewer lost the foreground'}
        [LogWheel]::Up([int]($box.Left+130),[int]($box.Bottom+65))
        Start-Sleep -Milliseconds 150
    }
    throw "Read $($seen.Count) of $($wanted.Count) expected saved log rows"
}
try {
    if($phase -ceq 'first'){
        $end=(Get-Date).AddSeconds(65)
        do {
            $up=0;$down=0
            foreach($file in @(Get-ChildItem -LiteralPath $env:IFW_PRIVATE_ACTIVITY -Filter '*.log' -ErrorAction SilentlyContinue)){
                foreach($row in [IO.File]::ReadAllLines($file.FullName)){
                    if($row -match 'Scan finished\. Uploaded (\d+), downloaded (\d+),'){$up += [int]$matches[1];$down += [int]$matches[2]}
                }
            }
            if($up -eq 2 -and $down -eq 2){break}
            Start-Sleep -Milliseconds 150
        } until((Get-Date) -ge $end)
        if($up -ne 2 -or $down -ne 2){throw "Saved scan totals are $up uploaded, $down downloaded"}
        $line=(Wait-Label $proc @('0 failed')).Current.Name
    }else{
        $line=(Wait-Label $proc @('4 unchanged')).Current.Name
    }
    $r=@{pid=$proc.Id;summary=$line}
    $watch=@(Watcher $proc)
    if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){throw 'Missing the private watcher'}
    $r.watcher=$watch[0].ProcessId
    if($phase -ceq 'reopen'){
        Click-Control 'Open logs' 'Button'
        $close=Wait-Label $proc @('Close log') -Exact
        [string[]]$expectedLines=ConvertFrom-Json $env:IFW_LOG_LINES
        $r.observedLogs=@(Read-TransferRows $close $expectedLines)
        Click-Control 'Close log' 'Button'
    }
    if($phase -ceq 'refusal'){
        [IO.File]::Copy($env:IFW_REFUSED_DVD,$env:IFW_REFUSED_LOCAL,$false)
        $r.summary=(Wait-Label $proc @('1 failed')).Current.Name
    }
    if(@(Watcher $proc)[0].ProcessId -ne $r.watcher){throw 'Monitoring worker changed during the observation'}
    Click-Control 'Quit' 'Button'
    $r.exit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($r.exit -ne 0){throw "Desktop exit code $($r.exit) in $phase"}
    $r|ConvertTo-Json -Depth 4 -Compress
} finally {
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $proc.HasExited){$proc.Kill();$proc.WaitForExit()}
    $identity.Dispose()
}

# Appended only to windows_editor.EDITOR_HOST in the disposable offline test VM.
$area=$env:IFW_EXIT_AREA
$worker='C:\ifw-ui\app\immich-folder-watch-worker.exe'
$session=(Get-Process -Id $PID).SessionId
function Wait-For([scriptblock]$probe,[int]$seconds=20) {
    $timer=[Diagnostics.Stopwatch]::StartNew()
    do {
        if($proc.HasExited -or [IO.File]::Exists((Join-Path $area 'abort'))){throw 'Trial interrupted'}
        $value=& $probe
        if($value){return $value}
        Start-Sleep -Milliseconds 150
    } while($timer.Elapsed.TotalSeconds -lt $seconds)
    throw 'Missing observer condition'
}
function Editor-Identity {
    if($proc.HasExited -or $identity.HasExited -or $identity.SessionId -ne $session -or
       $session -ne [ExitConsole]::WTSGetActiveConsoleSessionId() -or
       -not [NativeEditor]::Foreground($proc.Id,$hwnd)){throw 'Lost the original editor window'}
    return [ordered]@{pid=$proc.Id;created=$identity.StartTime.ToUniversalTime().ToFileTimeUtc()
        session=$session;hwnd=$hwnd.ToInt64()}
}
function Test-WatchCommand([string]$line,[string]$image,[string]$profile,[string]$revision) {
    # These three inputs cannot contain spaces, quotes or backslashes at the end.
    $exe=[regex]::Escape($image)
    $dir=[regex]::Escape($profile)
    $rev=[regex]::Escape($revision)
    $pattern='^(?:"'+$exe+'"|'+$exe+') --profile (?:"'+$dir+'"|'+$dir+')'+
        ' watch --progress --connection-status --connection-details'+
        ' --expect-revision '+$rev+'\z'
    return $line -cmatch $pattern
}
function Find-Watch {
    $found=@(Get-CimInstance Win32_Process -Filter ('ParentProcessId='+$proc.Id) | Where-Object {
        if($_.Name -ieq 'immich-folder-watch-worker.exe'){
            if(-not $_.CommandLine){throw 'Unreadable worker arguments'}
            $_.CommandLine -cmatch '\s"?watch"?(?:\s|$)'
        }
    })
    if($found.Count -eq 0){return}
    if($found.Count -ne 1 -or $found[0].ParentProcessId -ne $proc.Id -or
       $found[0].ExecutablePath -ine $worker -or $found[0].SessionId -ne $session -or
       -not (Test-WatchCommand $found[0].CommandLine $worker $env:IFW_EDITOR_PROFILE $env:IFW_REVISION)){
        throw 'Ambiguous or unrelated watcher'
    }
    return $found[0]
}
function Confirm-Watch($child) {
    $row=Find-Watch
    $hash=(Get-FileHash -LiteralPath $worker -Algorithm SHA256).Hash.ToLowerInvariant()
    $null=Editor-Identity
    if(-not $row -or $row.ProcessId -ne $child.Id -or $row.ParentProcessId -ne $proc.Id -or
       $child.SessionId -ne $session -or $child.MainModule.FileName -ine $worker -or
       $hash -cne $env:IFW_WATCH_HASH -or $child.HasExited){throw 'Unexpected watch process'}
    return [ordered]@{pid=$child.Id;created=$child.StartTime.ToUniversalTime().ToFileTimeUtc()
        session=$child.SessionId;parent=$row.ParentProcessId;sha256=$hash;exactProfile=$true;verb='watch'
        revision=$env:IFW_REVISION}
}
function Transfer([int]$index,$child) {
    $null=Confirm-Watch $child
    [IO.File]::WriteAllText((Join-Path $area "ready-$index"),'')
    $null=Wait-For { [IO.File]::Exists((Join-Path $area "committed-$index")) } 60
    $null=Wait-For {
        $names=@(Read-Overview)
        # The Activity log legitimately retains the old diagnostic after a successful restart.
        ('Stop watching' -cin $names -and 'Last scan' -cin $names -and 'Inactive' -cin $names -and
            'Sync error' -cnotin $names)
    }
    return Confirm-Watch $child
}
function Read-Overview {
    $window=[Windows.Automation.AutomationElement]::FromHandle($hwnd)
    $all=$window.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
    foreach($node in $all) {
        $state=$node.Current
        if($state.ProcessId -eq $proc.Id -and -not $state.IsOffscreen -and
           ($state.ControlType.ProgrammaticName -ne 'ControlType.Button' -or $state.IsEnabled)){$state.Name}
    }
}
function Press([string]$name) {
    $node=Wait-For {
        $window=[Windows.Automation.AutomationElement]::FromHandle($hwnd)
        $buttons=@($window.FindAll([Windows.Automation.TreeScope]::Descendants,
            [Windows.Automation.Condition]::TrueCondition) | Where-Object {
            $item=$_.Current
            $item.ProcessId -eq $proc.Id -and $item.ControlType.ProgrammaticName -eq 'ControlType.Button' -and
                $item.Name -ceq $name -and $item.IsEnabled -and -not $item.IsOffscreen
        })
        if($buttons.Count -gt 1){throw 'Ambiguous editor button'}
        if($buttons.Count -eq 1){return $buttons[0]}
    }
    $null=Editor-Identity
    if($node.Current.Name -cne $name -or -not $node.Current.IsEnabled){throw 'Unexpected button'}
    $node.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
}
try {
    Add-Type -TypeDefinition @'
using System.Runtime.InteropServices;
public static class ExitConsole {
    [DllImport("kernel32")] public static extern uint WTSGetActiveConsoleSessionId();
}
'@
    $principal=[Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
    if($env:COMPUTERNAME -ine 'IFW-DESKTOP-QA' -or $env:USERNAME -ine 'ifw-ui' -or $session -le 0 -or
       $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) -or
       -not (Get-CimInstance Win32_ComputerSystem).HypervisorPresent -or @(Get-NetAdapter -ErrorAction Stop).Count -or
       $area -cnotmatch '^C:\\ifw-ui\\watch-exit-[a-z0-9_]{8}\z' -or
       $env:IFW_EDITOR_PROFILE -cne (Join-Path $area 'profile') -or
       $identity.MainModule.FileName -ine 'C:\ifw-ui\app\immich-folder-watch.exe' -or
       $env:IFW_WATCH_HASH -cnotmatch '^[a-f0-9]{64}\z' -or $env:IFW_REVISION -cnotmatch '^[a-f0-9]{64}\z'){
        throw 'Not a disposable console'
    }
    $shells=@(Get-Process explorer | Where-Object SessionId -eq $session)
    if($shells.Count -ne 1){throw 'Unclear Explorer identity'}
    $null=Find-Control 'Stop watching' 'Button'
    $hwnd=$proc.MainWindowHandle
    $window=[Windows.Automation.AutomationElement]::FromHandle($hwnd)
    $wp=$null
    if($window.TryGetCurrentPattern([Windows.Automation.WindowPattern]::Pattern,[ref]$wp) -and $wp.Current.CanMaximize){
        $wp.SetWindowVisualState([Windows.Automation.WindowVisualState]::Maximized)
    }
    $null=(New-Object -ComObject WScript.Shell).AppActivate($proc.Id)
    $null=Wait-For {[NativeEditor]::Foreground($proc.Id,$hwnd)}
    $editor=Editor-Identity
    $old=Get-Process -Id (Wait-For {Find-Watch}).ProcessId
    $oldHandle=$old.Handle
    $first=Transfer 0 $old
    # Retain this exact handle throughout both observations. Never select by process name alone.
    $old.Kill()
    if(-not $old.WaitForExit(15000)){throw 'Initial watcher did not exit'}
    $code=[NativeEditor]::ExitCode($oldHandle,0)
    if($code -eq 0 -or $code -eq 259){throw 'Expected an unexpected exit'}
    $null=Wait-For {
        $names=@(Read-Overview)
        ('Start watching' -cin $names -and 'Sync error' -cin $names -and ($names -cmatch '^Worker exited with '))
    }
    $names=@(Read-Overview)
    $diagnostic=@($names -cmatch '^Worker exited with ' | Select-Object -Unique)
    if('Sync error' -cnotin $names -or $diagnostic.Count -ne 1 -or (Find-Watch)){throw 'Missing unique exit state'}
    $atError=Editor-Identity
    Press 'Start watching'
    $new=Get-Process -Id (Wait-For {Find-Watch}).ProcessId
    $newHandle=$new.Handle
    if($new.Id -eq $old.Id){throw 'Missing replacement'}
    $second=Transfer 1 $new
    $afterRestart=Editor-Identity
    Press 'Quit'
    if(-not $new.WaitForExit(15000) -or -not $identity.WaitForExit(15000)){throw 'Quit timed out'}
    [ordered]@{editor=$editor;atError=$atError;afterRestart=$afterRestart;explorer=$shells[0].Id
        first=$first;second=$second;unexpectedExit=$code;errorTitle='Sync error';diagnostic=$diagnostic[0]
        start='Start watching';stop='Stop watching';errorCleared=$true;noAutomaticRestart=$true
        watchExit=[NativeEditor]::ExitCode($newHandle,0);editorExit=[NativeEditor]::ExitCode($heldProcess,0)
    } | ConvertTo-Json -Depth 4 -Compress
} catch {
    [IO.File]::WriteAllText((Join-Path $area 'failure'),[string]$_.InvocationInfo.ScriptLineNumber,[Text.Encoding]::ASCII)
    if($hwnd -and -not $proc.HasExited -and [NativeEditor]::Foreground($proc.Id,$hwnd)){
        try {Press 'Quit';$null=$proc.WaitForExit(5000)} catch {}
    }
    throw
} finally {
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}

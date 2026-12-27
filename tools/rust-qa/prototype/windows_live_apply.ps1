Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class NativeWatchArguments {
    [DllImport("shell32.dll", CharSet=CharSet.Unicode, SetLastError=true)]
    static extern IntPtr CommandLineToArgvW(string command, out int count);
    [DllImport("kernel32.dll")] static extern IntPtr LocalFree(IntPtr ptr);
    public static string[] Read(string command) {
        int count;
        IntPtr buffer=CommandLineToArgvW(command,out count);
        if(buffer==IntPtr.Zero)throw new InvalidOperationException("Cannot read watch process arguments");
        try {
            string[] result=new string[count];
            for(int i=0;i<count;i++)result[i]=Marshal.PtrToStringUni(Marshal.ReadIntPtr(buffer,i*IntPtr.Size));
            return result;
        } finally {LocalFree(buffer);}
    }
}
'@
function Watch-Child {
    $expected=Join-Path (Split-Path $env:IFW_EDITOR_EXE -Parent) 'immich-folder-watch-worker.exe'
    $revision=(Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $env:IFW_EDITOR_PROFILE 'active\config.yaml')).Hash.ToLowerInvariant()
    $items=@(Get-CimInstance Win32_Process -Filter ("ParentProcessId = "+$proc.Id) | Where-Object {
        if($_.ExecutablePath -ine $expected -or -not $_.CommandLine){return $false}
        $tokens=[NativeWatchArguments]::Read($_.CommandLine)
        $revisionArg=5
        if($env:IFW_CONNECTION_TOOLS -eq 'yes'){
            if($tokens.Length -ne 8 -or $tokens[5] -cne '--connection-status'){return $false}
            $revisionArg=6
        }
        return $tokens.Length -eq ($revisionArg+2) -and $tokens[0] -ieq $expected -and
            $tokens[1] -ceq '--profile' -and $tokens[2] -ieq $env:IFW_EDITOR_PROFILE -and
            $tokens[3] -ceq 'watch' -and $tokens[4] -ceq '--progress' -and
            $tokens[$revisionArg] -ceq '--expect-revision' -and $tokens[$revisionArg+1] -ceq $revision
    })
    if($items.Count -gt 1){throw 'Observed multiple watchers owned by the same editor'}
    if($items.Count){return [int]$items[0].ProcessId}
    return 0
}
function Await-Watch([int]$old) {
    $limit=(Get-Date).AddSeconds(16)
    do {
        $pidFound=Watch-Child
        if($pidFound -gt 0 -and $pidFound -ne $old){
            $held=Get-Process -Id $pidFound
            $null=$held.Handle
            return $held
        }
        Start-Sleep -Milliseconds 180
    } until ((Get-Date) -ge $limit)
    throw "Did not find the new watch at $phase"
}
function Probe-Upload([string]$folder,[string]$sample) {
    $path=Join-Path $folder ($sample+'.jpg')
    $bytes=[System.Text.Encoding]::ASCII.GetBytes($sample)
    [IO.File]::WriteAllBytes($path,$bytes)
    $ack=Join-Path $env:IFW_RECEIPTS $sample
    $limit=(Get-Date).AddSeconds(30)
    while(-not [IO.File]::Exists($ack) -and (Get-Date) -lt $limit){Start-Sleep -Milliseconds 120}
    if(-not [IO.File]::Exists($ack) -or [Convert]::ToBase64String([IO.File]::ReadAllBytes($ack)) -cne [Convert]::ToBase64String($bytes)){
        throw "Original multipart bytes did not reach the peer for $sample"
    }
}
function Assert-NoPermissionReport {
    $null=Find-Control 'Check edited connection' 'Button'
    $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $nodes=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
    $stale=@(foreach($node in $nodes){
        try {
            $name=$node.Current.Name
            if($node.Current.ProcessId -eq $proc.Id -and $name -like 'asset.upload*Passed'){$name}
        } catch [Windows.Automation.ElementNotAvailableException] {}
    })
    if($stale.Count){throw ('Stale permission report after editing the draft: '+($stale -join ', '))}
    $null=Find-Control 'Permissions have not been checked for these settings'
}
function Test-ConnectionTools {
    $config=Join-Path $env:IFW_EDITOR_PROFILE 'active\config.yaml'
    foreach($key in @($env:IFW_EDITOR_BAD,$env:IFW_EDITOR_GOOD)){
        Type-Key $key
        Click-Control 'Check edited connection' 'Button'
        if($key -ceq $env:IFW_EDITOR_BAD){$null=Find-Control 'Immich did not accept'}
        else{$null=Find-Control 'Connection check passed'}
        if((Get-FileHash -Algorithm SHA256 -LiteralPath $config).Hash -ine $env:IFW_EDITOR_PRIOR -or $first.HasExited -or (Watch-Child) -ne $first.Id){
            throw 'The edited connection check modified the active settings or displaced the running watcher'
        }
    }
    Click-Control 'Last permission check'
    $permission=(Find-Control 'asset.upload').Current.Name
    if($permission -notlike 'asset.upload*Passed'){throw "Unexpected upload permission state: $permission"}
    Type-Key $env:IFW_DELAYED_KEY
    Assert-NoPermissionReport
    Click-Control 'Check edited connection' 'Button'
    $limit=(Get-Date).AddSeconds(12)
    while(-not (Test-Path (Join-Path $env:IFW_RECEIPTS 'inspection-started')) -and (Get-Date) -lt $limit){
        Start-Sleep -Milliseconds 80
    }
    if(-not (Test-Path (Join-Path $env:IFW_RECEIPTS 'inspection-started'))){throw 'Edited check did not reach the delayed peer'}
    $expected=Join-Path (Split-Path $env:IFW_EDITOR_EXE -Parent) 'immich-folder-watch-worker.exe'
    $checks=@(Get-CimInstance Win32_Process -Filter ("ParentProcessId = "+$proc.Id) | Where-Object {
        if($_.ExecutablePath -ine $expected -or -not $_.CommandLine){return $false}
        $argsSeen=[NativeWatchArguments]::Read($_.CommandLine)
        return $argsSeen.Length -eq 4 -and $argsSeen[0] -ieq $expected -and $argsSeen[1] -ceq '--profile' -and
            $argsSeen[2] -ieq $env:IFW_EDITOR_PROFILE -and $argsSeen[3] -ceq 'inspect-connection'
    })
    if($checks.Count -ne 1){throw 'Expected one blocked inspection process belonging to the active editor'}
    $checking=Get-Process -Id $checks[0].ProcessId
    $null=$checking.Handle
    if(-not (Find-Control 'API key' 'Edit').Current.IsEnabled){throw 'The draft cannot be edited during its read-only inspection'}
    Type-Key $env:IFW_EDITOR_BAD
    if($checking.HasExited){throw 'The original inspection ended before the edit reached the open draft'}
    [IO.File]::WriteAllText((Join-Path $env:IFW_RECEIPTS 'release-inspection'),'resume')
    if(-not $checking.WaitForExit(15000)){throw 'The original inspection did not finish after releasing the peer'}
    $checking.Dispose()
    Start-Sleep -Milliseconds 350
    Assert-NoPermissionReport
    Click-Control 'Check edited connection' 'Button'
    $null=Find-Control 'Immich did not accept'
    if(-not (Test-Path (Join-Path $env:IFW_RECEIPTS 'checked-later-draft'))){throw 'The edited replacement key did not reach its independent check'}
    if((Get-FileHash -Algorithm SHA256 -LiteralPath $config).Hash -ine $env:IFW_EDITOR_PRIOR -or
        $first.HasExited -or (Watch-Child) -ne $first.Id){throw 'The delayed inspection changed the active worker or configuration'}
    $shell=New-Object -ComObject Shell.Application
    function Find-LogWindow {
        foreach($window in $shell.Windows()){
            try {
                if([IO.Path]::GetFileName($window.FullName) -ieq 'explorer.exe' -and $window.Document.Folder.Self.Path -ieq $env:IFW_LOG_DIRECTORY){return $window}
            } catch [System.Runtime.InteropServices.COMException] {}
        }
    }
    if(Find-LogWindow){throw 'Selected log directory was already open in Explorer'}
    Click-Control 'Open logs' 'Button'
    $limit=(Get-Date).AddSeconds(15)
    $window=$null
    do {$window=Find-LogWindow;if(-not $window){Start-Sleep -Milliseconds 180}} until ($window -or (Get-Date) -ge $limit)
    if(-not $window){throw 'Explorer did not open the selected private log directory'}
    $explorerHandle=[int64]$window.HWND
    if($explorerHandle -eq 0 -or -not $window.Visible){throw 'Selected Explorer window was not visible'}
    $window.Quit()
    $activation=New-Object -ComObject WScript.Shell
    $limit=(Get-Date).AddSeconds(10)
    do {
        if(-not [NativeEditor]::Active($proc.Id)){$null=$activation.AppActivate($proc.Id);Start-Sleep -Milliseconds 200}
    } until ([NativeEditor]::Active($proc.Id) -or (Get-Date) -ge $limit)
    if(-not [NativeEditor]::Active($proc.Id)){throw 'Editor did not regain foreground after closing the private log window'}
    return @{failedDraftKeptWatch=$true;passedDraftKeptWatch=$true;permission=$permission;staleReportCleared=$true;
        editedDuringCheck=$true;lateReportDiscarded=$true;replacementKeyChecked=$true;logDirectoryOpened=$true;explorerHwnd=$explorerHandle}
}
$held=@()
try {
    $phase='normal start'
    $null=Find-Control 'Stop watching' 'Button'
    $first=Await-Watch 0
    $held+=@($first)
    $null=Find-Control '0 uploaded'
    if($env:IFW_LIVE_REOPEN -eq 'yes'){
        Probe-Upload $env:IFW_NEW_FOLDER 'foreground-reopen'
        Click-Control 'Stop watching' 'Button'
        if(-not $first.WaitForExit(10000)){throw 'Watcher remained alive on the second explicit stop'}
        $null=Find-Control 'Watching stopped'
        Click-Control 'Quit' 'Button'
        $exit=[NativeEditor]::ExitCode($heldProcess,12000)
        if($exit -ne 0){throw 'Reopened editor did not quit cleanly'}
        @{editorPid=$proc.Id;watchPid=$first.Id;explicitStop=$true;quitExit=$exit} | ConvertTo-Json -Compress
        return
    }
    Probe-Upload $env:IFW_OLD_FOLDER 'automatic-start'
    $phase='rejected live settings'
    Click-Control 'Connection'
    $details=$null
    if($env:IFW_CONNECTION_TOOLS -eq 'yes'){$details=Test-ConnectionTools}
    Type-Key $env:IFW_EDITOR_BAD
    Click-Control 'Save and apply' 'Button'
    $null=Find-Control 'Immich did not accept'
    $config=Join-Path $env:IFW_EDITOR_PROFILE 'active\config.yaml'
    if((Get-FileHash -Algorithm SHA256 -LiteralPath $config).Hash -ine $env:IFW_EDITOR_PRIOR -or (Watch-Child) -ne $first.Id -or $first.HasExited){
        throw 'The first rejected edit displaced the original watcher or modified the original configuration'
    }
    $phase='second permission check'
    Type-Key 'valid-during-initial-check-only'
    Click-Control 'Save and apply' 'Button'
    $limit=(Get-Date).AddSeconds(30)
    while(-not (Test-Path (Join-Path $env:IFW_RECEIPTS 'second-check')) -and (Get-Date) -lt $limit){Start-Sleep -Milliseconds 150}
    if(-not (Test-Path (Join-Path $env:IFW_RECEIPTS 'second-check'))){throw 'Second permission check did not reach the peer'}
    $null=Find-Control 'Immich did not accept'
    if((Get-FileHash -Algorithm SHA256 -LiteralPath $config).Hash -ine $env:IFW_EDITOR_PRIOR){throw 'Second check altered stored settings'}
    if(-not $first.WaitForExit(10000)){throw 'The previous watcher did not exit before writer validation'}
    Click-Control 'Overview'
    $null=Find-Control 'Stop watching' 'Button'
    $restored=Await-Watch $first.Id
    $held+=@($restored)
    $null=Find-Control '0 uploaded'
    Probe-Upload $env:IFW_OLD_FOLDER 'restored-settings'
    $phase='live source change'
    Click-Control 'Connection'
    Type-Key $env:IFW_EDITOR_GOOD
    Click-Control 'Folders'
    Click-Control 'Add folder' 'Button'
    Click-Control 'Local folder' 'Edit'
    $field=Find-Control 'Local folder' 'Edit'
    if(-not $field.Current.HasKeyboardFocus){throw 'New path editor is not focused'}
    Add-Type -AssemblyName System.Windows.Forms
    [Windows.Forms.Clipboard]::SetText($env:IFW_NEW_FOLDER)
    [NativeEditor]::Paste($proc.Id)
    # Keep both sources library-only for this permission and watcher-replacement trial.
    Click-Control 'Immich album' 'Edit'
    [NativeEditor]::Replace($proc.Id,'')
    Click-Control 'Save and apply' 'Button'
    $null=Find-Control 'Connection verified and configuration applied'
    if(-not $restored.WaitForExit(10000)){throw 'Old revision continued after the new settings were published'}
    Click-Control 'Overview'
    $null=Find-Control 'Stop watching' 'Button'
    $replacement=Await-Watch $restored.Id
    $held+=@($replacement)
    $null=Find-Control '0 uploaded'
    Probe-Upload $env:IFW_NEW_FOLDER 'new-source-data'
    Click-Control 'Stop watching' 'Button'
    if(-not $replacement.WaitForExit(10000)){throw 'Replacement watcher did not stop'}
    $null=Find-Control 'Watching stopped'
    Click-Control 'Quit' 'Button'
    $exit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($exit -ne 0){throw 'Nonzero ordinary Quit'}
    @{editorPid=$proc.Id;foregroundWatch=$first.Id;retainedWatchAfterFirstRefusal=$first.Id;restoredWatch=$restored.Id;
      appliedWatch=$replacement.Id;oldSettingsPreserved=$true;explicitStop=$true;quitExit=$exit;connectionTools=$details} | ConvertTo-Json -Compress
} finally {
    foreach($entry in $held){$entry.Dispose()}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    $identity.Dispose()
}


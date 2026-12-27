$gui=$env:IFW_EDITOR_EXE
$mode='pending upload filter order'
$phase=$env:IFW_PENDING_PHASE
$folder=$env:IFW_TEST_FOLDER
$testArea=$env:IFW_PENDING_AREA
Add-Type -AssemblyName System.Windows.Forms
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class PendingWindow {
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr window,int action);
}
'@
function Wait-Settled([int]$count) {
    $sep='  '+[char]183+'  '
    $text=('0 uploaded','0 downloaded',"$count unchanged",'0 pending','0 failed') -join $sep
    $null=Wait-Label $proc @($text) -Exact
}
function Wait-Receipt([string]$name) {
    $limit=(Get-Date).AddSeconds(25)
    while(-not (Test-Path -LiteralPath (Join-Path $testArea $name))) {
        if((Get-Date) -ge $limit){throw "Missing synthetic peer receipt: $name"}
        Start-Sleep -Milliseconds 100
    }
}
function Current-Watcher {
    $limit=(Get-Date).AddSeconds(12)
    do {
        $watch=@(Watcher $proc)
        if($watch.Count -eq 1 -and $watch[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)) {
            return $watch[0].ProcessId
        }
        Start-Sleep -Milliseconds 150
    } while((Get-Date) -lt $limit)
    throw 'Missing watcher in the selected private profile'
}
function Write-Original([string]$name,[string]$content) {
    [IO.File]::WriteAllBytes((Join-Path $folder $name),[Text.Encoding]::ASCII.GetBytes($content))
}
try {
    $null=Find-Control 'Stop watching' 'Button'
    $null=[PendingWindow]::ShowWindow($proc.MainWindowHandle,3)
    $first=Current-Watcher
    $result=@{editorPid=$proc.Id;firstWatcherPid=$first;phase=$phase}
    if($phase -eq 'edit') {
        Wait-Settled 1
        Write-Original 'queue.png' 'queued'
        Wait-Receipt 'queued-503'
        Click-Control 'Stop watching' 'Button'
        $null=Find-Control 'Watching stopped'
        if(@(Watcher $proc).Count -ne 0){throw 'Original watcher remained active'}
        Write-Original 'offline.jpg' 'offline'
        Click-Control 'Folders'
        Click-Control $folder
        Click-Control 'File filters'
        Click-Control 'File extensions' 'Edit'
        $field=Find-Control 'File extensions' 'Edit'
        if(-not $field.Current.HasKeyboardFocus){throw 'Extension editor is not focused'}
        [Windows.Forms.Clipboard]::SetText('.jpg; .png')
        [NativeEditor]::Paste($proc.Id)
        $changed=Find-Control 'File extensions' 'Edit'
        $pattern=$changed.GetCurrentPattern([Windows.Automation.TextPattern]::Pattern)
        $result.typedExtensions=$pattern.DocumentRange.GetText(-1).TrimEnd([char]13,[char]10)
        Click-Control 'Connection'
        Click-Control 'Save and apply' 'Button'
        $confirmed=Wait-Label $proc @('Connection verified and configuration applied','Configuration applied with permission warnings') -Exact
        $result.applyConfirmation=$confirmed.Current.Name
        [IO.File]::WriteAllText((Join-Path $testArea 'applied'),'yes')
        Click-Control 'Overview'
        Click-Control 'Start watching' 'Button'
        $second=Current-Watcher
        if($first -eq $second){throw 'Expected a separate watcher after Start'}
        $result.resumedWatcherPid=$second
        if($env:IFW_PENDING_CONTROL -eq 'fixed'){Wait-Receipt 'queued-201'}
        else {Wait-Settled 3}
        Write-Original 'later.jpg' 'later'
        Wait-Receipt 'later-201'
    } elseif($phase -eq 'reopen') {
        Wait-Settled 4
    } else {throw "Unknown phase: $phase"}
    Click-Control 'Quit' 'Button'
    if([NativeEditor]::ExitCode($heldProcess,12000) -ne 0){throw 'Ordinary editor did not quit cleanly'}
    $result.normalQuit=$true
    $result | ConvertTo-Json -Compress
} finally {
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    $identity.Dispose()
}

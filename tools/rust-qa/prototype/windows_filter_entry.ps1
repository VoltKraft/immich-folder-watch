$gui=$env:IFW_EDITOR_EXE
$mode='folder filter entry'
$phase=$env:IFW_FILTER_PHASE
$folder=$env:IFW_TEST_FOLDER
Add-Type -AssemblyName System.Windows.Forms
Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
public static class FilterWindow {
    [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr window,int action);
}
'@
function Wait-Settled([int]$count) {
    $sep='  '+[char]183+'  '
    $text=('0 uploaded','0 downloaded',"$count unchanged",'0 pending','0 failed') -join $sep
    $null=Wait-Label $proc @($text) -Exact
}
function Open-Filters {
    Click-Control 'Folders'
    Click-Control $folder
    Click-Control 'File filters'
    $null=Find-Control 'File extensions' 'Edit'
}
function Set-List([string]$name,[string]$value){
    Click-Control $name 'Edit'
    $field=Find-Control $name 'Edit'
    if(-not $field.Current.HasKeyboardFocus){throw "Missing keyboard focus for $name"}
    [Windows.Forms.Clipboard]::SetText($value)
    [NativeEditor]::Paste($proc.Id)
}
function Read-List([string]$name){
    $field=Find-Control $name 'Edit'
    $pattern=$field.GetCurrentPattern([Windows.Automation.TextPattern]::Pattern)
    return $pattern.DocumentRange.GetText(-1).TrimEnd([char]13,[char]10)
}
try {
    $null=Find-Control 'Stop watching' 'Button'
    $null=[FilterWindow]::ShowWindow($proc.MainWindowHandle,3)
    Wait-Settled ([int]$env:IFW_FILTER_COUNT)
    $watch=@(Watcher $proc)
    if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){throw 'Missing the watcher for this profile'}
    Click-Control 'Stop watching' 'Button'
    $null=Find-Control 'Watching stopped'
    Open-Filters
    if($phase -ceq 'exclusions'){
        Set-List 'Excluded folders' 'Hidden,Archive'
        Set-List 'Excluded filenames' 'private.jpg;passport.jpg'
    } elseif ($phase -ceq 'extensions') {
        Set-List 'File extensions' '.jpg, .png; .jpeg'
    }
    $fields=@{extensions=(Read-List 'File extensions');directories=(Read-List 'Excluded folders');
              filenames=(Read-List 'Excluded filenames')}
    if($phase -in @('exclusions','extensions')){
        Click-Control 'Save changes' 'Button'
        $null=Find-Control 'Configuration saved'
    }
    Click-Control 'Quit' 'Button'
    if([NativeEditor]::ExitCode($heldProcess,12000) -ne 0){throw "The editor did not quit after $phase"}
    @{editorPid=$proc.Id;watcherPid=$watch[0].ProcessId;normalQuit=$true;fields=$fields} | ConvertTo-Json -Compress
} finally {
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    $identity.Dispose()
}

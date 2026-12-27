$gui=$env:IFW_EDITOR_EXE
$phase=$env:IFW_ALBUM_PHASE
$case=$env:IFW_ALBUM_CASE
Add-Type -AssemblyName System.Windows.Forms
function Edit-Value([string]$name,[string]$value){
    Click-Control $name 'Edit'
    $field=Find-Control $name 'Edit'
    if(-not $field.Current.HasKeyboardFocus){throw "Missing keyboard focus for $name"}
    if($value.Length -gt 0){
        [Windows.Forms.Clipboard]::SetText($value)
        [NativeEditor]::Paste($proc.Id)
    }else{
        [NativeEditor]::Replace($proc.Id,'')
    }
}
function Expect-Value([string]$name,[string]$wanted){
    $end=(Get-Date).AddSeconds(6)
    do{
        $field=Find-Control $name 'Edit'
        $pattern=$field.GetCurrentPattern([Windows.Automation.TextPattern]::Pattern)
        $value=$pattern.DocumentRange.GetText(-1).TrimEnd([char]13,[char]10)
        if($value -ceq $wanted){return $value}
        Start-Sleep -Milliseconds 100
    }while((Get-Date) -lt $end)
    throw "$case $phase expected '$wanted' in $name, got '$value'"
}
function Choose-Mode([string]$label){
    $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $all=$root.FindAll([Windows.Automation.TreeScope]::Descendants,[Windows.Automation.Condition]::TrueCondition)
    $combo=@($all | Where-Object {-not $_.Current.IsOffscreen -and $_.Current.ControlType -eq [Windows.Automation.ControlType]::ComboBox})
    if($combo.Count -ne 1){throw "Expected one folder mode combo box; found $($combo.Count)"}
    $box=$combo[0].Current.BoundingRectangle
    [NativeEditor]::Click($proc.Id,[int]($box.Left+$box.Width/2),[int]($box.Top+$box.Height/2))
    Click-Label $proc @($label)
}
try{
    $r=@{editorPid=$proc.Id}
    if($phase -ceq 'edit'){
        Click-Control 'Add watched folder' 'Button'
        Edit-Value 'Local folder' $env:IFW_CAMERA_PATH
        $null=Expect-Value 'Local folder' $env:IFW_CAMERA_PATH
        # End the first path edit before changing the selected folder again.
        Click-Control 'Immich album' 'Edit'
        $r.initial=Expect-Value 'Immich album' $env:IFW_ALBUM_SUGGESTION
        if($case -in @('custom','cleared')){
            $text=if($case -ceq 'custom'){$env:IFW_ALBUM_CUSTOM}else{''}
            Edit-Value 'Immich album' $text
            $r.explicit=Expect-Value 'Immich album' $text
        }
        if($case -ceq 'sync'){
            Choose-Mode 'Bidirectional sync'
            $r.afterSync=Expect-Value 'Immich album' ''
            Choose-Mode 'Upload new files'
        }
        Edit-Value 'Local folder' $env:IFW_ALBUM_FOLDER
        $null=Expect-Value 'Local folder' $env:IFW_ALBUM_FOLDER
        $r.afterChangingPath=Expect-Value 'Immich album' $env:IFW_ALBUM_EXPECT
        Click-Control 'Save changes' 'Button'
        $null=Find-Control 'Configuration saved'
    }else{
        $null=Find-Control 'Stop watching' 'Button'
        $count=if($phase -ceq 'after-upload'){1}else{0}
        $summary=(Wait-Label $proc @("$count unchanged")).Current.Name
        if(-not $summary.Contains('0 uploaded')){throw 'Unexpected upload in the restart scan'}
        $r.initialScan=$summary
        $watch=@(Watcher $proc)
        if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){throw 'Missing the private watcher'}
        $r.watcherPid=$watch[0].ProcessId
        Click-Control 'Folders'
        Click-Control $env:IFW_ALBUM_FOLDER
        $r.saved=Expect-Value 'Immich album' $env:IFW_ALBUM_EXPECT
        Click-Control 'Overview'
        if($phase -ceq 'after-upload'){
            $r.clock=(Wait-Label $proc @($env:IFW_ALBUM_CLOCK)).Current.Name
        }else{
            $f=[IO.File]::Open($env:IFW_ALBUM_FILE,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
            try{$b=[Text.Encoding]::ASCII.GetBytes($env:IFW_ALBUM_BYTES);$f.Write($b,0,$b.Length);$f.Flush($true)}finally{$f.Dispose()}
            $r.finish=(Wait-Label $proc @('1 uploaded')).Current.Name
        }
    }
    Click-Control 'Quit' 'Button'
    $r.exit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($r.exit -ne 0){throw "Failed to quit $phase editor"}
    $r|ConvertTo-Json -Compress
}finally{
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    $identity.Dispose()
}

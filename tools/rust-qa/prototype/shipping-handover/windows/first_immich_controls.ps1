# The fresh desktop keeps its system language and initializes its own profile.
$phase=$env:IFW_TRIAL_PHASE
$gui=$env:IFW_EDITOR_EXE
$mode="Immich first launch ($phase)"
$folder=Split-Path $env:IFW_TRIAL_PHOTO -Parent
$actions=[Collections.Generic.List[object]]::new()
$labels=@{
    add=@('Add watched folder','Überwachten Ordner hinzufügen')
    path=@('Local folder','Lokaler Ordner')
    album=@('Immich album','Immich-Album')
    connection=@('Connection','Verbindung')
    url=@('Immich API URL','Immich-API-Adresse')
    key=@('API key','API-Schlüssel')
    show=@('Show API key','API-Schlüssel anzeigen')
    http=@('Allow an unencrypted HTTP connection','Unverschlüsselte HTTP-Verbindung erlauben')
    apply=@('Save and apply','Speichern und übernehmen')
    applied=@('Connection verified and configuration applied','Verbindung geprüft und Konfiguration übernommen')
    overview=@('Overview','Übersicht')
    start=@('Start watching','Überwachung starten')
    stop=@('Stop watching','Überwachung stoppen')
    quit=@('Quit','Beenden')
}
function Get-Control([string]$key,[string]$kind,[int]$seconds=24){
    $end=(Get-Date).AddSeconds($seconds)
    do{
        $proc.Refresh()
        if($proc.HasExited){throw "Editor closed before $key in $mode"}
        if($proc.MainWindowHandle -ne 0){
            $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
            foreach($name in $labels[$key]){
                $test=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$name)
                foreach($node in $root.FindAll([Windows.Automation.TreeScope]::Descendants,$test)){
                    try{
                        $v=$node.Current
                        if($v.ProcessId -eq $proc.Id -and -not $v.IsOffscreen -and $v.IsEnabled -and
                            $v.ControlType.ProgrammaticName -eq "ControlType.$kind"){return $node}
                    }catch [Windows.Automation.ElementNotAvailableException]{continue}
                }
            }
        }
        Start-Sleep -Milliseconds 120
    }until((Get-Date) -ge $end)
    throw "Missing $key $kind in $mode"
}
function Use-Control([string]$key,[string]$kind='Button'){
    $node=Get-Control $key $kind
    $label=$node.Current.Name
    $pattern=$null
    if($node.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$pattern)){
        if($pattern.Current.ToggleState -ne [Windows.Automation.ToggleState]::On){$pattern.Toggle()}
        $method='UIA Toggle'
    }elseif($node.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$pattern)){
        $pattern.Invoke()
        $method='UIA Invoke'
    }else{throw "Missing supported action for $key in $mode"}
    $actions.Add(@{label=$label;method=$method})
}
function Field-Shows($node,[string]$text){
    $p=$null
    if($node.TryGetCurrentPattern([Windows.Automation.ValuePattern]::Pattern,[ref]$p) -and $p.Current.Value -ceq $text){return $true}
    if($node.TryGetCurrentPattern([Windows.Automation.TextPattern]::Pattern,[ref]$p)){
        return $p.DocumentRange.GetText(-1).TrimEnd([char]13,[char]10) -ceq $text
    }
    return $false
}
function Set-Field([string]$key,[string]$text){
    $node=Get-Control $key 'Edit'
    $label=$node.Current.Name
    $protected=$node.Current.IsPassword
    if(($key -eq 'key') -ne $protected){throw "Unexpected password-field state for $key"}
    $p=$null
    if($node.TryGetCurrentPattern([Windows.Automation.ValuePattern]::Pattern,[ref]$p) -and -not $p.Current.IsReadOnly){
        try{
            $p.SetValue($text)
            $until=(Get-Date).AddSeconds(2)
            do{
                if($protected){$null=Get-Control 'show' 'CheckBox' 2}
                if($protected -or (Field-Shows (Get-Control $key 'Edit') $text)){
                    $actions.Add(@{label=$label;method='UIA SetValue'})
                    return
                }
                Start-Sleep -Milliseconds 100
            }until((Get-Date) -ge $until)
        }catch {
            # Some UIA providers reject SetValue on a masked or newly focused edit.
            if($proc.HasExited){throw}
        }
    }
    $shell=New-Object -ComObject WScript.Shell
    $until=(Get-Date).AddSeconds(10)
    do{
        $null=$shell.AppActivate($proc.Id)
        $field=Get-Control $key 'Edit'
        try{$field.SetFocus()}catch [System.InvalidOperationException]{}
        if($field.Current.HasKeyboardFocus -and [NativeEditor]::Active($proc.Id)){break}
        Start-Sleep -Milliseconds 120
    }until((Get-Date) -ge $until)
    if(-not $field.Current.HasKeyboardFocus -or -not [NativeEditor]::Active($proc.Id)){throw "No focused $key field for keyboard input"}
    if($protected -or $text -ceq ''){
        [NativeEditor]::Replace($proc.Id,$text)
        if($protected){$null=Get-Control 'show' 'CheckBox'}
        $actions.Add(@{label=$label;method='Focused desktop input'})
        return
    }
    Add-Type -AssemblyName System.Windows.Forms
    [Windows.Forms.Clipboard]::SetText($text)
    try{
        [NativeEditor]::Paste($proc.Id)
        $until=(Get-Date).AddSeconds(4)
        do{
            if(Field-Shows (Get-Control $key 'Edit') $text){break}
            Start-Sleep -Milliseconds 100
        }until((Get-Date) -ge $until)
        if(-not (Field-Shows (Get-Control $key 'Edit') $text)){throw "The $key editor did not retain the entered value"}
    }finally{[Windows.Forms.Clipboard]::Clear()}
    $actions.Add(@{label=$label;method='Focused desktop input'})
}
if($env:IFW_FIRST_FUNCTIONS_ONLY -eq '1'){return}
$watcher=$null
$tlsRejection=$null
try{
    $null=Wait-Label $proc $labels.overview -Exact
    $window=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $pattern=$null
    if($window.TryGetCurrentPattern([Windows.Automation.WindowPattern]::Pattern,[ref]$pattern) -and $pattern.Current.CanMaximize){
        $pattern.SetWindowVisualState([Windows.Automation.WindowVisualState]::Maximized)
    }
    $null=(New-Object -ComObject WScript.Shell).AppActivate($proc.Id)
    if($phase -eq 'upload'){
        Use-Control 'add'
        Set-Field 'path' $folder
        $until=(Get-Date).AddSeconds(6)
        do{
            if(Field-Shows (Get-Control 'album' 'Edit') 'Windows Camera'){break}
            Start-Sleep -Milliseconds 140
        }until((Get-Date) -ge $until)
        if(-not (Field-Shows (Get-Control 'album' 'Edit') 'Windows Camera')){throw 'The suggested album did not match the first folder'}
        Use-Control 'connection'
        Set-Field 'url' $env:IFW_TRIAL_URL
        Set-Field 'key' $env:IFW_TRIAL_KEY
        if($env:IFW_HTTPS_TRIAL -eq '1'){$tlsRejection=Test-UntrustedApply}else{Use-Control 'http' 'CheckBox'}
        Use-Control 'apply'
        $applied=Wait-LabelText $proc $labels.applied
        if($env:IFW_HTTPS_TRIAL -eq '1'){Confirm-HttpOff}
        Use-Control 'overview'
        $start=Wait-Label $proc ($labels.start+$labels.stop) -Exact
        if($labels.start -ccontains $start.Current.Name){Use-Control 'start'}
    }elseif($phase -eq 'mirror'){
        $scope=Select-ExchangeMirror
    }elseif($env:IFW_HTTPS_TRIAL -eq '1'){
        Use-Control 'connection'
        Confirm-HttpOff
        if(-not (Field-Shows (Get-Control 'url' 'Edit') $env:IFW_TRIAL_URL)){throw 'Restart lost the trusted HTTPS URL'}
        Use-Control 'overview'
    }
    $null=Get-Control 'stop' 'Button'
    if($phase -eq 'upload'){
        $baseline=Wait-Scan $proc @{uploaded=0;downloaded=0;unchanged=0;pending=0;failed=0}
        [IO.File]::Copy($env:IFW_TRIAL_SAMPLE,$env:IFW_TRIAL_PHOTO,$false)
        $scan=Wait-Scan $proc @{uploaded=1;downloaded=0;unchanged=0;pending=0;failed=0}
    }elseif($phase -eq 'mirror'){
        $incoming=Receive-ExchangePhoto
        [IO.File]::Copy($env:IFW_TRIAL_LOCAL,(Join-Path $folder 'local-mirror.png'),$false)
        $scan=Wait-Scan $proc @{uploaded=1;downloaded=0;pending=0;failed=0}
    }elseif($phase -eq 'mirror-restart'){
        $scan=Wait-Scan $proc @{uploaded=0;downloaded=0;unchanged=3;pending=0;failed=0}
        Open-ExchangeFolder
        $reopenedHint=Read-ExchangeScope 'named'
    }else{
        $scan=Wait-Scan $proc @{uploaded=0;downloaded=0;unchanged=1;pending=0;failed=0}
    }
    $children=@(Watcher $proc)
    if($children.Count -ne 1 -or -not $children[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){throw 'Missing the private watcher'}
    $watcher=Get-Process -Id $children[0].ProcessId -ErrorAction Stop
    $null=$watcher.Handle
    Use-Control 'quit'
    $exit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($exit -ne 0 -or -not $watcher.WaitForExit(12000)){throw "Editor or worker did not quit normally in $mode"}
    $result=@{editorPid=$proc.Id;workerPid=$watcher.Id;exit=$exit;overview=$scan.visible;scanHeading=$scan.heading;actions=$actions.ToArray();
      uiCulture=[Globalization.CultureInfo]::CurrentUICulture.Name}
    if($phase -eq 'mirror'){$result.scope=$scope;$result.downloadOverview=$incoming.visible}
    if($phase -eq 'mirror-restart'){$result.reopenedHint=$reopenedHint}
    if($env:IFW_HTTPS_TRIAL -eq '1'){
        $result.httpOff=$true
        if($phase -eq 'upload'){$result.tlsRejection=$tlsRejection;$result.applied=$applied}
    }
    $result | ConvertTo-Json -Depth 4 -Compress
}finally{
    if($watcher){$watcher.Dispose()}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    $identity.Dispose()
}

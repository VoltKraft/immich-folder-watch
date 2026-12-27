$gui=$env:IFW_EDITOR_EXE
$phase=$env:IFW_TRIAL_PHASE
$folder=Split-Path $env:IFW_TRIAL_PHOTO -Parent
$mode=$phase
Add-Type -AssemblyName System.Windows.Forms
function Edit-Field([string]$name,[string]$value){
    Click-Control $name 'Edit'
    [Windows.Forms.Clipboard]::SetText($value)
    [NativeEditor]::Paste($proc.Id)
}
function Assert-Scope([string]$hint){
    $null=Wait-Label $proc @($hint) -Exact
    $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $condition=[Windows.Automation.PropertyCondition]::new(
        [Windows.Automation.AutomationElement]::NameProperty,'Include subfolders')
    $controls=@($root.FindAll([Windows.Automation.TreeScope]::Descendants,$condition) | Where-Object {-not $_.Current.IsOffscreen})
    if($controls.Count){throw 'The mirror still shows Include subfolders'}
    return $hint
}
function Select-Bidirectional{
    $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $condition=[Windows.Automation.PropertyCondition]::new(
        [Windows.Automation.AutomationElement]::ControlTypeProperty,[Windows.Automation.ControlType]::ComboBox)
    $combo=@($root.FindAll([Windows.Automation.TreeScope]::Descendants,$condition) | Where-Object {-not $_.Current.IsOffscreen})
    if($combo.Count -ne 1){throw 'Expected one source mode control'}
    $box=$combo[0].Current.BoundingRectangle
    [NativeEditor]::Click($proc.Id,[int]($box.Left+$box.Width/2),[int]($box.Top+$box.Height/2))
    Click-Label $proc @('Bidirectional sync')
}
try{
    if($phase -in @('mirror','filename')){
        $null=Find-Control 'Stop watching' 'Button'
        Click-Control 'Folders'
        Click-Control $folder
        Select-Bidirectional
        $scope=@{}
        if($env:IFW_TRIAL_SCOPE -ceq 'hints'){
            Click-Control 'Immich album' 'Edit'
            [NativeEditor]::Replace($proc.Id,'')
            Click-Control 'Local folder' 'Edit'
            $scope.withoutAlbum=Assert-Scope 'Immich albums sync to subfolders. Unassigned files sync in the selected folder.'
        }
        Edit-Field 'Immich album' 'Windows Camera'
        if($env:IFW_TRIAL_SCOPE -ceq 'hints'){
            $scope.namedAlbum=Assert-Scope 'Only files in the selected folder sync with this album.'
        }else{
            $checkbox=Find-Control 'Include subfolders' 'CheckBox'
            $toggle=$checkbox.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern)
            if($toggle.Current.ToggleState -eq 'Off'){Click-Control 'Include subfolders' 'CheckBox'}
            $toggle=(Find-Control 'Include subfolders' 'CheckBox').GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern)
            if($toggle.Current.ToggleState -ne 'On'){throw 'Could not enable the original mirror checkbox'}
            $scope.namedAlbumCheckbox='On'
        }
    }
    if($phase -in @('upload','library')){
        Click-Control 'Add watched folder' 'Button'
        Edit-Field 'Local folder' $folder
        Click-Control 'Immich album' 'Edit'
        if($phase -ceq 'library'){
            Select-Bidirectional
            Click-Control 'Immich album' 'Edit'
            [NativeEditor]::Replace($proc.Id,'')
            Click-Control 'Local folder' 'Edit'
            $initialHint=Assert-Scope 'Immich albums sync to subfolders. Unassigned files sync in the selected folder.'
        }
        Click-Control 'Connection'
        Edit-Field 'Immich API URL' $env:IFW_TRIAL_URL
        Type-Key $env:IFW_TRIAL_KEY
        Click-Control 'Allow an unencrypted HTTP connection'
    }
    if($phase -in @('upload','mirror','library','filename')){
        Click-Control 'Save and apply' 'Button'
        $null=Wait-Label $proc @('Connection verified and configuration applied')
        Click-Control 'Overview'
        $start=Wait-Label $proc @('Start watching','Stop watching') -Exact
        if($start.Current.Name -ceq 'Start watching'){Click-Control 'Start watching' 'Button'}
    }
    $null=Find-Control 'Stop watching' 'Button'
    if($phase -ceq 'upload'){
        $null=Wait-Label $proc @('0 unchanged')
        [IO.File]::Copy($env:IFW_TRIAL_SAMPLE,$env:IFW_TRIAL_PHOTO,$false)
        $line=Wait-Label $proc @('1 uploaded')
    }elseif($phase -ceq 'library'){
        $received=@(Receive-LibraryOriginals $folder $env:IFW_LIBRARY_ALBUM)
        Add-LibraryOriginals $folder $env:IFW_LIBRARY_ALBUM
        $line=Wait-LibraryReconciliation
    }elseif($phase -ceq 'library-restart'){
        $line=Wait-LibraryReconciliation
    }elseif($phase.StartsWith('filename')){
        if($env:IFW_FILENAME_CASE -ceq 'control'){
            $line=Wait-Label $proc @('3 unchanged')
            foreach($expected in @('0 uploaded','0 downloaded','0 pending','0 failed')){
                if(-not $line.Current.Name.Contains($expected)){throw "Unexpected filename inventory: $($line.Current.Name)"}
            }
        }else{
            # Overview shows the current file error while the remaining originals still synchronize.
            $line=Wait-Label $proc @('remote asset has an unsafe filename')
            $filenameError=$line.Current.Name
            $sibling=Join-Path $folder 'regular-sibling.png'
            $end=(Get-Date).AddSeconds(35)
            while(-not [IO.File]::Exists($sibling)){
                if($proc.HasExited -or (Get-Date) -ge $end){throw 'Missing the regular original alongside the filename error'}
                Start-Sleep -Milliseconds 120
            }
        }
    }elseif($phase -ceq 'mirror'){
        $null=Wait-Label $proc @('1 unchanged')
        $nested=[IO.Directory]::CreateDirectory((Join-Path $folder 'Nested'))
        [IO.File]::Copy($env:IFW_TRIAL_NESTED,(Join-Path $nested.FullName 'nested-local.png'),$false)
        $remoteFile=Join-Path $folder 'remote-camera.png'
        if(Test-Path -LiteralPath $remoteFile){throw 'Found a local copy before publishing the host original'}
        $client=[Net.WebClient]::new()
        try {
            $client.Proxy=$null
            $null=$client.UploadData($env:IFW_TRIAL_PUBLISH,'POST',[byte[]]@())
        } finally {$client.Dispose()}
        $incoming=(Wait-Label $proc @('1 downloaded')).Current.Name
        if(-not (Test-Path -LiteralPath $remoteFile)){throw 'Missing the completed desktop download'}
        [IO.File]::Copy($env:IFW_TRIAL_LOCAL,(Join-Path $folder 'local-mirror.png'),$false)
        $line=Wait-Label $proc @('1 uploaded')
    }elseif($phase -ceq 'mirror-restart'){
        $line=Wait-Label $proc @('3 unchanged')
        foreach($expected in @('0 uploaded','0 downloaded','0 pending','0 failed')){
            if(-not $line.Current.Name.Contains($expected)){throw "Unexpected mirror inventory: $($line.Current.Name)"}
        }
    }else{
        $line=Wait-Label $proc @('1 unchanged')
        if(-not $line.Current.Name.Contains('0 uploaded')){throw 'The reopened desktop uploaded the original again'}
    }
    $text=$line.Current.Name
    $watch=@(Watcher $proc)
    if($watch.Count -ne 1 -or -not $watch[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){throw 'Missing the private watcher'}
    $watchId=$watch[0].ProcessId
    if($phase -ceq 'mirror-restart' -and $env:IFW_TRIAL_SCOPE -ceq 'hints'){
        Click-Control 'Folders'
        Click-Control $folder
        $reopenedHint=Assert-Scope 'Only files in the selected folder sync with this album.'
    }elseif($phase -ceq 'library-restart'){
        Click-Control 'Folders'
        Click-Control $folder
        $reopenedHint=Assert-Scope 'Immich albums sync to subfolders. Unassigned files sync in the selected folder.'
    }
    Click-Control 'Quit' 'Button'
    $exit=[NativeEditor]::ExitCode($heldProcess,12000)
    if($exit -ne 0){throw "Desktop failed to quit in $phase"}
    $result=@{editorPid=$proc.Id;workerPid=$watchId;overview=$text;exit=$exit}
    if($phase -ceq 'mirror'){$result.downloadOverview=$incoming;$result.scope=$scope}
    if($phase -ceq 'library'){$result.receivedHashes=$received;$result.initialScope=$initialHint}
    if($filenameError){$result.filenameError=$filenameError}
    if($reopenedHint){$result.reopenedScope=$reopenedHint}
    $result | ConvertTo-Json -Compress
}finally{
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    $identity.Dispose()
}

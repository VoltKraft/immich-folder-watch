# Loaded only for the fresh paired-desktops trial, alongside the first-launch controls.
function Open-ExchangeFolder {
    $null=Get-Control 'stop' 'Button'
    $labels.folders=@('Folders','Ordner')
    Use-Control 'folders'
    Click-Label $proc @($folder)
    if(-not (Field-Shows (Get-Control 'path' 'Edit') $folder) -or
       -not (Field-Shows (Get-Control 'album' 'Edit') 'Windows Camera')){
        throw 'Expected the original Windows Camera source'
    }
}

function Read-ExchangeScope([string]$scope) {
    $hints=@{
        named=@('Only files in the selected folder sync with this album.',
                'Nur Dateien direkt im ausgewählten Ordner werden mit diesem Album synchronisiert.')
        library=@('Immich albums sync to subfolders. Unassigned files sync in the selected folder.',
                  'Immich-Alben werden mit Unterordnern synchronisiert. Dateien ohne Album werden mit dem ausgewählten Ordner synchronisiert.')
    }
    $text=Wait-LabelText $proc $hints[$scope] -Exact
    $root=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    foreach($name in @('Include subfolders','Unterordner einbeziehen')){
        $condition=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$name)
        foreach($node in $root.FindAll([Windows.Automation.TreeScope]::Descendants,$condition)){
            if(-not $node.Current.IsOffscreen){throw 'Unexpected subfolder option in the mirror'}
        }
    }
    return $text
}

function Select-ExchangeMirror {
    Open-ExchangeFolder
    $window=[Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    $query=[Windows.Automation.PropertyCondition]::new(
        [Windows.Automation.AutomationElement]::ControlTypeProperty,[Windows.Automation.ControlType]::ComboBox)
    $combo=@($window.FindAll([Windows.Automation.TreeScope]::Descendants,$query) |
        Where-Object {$_.Current.IsEnabled -and -not $_.Current.IsOffscreen})
    if($combo.Count -ne 1){throw 'Expected one source mode control'}
    $expand=$null
    if($combo[0].TryGetCurrentPattern([Windows.Automation.ExpandCollapsePattern]::Pattern,[ref]$expand)){
        $expand.Expand()
    }else{
        $rect=$combo[0].Current.BoundingRectangle
        [NativeEditor]::Click($proc.Id,[int]($rect.Left+$rect.Width/2),[int]($rect.Top+$rect.Height/2))
    }
    Click-Label $proc @('Bidirectional sync','In beide Richtungen synchronisieren')
    Set-Field 'album' ''
    $scope=@{}
    $scope.withoutAlbum=Read-ExchangeScope 'library'
    Set-Field 'album' 'Windows Camera'
    $scope.namedAlbum=Read-ExchangeScope 'named'
    Use-Control 'connection'
    Use-Control 'apply'
    $null=Wait-Label $proc $labels.applied -Exact
    Use-Control 'overview'
    return $scope
}

function Receive-ExchangePhoto {
    $null=Wait-Scan $proc @{uploaded=0;downloaded=0;unchanged=1;pending=0;failed=0}
    $nested=[IO.Directory]::CreateDirectory((Join-Path $folder 'Nested'))
    [IO.File]::Copy($env:IFW_TRIAL_NESTED,(Join-Path $nested.FullName 'nested-local.png'),$false)
    $remote=Join-Path $folder 'remote-camera.png'
    if(Test-Path -LiteralPath $remote){throw 'GNOME original present before the publish request'}
    $client=[Net.WebClient]::new()
    try {
        $client.Proxy=$null
        $null=$client.UploadData($env:IFW_TRIAL_PUBLISH,'POST',[byte[]]@())
    } finally {$client.Dispose()}
    $scan=Wait-Scan $proc @{uploaded=0;downloaded=1;pending=0;failed=0}
    if(-not [IO.File]::Exists($remote)){throw 'Missing the completed desktop download'}
    return $scan
}

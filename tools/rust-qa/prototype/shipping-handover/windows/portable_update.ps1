# The existing GUI observer supplies the foreground process, private profile and both packaged editors.
$entryState=Join-Path $area 'portable-login.json'
$savedLink=Join-Path $area 'donor-shortcut.lnk'
$startup=[Environment]::GetFolderPath('Startup')
$shell=New-Object -ComObject WScript.Shell
function Read-Entry([string]$path){
    $link=$shell.CreateShortcut($path)
    return @{path=$path;target=$link.TargetPath;arguments=$link.Arguments;directory=$link.WorkingDirectory
        description=$link.Description;sha256=(Get-FileHash -LiteralPath $path).Hash}
}
function Wait-ForTarget([string]$path,[string]$target){
    $until=(Get-Date).AddSeconds(18)
    do{
        if([IO.File]::Exists($path)){
            $actual=Read-Entry $path
            if($actual.target -ieq $target -and $actual.directory -ieq (Split-Path $target -Parent)){return $actual}
        }
        Start-Sleep -Milliseconds 150
    }until((Get-Date) -ge $until)
    throw "Shortcut did not move to $target, observed $($actual.target) and $($actual.directory)"
}
function Read-State {return (Get-Content -Raw -LiteralPath $entryState | ConvertFrom-Json)}
function Assert-Neighbour($state){
    if((Get-FileHash -LiteralPath $state.neighbour.path).Hash -cne $state.neighbour.sha256){
        throw 'A different startup entry changed during the portable update.'
    }
    if(@(Get-ChildItem -LiteralPath $startup -Force -Filter '.ifw-login-*').Count){
        throw 'A completed shortcut update left a staging directory in Startup.'
    }
}
function Disabled-LoginControl {
    $until=(Get-Date).AddSeconds(18)
    do{
        $node=Wait-Label $proc $labels.login -Exact
        $toggle=$null
        if($node.Current.IsEnabled -and $node.TryGetCurrentPattern([Windows.Automation.TogglePattern]::Pattern,[ref]$toggle)){
            if($toggle.Current.ToggleState -ne [Windows.Automation.ToggleState]::Off){throw 'Expected login startup to be disabled.'}
            return $toggle
        }
        Start-Sleep -Milliseconds 120
    }until((Get-Date) -ge $until)
    throw 'The login control did not finish loading.'
}
function Startup-Paths {
    Get-ChildItem -LiteralPath $startup -Filter 'Immich Folder Watch Prototype *.lnk' | ForEach-Object FullName | Sort-Object
}
function Move-WhileOpen {
    $existing=@(Startup-Paths)
    $labels.settings=@('Settings','Einstellungen')
    $labels.login=@('Start in background at login','Bei Anmeldung im Hintergrund starten')
    $tab=Wait-Label $proc $labels.settings -Exact
    $tab.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern).Toggle()
    $null=Disabled-LoginControl
    $opened=Start-Process -FilePath $env:IFW_UPDATE_EDITOR -PassThru
    try {
        $null=$opened.Handle
        if(-not $opened.WaitForExit(20000) -or $opened.ExitCode -ne 0){throw 'Foreground update activation failed with login disabled.'}
        $tab=Wait-Label $proc $labels.settings -Exact
        $settings=$tab.GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern)
        if($settings.Current.ToggleState -ne [Windows.Automation.ToggleState]::On){$settings.Toggle()}
        $toggle=Disabled-LoginControl
        $after=@(Startup-Paths)
        $watchers=@(Watcher $proc)
        if(($existing -join [char]10) -cne ($after -join [char]10) -or $watchers.Count -ne 1 -or $watchers[0].ProcessId -ne $child.Id){
            throw 'The foreground update changed disabled login startup or the original watcher.'
        }
        $disabled=@{before=$existing;after=$after;setting=[string]$toggle.Current.ToggleState;originalEditor=$proc.Id;
            worker=$watchers[0].ProcessId;activation=$opened.Id;update=$env:IFW_UPDATE_EDITOR;exitCode=$opened.ExitCode}
    } catch {
        # The enabled-login trial has its own independent proof even if this UI read failed.
        $disabled=@{error=$_.Exception.Message}
    } finally {$opened.Dispose()}
    (Disabled-LoginControl).Toggle()
    $until=(Get-Date).AddSeconds(12)
    do{
        $links=@(Get-ChildItem -LiteralPath $startup -Filter 'Immich Folder Watch Prototype *.lnk' | Where-Object {$_.FullName -notin $existing})
        if($links.Count -eq 1){break}
        Start-Sleep -Milliseconds 120
    }until((Get-Date) -ge $until)
    if($links.Count -ne 1){throw 'The original editor did not create its own Startup shortcut.'}
    $before=Wait-ForTarget $links[0].FullName $gui
    if($before.arguments -cne ('--autostart --profile "'+$env:IFW_EDITOR_PROFILE+'"') -or
       $before.description -cne 'Immich Folder Watch Rust prototype autostart'){throw 'Unexpected original shortcut.'}
    [IO.File]::Copy($before.path,$savedLink)
    $neighbour=Join-Path $startup ('Immich Folder Watch Prototype '+[guid]::NewGuid().ToString('N').Substring(0,16)+'.lnk')
    if([IO.File]::Exists($neighbour)){throw 'Neighbour entry already exists.'}
    $other=$shell.CreateShortcut($neighbour)
    $other.TargetPath=Join-Path $env:SystemRoot 'System32\notepad.exe'
    $other.Description='Private portable update control'
    $other.Save()
    $state=@{before=$before;neighbour=(Read-Entry $neighbour);oldPid=$proc.Id}
    [IO.File]::WriteAllText($entryState, ($state | ConvertTo-Json -Depth 4))
    $active=Start-Process -FilePath $env:IFW_UPDATE_EDITOR -PassThru
    try{
        if(-not $active.WaitForExit(20000) -or $active.ExitCode -ne 0){throw 'Opening the updated editor while the old editor was running failed.'}
        $updated=Wait-ForTarget $before.path $env:IFW_UPDATE_EDITOR
        Assert-Neighbour $state
        $w=@(Watcher $proc)
        if($w.Count -ne 1 -or $w[0].ProcessId -ne $child.Id){throw 'Activation replaced the existing watcher.'}
        if($before.arguments -cne $updated.arguments){throw 'The update changed the selected profile.'}
        return @{before=$before;whileOpen=$updated;whileDisabled=$disabled;neighbour=$state.neighbour;activationPid=$active.Id;oldWatcher=$child.Id}
    }finally{$active.Dispose()}
}
function Restore-WithMissingDonor {
    $state=Read-State
    # Retain exactly the original shortcut bytes for the independent missing-directory case.
    [IO.File]::Copy($savedLink,$state.before.path,$true)
    if((Get-FileHash -LiteralPath $state.before.path).Hash -cne $state.before.sha256){throw 'Donor shortcut restoration failed.'}
    [IO.Directory]::Move((Split-Path $gui -Parent),(Join-Path $area 'Retired package'))
    if([IO.File]::Exists($gui)){throw 'The original path still exists.'}
    Assert-Neighbour $state
}
function Read-UpdatedEntry {
    $state=Read-State
    $after=Wait-ForTarget $state.before.path $env:IFW_UPDATE_EDITOR
    Assert-Neighbour $state
    $watch=@(Watcher $proc)
    if($after.arguments -cne $state.before.arguments -or $after.description -cne $state.before.description -or
       [IO.File]::Exists($state.before.target) -or $watch.Count -ne 1 -or $watch[0].ProcessId -ne $child.Id -or
       -not $watch[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){throw 'Unexpected target, profile or watcher after updating.'}
    $image=Get-CimInstance Win32_Process -Filter ('ProcessId='+$proc.Id)
    if($image.ExecutablePath -ine $after.target){throw 'A different portable editor started.'}
    if($phase -ne 'update' -and -not $image.CommandLine.Contains($after.arguments)){throw 'Windows did not pass the shortcut arguments.'}
    return @{after=$after;editor=$image.ExecutablePath;editorCommand=$image.CommandLine;worker=$watch[0].ExecutablePath
        workerCommand=$watch[0].CommandLine;oldPathMissing=$true;neighbour=$state.neighbour;phase=$phase}
}
function Start-LoginEntry {
    $state=Read-State
    $entry=Wait-ForTarget $state.before.path $env:IFW_UPDATE_EDITOR
    if(@(Get-CimInstance Win32_Process -Filter "Name='immich-folder-watch.exe'").Count){throw 'A previous editor remained before login.'}
    $start=[Diagnostics.ProcessStartInfo]::new($entry.path)
    $start.UseShellExecute=$true
    $launched=[Diagnostics.Process]::Start($start)
    $until=(Get-Date).AddSeconds(25)
    do{
        $found=@(Get-CimInstance Win32_Process -Filter "Name='immich-folder-watch.exe'" | Where-Object {
            $_.ExecutablePath -ieq $entry.target -and $_.CommandLine.Contains($entry.arguments)
        })
        if($found.Count -eq 1){
            $app=Get-Process -Id $found[0].ProcessId
            $watch=@(Watcher $app)
            if($watch.Count -eq 1 -and $watch[0].CommandLine.Contains($env:IFW_EDITOR_PROFILE)){break}
        }
        Start-Sleep -Milliseconds 180
    }until((Get-Date) -ge $until)
    if($launched){$launched.Dispose()}
    if($found.Count -ne 1 -or $watch.Count -ne 1){throw 'The actual Windows Startup shortcut did not start its editor and watcher.'}
    $activation=Start-Editor $env:IFW_EDITOR_PROFILE
    try{
        if(-not $activation.WaitForExit(15000) -or $activation.ExitCode -ne 0){throw 'Foreground activation after login failed.'}
    }finally{$activation.Dispose()}
    return $app
}

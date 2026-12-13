# The observer prepends the redacted status writer, NativeEditor and UIA helpers.
function Assert-Reader($process,[int]$session) {
    # NVDA's proxy DLL can outlive the private profile. The fixed program
    # directory is created separately on the same disposable guest disk.
    Set-ReaderStage 'reader-image'
    if ($process.Path -ine 'C:\ifw-ui\nvda-program\portable\nvda.exe' -or $process.HasExited){
        throw 'Unexpected portable reader'
    }
    Set-ReaderStage 'reader-session'
    if ($process.SessionId -ne $session -or $session -le 0){throw 'Wrong reader session'}
}
function Wait-Cue([string]$name) {
    if ($name.EndsWith('.spoken')){Set-ReaderStage 'speech'}
    $end=[DateTime]::UtcNow.AddSeconds(12)
    do {
        if ($app.HasExited -or $reader.HasExited -or [IO.File]::Exists((Join-Path $cues 'abort'))){throw 'Stopped'}
        if ([IO.File]::Exists((Join-Path $cues $name))){return}
        Start-Sleep -Milliseconds 50
    }until([DateTime]::UtcNow -gt $end)
    throw 'Timed out waiting for the speech observer'
}
function Arm-Cue([string]$name) {
    Set-ReaderStage 'cue-ready'
    [IO.File]::WriteAllText((Join-Path $cues ($name+'.ready')),'')
    Wait-Cue ($name+'.go')
    Set-ReaderStage 'input'
}
function Focused([string]$name,[string]$role,[bool]$masked) {
    $end=[DateTime]::UtcNow.AddSeconds(8)
    do {
        if (-not [NativeEditor]::Foreground($app.Id,$hwnd)){throw 'Lost foreground window'}
        try {
            $node=Find-Control $name $role
            if ($node) {
                $s=$node.Current
                if ($s.HasKeyboardFocus -and $s.IsKeyboardFocusable -and $s.ProcessId -eq $app.Id -and
                    $s.Name -ceq $name -and $s.IsPassword -eq $masked){return $node}
            }
        }catch [Windows.Automation.ElementNotAvailableException]{}
        Start-Sleep -Milliseconds 60
    }until([DateTime]::UtcNow -gt $end)
    throw 'Missing focused editor control'
}
function Observe-Focus([string]$action,[string]$name,[string]$role,[bool]$masked) {
    Set-ReaderStage 'focus'
    $s=(Focused $name $role $masked).Current
    return @{name=$s.Name;role=$s.ControlType.ProgrammaticName;pid=$s.ProcessId;
             focused=$s.HasKeyboardFocus;masked=$s.IsPassword;action=$action}
}
function Press([string]$name,[string]$keys) {
    $null=Focused $name 'Edit' ($name -ceq $password)
    if (-not [NativeEditor]::Foreground($app.Id,$hwnd) -or $reader.HasExited -or
        [Windows.Forms.Control]::ModifierKeys -ne [Windows.Forms.Keys]::None){throw 'Not ready for keyboard input'}
    [Windows.Forms.SendKeys]::SendWait($keys)
}
function Providers {
    $field=Focused $password 'Edit' $true
    $result=@{}
    foreach ($kind in @('Value','Text')) {
        $pattern=$null
        $id=if ($kind -eq 'Value'){[Windows.Automation.ValuePattern]::Pattern}else{[Windows.Automation.TextPattern]::Pattern}
        if (-not $field.TryGetCurrentPattern($id,[ref]$pattern)){
            $result[$kind]='unavailable'
            continue
        }
        try {
            $value=if ($kind -eq 'Value'){$pattern.Current.Value}else{$pattern.DocumentRange.GetText(8)}
        }catch [InvalidOperationException]{
            $result[$kind]='refused'
            continue
        }
        if ($value -and $value -cne ([string][char]0x2022 * 3)){throw 'Unexpected protected provider output'}
        $result[$kind]=if ($value){'three-masks'}else{'empty'}
    }
    return $result
}
function Invoke-Button([string]$name) {
    $button=Wait-Label $app @($name) -Exact
    $button.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern).Invoke()
}
$app=$null
$reader=$null
try {
    Set-ReaderStage 'identity'
    [Console]::OutputEncoding=[Text.UTF8Encoding]::new($false)
    Add-Type -AssemblyName System.Windows.Forms
    $mode='private NVDA'
    $gui=$env:IFW_EDITOR_EXE
    $language=$env:IFW_READER_LANGUAGE
    $profile=Join-Path $cues 'profile'
    if ($env:USERNAME -ine 'ifw-ui' -or $env:COMPUTERNAME -ine 'IFW-DESKTOP-QA' -or
        $gui -ine 'C:\ifw-ui\app\immich-folder-watch.exe'){throw 'Wrong guest or editor'}
    $reader=Get-Process -Id ([int]$env:IFW_READER_PID)
    $session=(Get-Process -Id $PID).SessionId
    Assert-Reader $reader $session
    Set-ReaderStage 'language'
    if ($language -ceq 'de'){
        $page='Verbindung';$address='Immich-API-Adresse';$password='API-Schlüssel'
        $show='API-Schlüssel anzeigen';$quit='Beenden';$discard='Verwerfen und beenden'
    }elseif ($language -ceq 'en'){
        $page='Connection';$address='Immich API URL';$password='API key'
        $show='Show API key';$quit='Quit';$discard='Discard and quit'
    }else{throw 'Wrong editor language'}
    Set-ReaderStage 'editor-start'
    $app=Start-Editor $profile
    $null=$app.Handle
    Set-ReaderStage 'editor-window'
    $null=Wait-Label $app @($page) -Exact
    if ($app.SessionId -ne $session -or $app.Path -ine $gui){throw 'Unexpected product image'}
    $hwnd=$app.MainWindowHandle
    Set-ReaderStage 'foreground'
    $shell=New-Object -ComObject WScript.Shell
    $end=[DateTime]::UtcNow.AddSeconds(6)
    while (-not [NativeEditor]::Foreground($app.Id,$hwnd)){
        if ($app.HasExited -or $reader.HasExited -or [DateTime]::UtcNow -gt $end){throw 'No initial foreground editor'}
        $null=$shell.AppActivate($app.Id)
        Start-Sleep -Milliseconds 150
    }
    Set-ReaderStage 'select-page'
    Use-SettingsControl (Scroll-To $page 'Button') 'Select'
    $null=Scroll-To $address 'Edit'
    # Even if the page selected the first editor, require fresh focus speech.
    Set-ReaderStage 'page-focus'
    (Scroll-To $page 'Button').SetFocus()
    $null=Focused $page 'Button' $false
    $focus=@()
    Arm-Cue 'address'
    (Scroll-To $address 'Edit').SetFocus()
    $focus+=Observe-Focus 'Focus' $address 'Edit' $false
    Wait-Cue 'address.spoken'
    Arm-Cue 'password'
    Press $address '{TAB}'
    $focus+=Observe-Focus 'Tab' $password 'Edit' $true
    Wait-Cue 'password.spoken'
    $count=0
    foreach ($letter in @('x','y','z')){
        $count++
        Arm-Cue "mask-$count"
        Press $password $letter
        Wait-Cue "mask-$count.spoken"
    }
    Set-ReaderStage 'providers'
    $checks=Providers
    Arm-Cue 'reveal'
    Press $password '{TAB}'
    $focus+=Observe-Focus 'Tab' $show 'CheckBox' $false
    Wait-Cue 'reveal.spoken'
    Set-ReaderStage 'toggle'
    $toggle=(Focused $show 'CheckBox' $false).GetCurrentPattern([Windows.Automation.TogglePattern]::Pattern)
    if ($toggle.Current.ToggleState -ne [Windows.Automation.ToggleState]::Off){throw 'Replacement was revealed'}
    if (-not (Scroll-To $password 'Edit').Current.IsPassword){throw 'Password protection lost on Tab'}
    Set-ReaderStage 'quit'
    Invoke-Button $quit
    Set-ReaderStage 'discard'
    Invoke-Button $discard
    Set-ReaderStage 'exit'
    if (-not $app.WaitForExit(15000) -or $app.ExitCode -ne 0){throw 'Dirty editor did not Quit normally'}
    @{language=$language;session=$session;readerPid=$reader.Id;editorPid=$app.Id;focus=$focus;
      providers=$checks;revealChecked=$false;quitExit=$app.ExitCode} | ConvertTo-Json -Depth 5 -Compress
}catch{
    Save-ReaderFault $_
    throw
}finally{
    if ($app){
        if (-not $app.HasExited){$app.Kill();$app.WaitForExit()}
        $app.Dispose()
    }
    if ($reader){$reader.Dispose()}
}

Add-Type -AssemblyName System.Windows.Forms
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class KeyTestWindow {
    [DllImport("user32")] public static extern bool IsWindowVisible(IntPtr hwnd);
    [DllImport("user32")] public static extern bool IsIconic(IntPtr hwnd);
}
"@
$gui=$env:IFW_TEST_GUI
$mode=$env:IFW_KEY_PHASE
$app=Get-Process -Id ([int]$env:IFW_TEST_PID)
$rootPath=[IO.Path]::GetDirectoryName($gui)
if($env:COMPUTERNAME -ine 'ifw-qa25' -or $env:USERNAME -ine 'ifw-test' -or
   $app.Path -ine $gui -or -not $rootPath.StartsWith($env:TEMP+'\',[StringComparison]::OrdinalIgnoreCase) -or
   $env:IFW_TEST_PROFILE -ine (Join-Path $rootPath 'profile')){throw 'Requires the isolated test editor'}
$toggle=if ($env:IFW_KEY_CASE -eq 'control'){'Show entered API key'}else{'Show API key'}
$connectionLabel='Connection'
$keyLabel='API key'
$savedLabel='Saved API key'
$copyLabel='Copy saved API key'
$quitLabel='Quit'
if($mode -eq 'imported'){
    $connectionLabel=(Wait-Label $app @('Connection','Verbindung') -Exact).Current.Name
    if($connectionLabel -eq 'Verbindung'){
        $keyLabel='API-Schl'+[char]0xfc+'ssel'
        $toggle=$keyLabel+' anzeigen'
        $savedLabel='Gespeicherter '+$keyLabel
        $copyLabel='Gespeicherten '+$keyLabel+' kopieren'
        $quitLabel='Beenden'
    }
}
$report=@{}
function Find-Visible([string]$name,[string]$kind=''){
    $app.Refresh()
    if($app.MainWindowHandle -eq 0){return}
    $r=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
    $q=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$name)
    foreach($n in $r.FindAll([Windows.Automation.TreeScope]::Descendants,$q)){
        try {
            $s=$n.Current
            if($s.ProcessId -eq $app.Id -and -not $s.IsOffscreen -and
               (-not $kind -or $s.ControlType.ProgrammaticName -eq "ControlType.$kind")){return $n}
        }catch [Windows.Automation.ElementNotAvailableException]{}
    }
}
function Require-Field([bool]$masked){
    $end=(Get-Date).AddSeconds(10)
    do{
        $field=Find-Visible $keyLabel 'Edit'
        if($null -ne $field -and $field.Current.IsPassword -eq $masked){return $field}
        Start-Sleep -Milliseconds 100
    }until((Get-Date) -ge $end)
    throw 'The test field had the wrong password state'
}
function Require-NoCopy {
    $end=(Get-Date).AddSeconds(8)
    while(Find-Visible $copyLabel){
        if((Get-Date) -ge $end){throw 'Stored-key copy remained available'}
        Start-Sleep -Milliseconds 100
    }
}
function Check-VisibleEdit([string]$expected){
    $field=Require-Field $false
    $v=$null
    if($field.TryGetCurrentPattern([Windows.Automation.ValuePattern]::Pattern,[ref]$v)){
        $matches=($v.Current.Value -ceq $expected)
    }else{
        $text=$field.GetCurrentPattern([Windows.Automation.TextPattern]::Pattern)
        $matches=($text.DocumentRange.GetText(-1) -ceq $expected)
    }
    if(-not $matches){throw 'The revealed edit did not match the test draft'}
}
function Enter-Draft {
    $field=Require-Field $true
    $box=$field.Current.BoundingRectangle
    [NativeEditor]::Click($app.Id,[int]($box.Left+$box.Width/2),[int]($box.Top+$box.Height/2))
    $field.SetFocus()
    Start-Sleep -Milliseconds 160
    if(-not $field.Current.HasKeyboardFocus){throw 'Expected the test key edit to own focus'}
    [NativeEditor]::Replace($app.Id,$env:IFW_DRAFT_TEST_KEY)
    $null=Wait-Label $app @('Unsaved changes') -Exact
}
function Has-ExpectedSavedText {
    if(Find-Visible $env:IFW_EXPECTED_TEST_KEY){return $true}
    $r=[Windows.Automation.AutomationElement]::FromHandle($app.MainWindowHandle)
    $q=[Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,$savedLabel)
    foreach($n in $r.FindAll([Windows.Automation.TreeScope]::Descendants,$q)){
        if($n.Current.ProcessId -ne $app.Id -or $n.Current.IsOffscreen -or $n.Current.IsPassword){continue}
        $pattern=$null
        if($n.TryGetCurrentPattern([Windows.Automation.ValuePattern]::Pattern,[ref]$pattern) -and
           $pattern.Current.Value -ceq $env:IFW_EXPECTED_TEST_KEY){return $true}
        if($n.TryGetCurrentPattern([Windows.Automation.TextPattern]::Pattern,[ref]$pattern) -and
           $pattern.DocumentRange.GetText(-1).TrimEnd([char[]]"`r`n") -ceq $env:IFW_EXPECTED_TEST_KEY){return $true}
    }
    return $false
}
function Require-SavedCopy {
    $null=Wait-Label $app @($savedLabel) -Exact
    $null=Require-Field $true
    if(-not (Has-ExpectedSavedText)){throw 'The visible saved text did not match the test value'}
    if([Windows.Forms.Clipboard]::GetText() -cne 'local visibility test'){throw 'Reveal changed the private clipboard'}
    Click-Label $app @($copyLabel)
    $end=(Get-Date).AddSeconds(6)
    try{
        while([Windows.Forms.Clipboard]::GetText() -cne $env:IFW_EXPECTED_TEST_KEY){
            if((Get-Date) -ge $end){throw 'The explicit copy did not match this generated test key'}
            Start-Sleep -Milliseconds 100
        }
    }finally{[Windows.Forms.Clipboard]::Clear()}
}
function Toggle {Click-Label $app @($toggle)}
function Protected {
    $null=Wait-Label $app @($toggle) -Exact
    $null=Require-Field $true
    Require-NoCopy
    if($env:IFW_EXPECTED_TEST_KEY -and (Has-ExpectedSavedText)){throw 'The masked view still exposed the saved text'}
}
function Reveal {
    [Windows.Forms.Clipboard]::SetText('local visibility test')
    Toggle
    Require-SavedCopy
}
function Open-Connection {
    Click-Label $app @($connectionLabel)
    Protected
}
function Exit-Editor([bool]$discard){
    $held=$app.Handle
    Click-Label $app @($quitLabel)
    if($discard){Click-Label $app @('Discard and quit')}
    if([NativeEditor]::ExitCode($held,12000) -ne 0){throw 'Expected normal editor Quit'}
}
function Hidden-Activation {
    $handle=$app.MainWindowHandle
    $null=$app.Handle
    if(-not $app.CloseMainWindow()){throw 'Could not close the editor window'}
    $end=(Get-Date).AddSeconds(10)
    while([KeyTestWindow]::IsWindowVisible($handle) -and -not [KeyTestWindow]::IsIconic($handle)){
        if((Get-Date) -ge $end){throw 'The editor still presented its window after Close'}
        Start-Sleep -Milliseconds 120
    }
    if($app.HasExited){throw 'Close terminated the test editor unexpectedly'}
    $secondary=Start-Editor $env:IFW_TEST_PROFILE
    try{
        $held=$secondary.Handle
        if([NativeEditor]::ExitCode($held,10000) -ne 0){throw 'Secondary activation failed'}
        $null=Wait-Label $app @($toggle) -Exact
        Protected
    }finally{$secondary.Dispose()}
}
try{
    if($mode -eq 'control'){
        Open-Connection
        Toggle
        Check-VisibleEdit ''
        Require-NoCopy
        Toggle
        Enter-Draft
        Toggle
        Check-VisibleEdit $env:IFW_DRAFT_TEST_KEY
        Toggle
        Protected
        Exit-Editor $true
        $report=@{savedValueUnavailable=$true;enteredDraftRevealed=$true;concealedAgain=$true}
    }elseif($mode -eq 'imported'){
        $null=Wait-Label $app @('Stop watching',([string][char]0xdc+'berwachung stoppen')) -Exact
        $null=Wait-Label $app @('1 unchanged')
        Open-Connection
        Reveal
        Toggle
        Protected
        Exit-Editor $false
        $report=@{shippingOriginalRecognized=$true;importedValueMatched=$true;concealedAgain=$true}
    }elseif($mode -eq 'saved'){
        Open-Connection
        Reveal
        Toggle
        Protected
        $report=@{initiallyProtected=$true;visibleSavedTextMatched=$true;revealPreservedClipboard=$true;explicitCopyMatched=$true;concealedAgain=$true}
    }elseif($mode -eq 'navigation'){
        Reveal
        Click-Label $app @('Overview')
        Open-Connection
        Reveal
        Hidden-Activation
        $report=@{navigationReset=$true;closeAndReopenReset=$true}
    }elseif($mode -eq 'discard'){
        Reveal
        Enter-Draft
        Require-NoCopy
        Protected
        Toggle
        Check-VisibleEdit $env:IFW_DRAFT_TEST_KEY
        Require-NoCopy
        Toggle
        Protected
        Click-Label $app @('Quit')
        Click-Label $app @('Keep editing')
        Toggle
        Check-VisibleEdit $env:IFW_DRAFT_TEST_KEY
        Exit-Editor $true
        $report=@{typingHidSavedValue=$true;typedDraftRevealed=$true;hiddenAgain=$true;keepEditingPreservedDraft=$true;discarded=$true}
    }elseif($mode -eq 'persist'){
        Open-Connection
        Reveal
        Toggle
        Protected
        Enter-Draft
        Click-Label $app @('Save changes')
        $null=Wait-Label $app @('Check saved connection') -Exact
        Exit-Editor $false
        $report=@{discardKeptOriginal=$true;savedReplacement=$true}
    }elseif($mode -eq 'reopened'){
        Open-Connection
        Reveal
        Toggle
        Protected
        $report=@{replacementInitiallyHidden=$true;savedReplacementMatched=$true}
    }elseif($mode -eq 'stale'){
        Toggle
        $null=Wait-Label $app @('Could not show the saved API key. Reload the saved profile and try again.') -Exact
        Require-NoCopy
        Click-Label $app @('Reload saved profile')
        $null=Wait-Label $app @('Check saved connection') -Exact
        Protected
        Reveal
        Toggle
        Protected
        Exit-Editor $false
        $report=@{staleRevisionRefused=$true;explicitReloadMatched=$true;hiddenBeforeQuit=$true}
    }else{throw 'Unknown test phase'}
    $report | ConvertTo-Json -Compress
}finally{
    [Windows.Forms.Clipboard]::Clear()
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
}

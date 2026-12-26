$gui=$env:IFW_EDITOR_EXE
$mode='Windows contrast import prompt'
$proc=Start-Editor ''
$owner=Get-Process -Id $proc.Id
$heldProcess=$owner.Handle
$phase='startup'
function Find-Control([string]$name){return Wait-Label $proc @($name) -Exact}
function Read-QuitTarget {
    $item=(Wait-Label $proc @($env:IFW_IMPORT_QUIT,'Quit') -Exact).Current
    if($item.ProcessId -ne $proc.Id -or $item.IsOffscreen -or -not $item.IsEnabled -or
       $item.ControlType -ne [Windows.Automation.ControlType]::Button -or
       $item.Name -cnotin @($env:IFW_IMPORT_QUIT,'Quit')){throw 'Missing the visible prompt Quit button'}
    $rect=$item.BoundingRectangle
    if($rect.Width -lt 7 -or $rect.Height -lt 6){throw 'Empty prompt Quit bounds'}
    return $rect
}
try {
    $heading=Wait-Label $proc @($env:IFW_IMPORT_HEADING,'Import your .NET profile?') -Exact
    $title=$heading.Current.Name
    $window=$proc.MainWindowHandle
    Activate-Product @($env:IFW_IMPORT_QUIT,'Quit') -window $window
    $workArea=[Windows.Forms.Screen]::FromHandle($window).WorkingArea
    Place-ContrastWindow $window $workArea
    Start-Sleep -Milliseconds 1050
    Assert-ContrastWindow $window before -requireFocus
    $cropDeadline=(Get-Date).AddSeconds(6)
    $control=Measure-Element $title label startup $window
    Assert-ContrastWindow $window after -requireFocus
    Write-Result 'startup' @{pid=$proc.Id;hwnd=$proc.MainWindowHandle.ToInt64();controls=@{label=$control}}
    # Wait for the first layout and pointer hover to settle. Dispatch only once.
    $sent=$false
    for($attempt=1;$attempt -le 8;$attempt++){
        $rect=Read-QuitTarget
        $x=[int]($rect.Left+$rect.Width/2)
        $y=[int]($rect.Top+$rect.Height/2)
        if(-not [NativeEditor]::Aim($proc.Id,$window,$x,$y)){throw 'Prompt Quit is not under the pointer'}
        Start-Sleep -Milliseconds 250
        if(-not $rect.Equals((Read-QuitTarget))){continue}
        $sent=[NativeEditor]::TryClickOrScroll($proc.Id,$window,$x,$y,0)
        if($sent){break}
    }
    if(-not $sent){throw 'No stable foreground Quit button to click'}
    $code=[NativeEditor]::ExitCode($heldProcess,12000)
    if($code -eq 259 -and -not $proc.HasExited){throw "Import prompt still running 12 seconds after one verified Quit click (aim $attempt)"}
    if($code -ne 0){throw "The unmodified import prompt exited $code"}
    @{heading=$title;quitExit=$code;aimAttempts=$attempt;verifiedClicks=1} | ConvertTo-Json -Compress
}finally{
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    $owner.Dispose()
}

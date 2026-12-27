$gui=$env:IFW_EDITOR_EXE
$mode='Windows contrast import prompt'
$proc=Start-Editor ''
$owner=Get-Process -Id $proc.Id
$heldProcess=$owner.Handle
$phase='startup'
try {
    $heading=Wait-ContrastNode @($env:IFW_IMPORT_HEADING,'Import your .NET profile?') Text -discover
    $title=$heading.Current.Name
    $window=$original
    Activate-Product @($env:IFW_IMPORT_QUIT,'Quit') -window $window
    $workArea=[Windows.Forms.Screen]::FromHandle($window).WorkingArea
    Place-ContrastWindow $window $workArea
    Start-Sleep -Milliseconds 1050
    Assert-ContrastWindow $window before -requireFocus
    $cropDeadline=(Get-Date).AddSeconds(6)
    $control=Measure-Element $title label startup $window
    Assert-ContrastWindow $window after -requireFocus
    Write-Result 'startup' @{pid=$proc.Id;hwnd=$original.ToInt64();controls=@{label=$control}}
    $attempt=Click-ContrastButton @($env:IFW_IMPORT_QUIT,'Quit')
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

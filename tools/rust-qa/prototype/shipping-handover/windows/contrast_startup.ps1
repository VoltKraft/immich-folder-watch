$gui=$env:IFW_EDITOR_EXE
$mode='Windows contrast import prompt'
$proc=Start-Editor ''
$owner=Get-Process -Id $proc.Id
$handle=$owner.Handle
function Find-Control([string]$name){return Wait-Label $proc @($name) -Exact}
try {
    $heading=Wait-Label $proc @($env:IFW_IMPORT_HEADING,'Import your .NET profile?') -Exact
    $title=$heading.Current.Name
    Activate-Product
    $control=Measure-Element $title label startup
    Write-Result 'startup' @{pid=$proc.Id;hwnd=$proc.MainWindowHandle.ToInt64();controls=@{label=$control}}
    Click-Label $proc @($env:IFW_IMPORT_QUIT,'Quit')
    $code=[NativeEditor]::ExitCode($handle,12000)
    if($code -ne 0){throw "The unmodified import prompt exited $code"}
    @{heading=$title;quitExit=$code} | ConvertTo-Json -Compress
}finally{
    [NativeEditor]::Restore($cursor)
    $null=[NativeEditor]::SetThreadDpiAwarenessContext($prior)
    if(-not $proc.HasExited){$proc.Kill();$null=$proc.WaitForExit(12000)}
    $owner.Dispose()
}

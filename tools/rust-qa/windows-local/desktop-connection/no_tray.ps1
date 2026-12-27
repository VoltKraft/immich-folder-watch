param([int]$EditorId, [long]$WindowHandle, [ValidateSet('Inspect', 'Invoke')] [string]$Action)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes
$app = Get-Process -Id $EditorId
$null = $app.Handle
if ($app.Path -ine 'C:\ifw-ui\app\immich-folder-watch.exe' -or
    $app.SessionId -ne [Diagnostics.Process]::GetCurrentProcess().SessionId) {
    throw 'Unexpected editor or session.'
}
$selector = [Windows.Automation.PropertyCondition]::new(
    [Windows.Automation.AutomationElement]::NameProperty, 'Quit')
$end = [DateTime]::UtcNow.AddSeconds(22)
do {
    if ($app.HasExited) { throw 'Editor exited before Quit.' }
    try {
        $root = [Windows.Automation.AutomationElement]::FromHandle([IntPtr]::new($WindowHandle))
        if ($root.Current.ProcessId -ne $EditorId) { throw 'Wrong editor window.' }
        $button = $root.FindFirst([Windows.Automation.TreeScope]::Descendants, $selector)
        if ($button -and -not $root.Current.IsOffscreen -and $button.Current.IsEnabled -and
            -not $button.Current.IsOffscreen -and $button.Current.BoundingRectangle.Width -gt 0 -and
            $button.Current.BoundingRectangle.Height -gt 0 -and
            $button.Current.ControlType -eq [Windows.Automation.ControlType]::Button) {
            $pattern = $button.GetCurrentPattern([Windows.Automation.InvokePattern]::Pattern)
            if ($Action -eq 'Invoke') { $pattern.Invoke() }
            Write-Output 'Quit'
            exit 0
        }
    } catch [Windows.Automation.ElementNotAvailableException] {}
    Start-Sleep -Milliseconds 120
} while ([DateTime]::UtcNow -lt $end)
throw 'Missing visible Quit button on the observed editor.'

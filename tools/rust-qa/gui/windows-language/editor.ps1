param([Parameter(Mandatory)][int]$SubjectPid, [Parameter(Mandatory)][long]$Window)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$root = [Windows.Automation.AutomationElement]::FromHandle([IntPtr]$Window)
if ($root.Current.ProcessId -ne $SubjectPid -or $root.Current.Name -cne 'Desktop input probe') {
    throw 'Expected the original editor window.'
}
$deadline = [DateTime]::UtcNow.AddSeconds(15)
do {
    $rows = @()
    foreach ($control in $root.FindAll([Windows.Automation.TreeScope]::Descendants,
                                       [Windows.Automation.Condition]::TrueCondition)) {
        $s = $control.Current
        $type = $s.ControlType.ProgrammaticName
        if ($type -notin 'ControlType.Edit','ControlType.Button' -or $s.ProcessId -ne $SubjectPid) { continue }
        $label = $s.Name
        if (!$label -and $null -ne $s.LabeledBy -and $s.LabeledBy.Current.ProcessId -eq $SubjectPid) {
            $label = $s.LabeledBy.Current.Name
        }
        $r = $s.BoundingRectangle
        if (!$label -or $r.IsEmpty -or $r.Width -le 0 -or $r.Height -le 0 -or !$s.IsEnabled -or $s.IsOffscreen) { continue }
        $rows += [ordered]@{pid=$s.ProcessId; role=$type; name=$label; password=$s.IsPassword
                            runtimeId=@($control.GetRuntimeId()); rect=@($r.Left,$r.Top,$r.Right,$r.Bottom)}
    }
    if ($rows.Count -eq 3) {
        [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
        [ordered]@{pid=$root.Current.ProcessId; hwnd=$Window; title=$root.Current.Name; controls=$rows} |
            ConvertTo-Json -Depth 5 -Compress
        return
    }
    Start-Sleep -Milliseconds 120
} while ([DateTime]::UtcNow -lt $deadline)
throw 'The original window did not expose the two editors and language button.'

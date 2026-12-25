[CmdletBinding(DefaultParameterSetName='Culture')]
param(
    [Parameter(ParameterSetName='Culture',Mandatory)][switch]$Culture,
    [Parameter(ParameterSetName='Editor',Mandatory)][int]$SubjectPid,
    [Parameter(ParameterSetName='Editor',Mandatory)][long]$Window
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
if ($Culture) {
    $current = [Globalization.CultureInfo]::CurrentUICulture
    Add-Type -TypeDefinition @'
using System;
using System.ComponentModel;
using System.Diagnostics;
using System.Runtime.InteropServices;
public static class IfwUserLanguage {
    [DllImport("kernel32.dll", SetLastError=true)]
    static extern bool IsWow64Process2(IntPtr process, out ushort processMachine, out ushort nativeMachine);
    [DllImport("kernel32.dll", CharSet=CharSet.Unicode, ExactSpelling=true, SetLastError=true)]
    static extern bool GetUserPreferredUILanguages(uint flags, out uint count, IntPtr buffer, ref uint size);
    public static ushort[] Machines() {
        ushort process, native;
        using (var self = Process.GetCurrentProcess()) {
            if (!IsWow64Process2(self.Handle, out process, out native))
                throw new Win32Exception(Marshal.GetLastWin32Error());
        }
        return new ushort[] {process, native};
    }
    public static string[] Languages() {
        uint count, size = 0;
        if (!GetUserPreferredUILanguages(8, out count, IntPtr.Zero, ref size))
            throw new Win32Exception(Marshal.GetLastWin32Error());
        if (size < 2 || size > 65536) throw new InvalidOperationException("Unexpected MUI size");
        var data = Marshal.AllocHGlobal(checked((int)size * 2));
        try {
            if (!GetUserPreferredUILanguages(8, out count, data, ref size))
                throw new Win32Exception(Marshal.GetLastWin32Error());
            string raw = Marshal.PtrToStringUni(data, checked((int)size));
            var names = raw.Split(new char[] {'\0'}, StringSplitOptions.RemoveEmptyEntries);
            if (names.Length != count || count == 0 || !raw.EndsWith("\0\0", StringComparison.Ordinal))
                throw new InvalidOperationException("Malformed MUI names");
            return names;
        } finally { Marshal.FreeHGlobal(data); }
    }
}
'@
    $machines = [IfwUserLanguage]::Machines()
    $osLanguages = @([IfwUserLanguage]::Languages())
    [ordered]@{
        pid=$PID; image=[Diagnostics.Process]::GetCurrentProcess().MainModule.FileName
        psVersion=$PSVersionTable.PSVersion.ToString(); edition=$PSVersionTable.PSEdition
        clr=[Environment]::Version.ToString(); coreLibrary=[object].Assembly.FullName
        os=[Environment]::OSVersion.Version.ToString()
        processMachine=$machines[0]; nativeMachine=$machines[1]; preferred=@($osLanguages)
        firstIso=[Globalization.CultureInfo]::GetCultureInfo($osLanguages[0]).TwoLetterISOLanguageName
        currentUI=$current.Name; currentIso=$current.TwoLetterISOLanguageName
    } | ConvertTo-Json -Depth 4 -Compress
    return
}
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes
$root = [Windows.Automation.AutomationElement]::FromHandle([IntPtr]$Window)
if ($root.Current.ProcessId -ne $SubjectPid -or $root.Current.Name -cne 'Desktop input probe') {
    throw 'Expected the first visible window of the owned primary.'
}
$deadline = [DateTime]::UtcNow.AddSeconds(15)
do {
    $rows = @()
    foreach ($control in $root.FindAll([Windows.Automation.TreeScope]::Descendants,
                                       [Windows.Automation.Condition]::TrueCondition)) {
        $state = $control.Current
        $role = $state.ControlType.ProgrammaticName
        if ($role -notin 'ControlType.Edit','ControlType.Button' -or $state.ProcessId -ne $SubjectPid) { continue }
        $label = $state.Name
        if (!$label -and $null -ne $state.LabeledBy -and $state.LabeledBy.Current.ProcessId -eq $SubjectPid) {
            $label = $state.LabeledBy.Current.Name
        }
        $r = $state.BoundingRectangle
        if (!$label -or !$state.IsEnabled -or $state.IsOffscreen -or $r.IsEmpty -or $r.Width -le 0 -or $r.Height -le 0) { continue }
        $rows += [ordered]@{pid=$state.ProcessId; role=$role; name=$label; password=$state.IsPassword
                            runtimeId=@($control.GetRuntimeId()); rect=@($r.Left,$r.Top,$r.Right,$r.Bottom)}
    }
    if ($rows.Count -eq 4) {
        [ordered]@{pid=$SubjectPid; hwnd=$Window; title=$root.Current.Name; controls=$rows} |
            ConvertTo-Json -Depth 5 -Compress
        return
    }
    Start-Sleep -Milliseconds 100
} while ([DateTime]::UtcNow -lt $deadline)
throw 'The expected four controls did not appear on the owned fallback window.'

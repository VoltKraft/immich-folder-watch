"""Run the Windows observer's real label wait against a disposable UIA provider."""
import os
from pathlib import Path
import subprocess
import unittest


CONTROLS = Path(__file__).with_name('launch_controls.ps1')


@unittest.skipUnless(os.environ.get('IFW_TEST_PWSH'), 'Set IFW_TEST_PWSH for the local PowerShell checks')
class LabelWaitTests(unittest.TestCase):
    def test_traversal_is_bounded_and_only_returns_a_visible_owned_control(self):
        check = r"""
        $ErrorActionPreference='Stop'
        Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace System.Windows.Automation {
    public enum TreeScope { Descendants }
    public static class Condition { public static bool TrueCondition = true; }
    public static class InvokePattern { public static bool Pattern = true; }
    public class ElementNotAvailableException : Exception {
        public ElementNotAvailableException() { HResult = unchecked((int)0x80040201); }
    }
    public class AutomationElement {
        public static int Owner, Roots, Reads, Actions;
        public static string Fault;
        public object Current => new { ProcessId = Owner, IsOffscreen = false, Name = "Quit" };
        public AutomationElement GetCurrentPattern(bool pattern) => this;
        public void Invoke() {
            Actions++;
            throw new COMException("Synthetic action failure", unchecked((int)0x80004005));
        }
        public static AutomationElement FromHandle(IntPtr handle) {
            if (handle.ToInt64() != 42) throw new ArgumentException();
            Roots++;
            return new AutomationElement();
        }
        public object[] FindAll(TreeScope scope, bool condition) {
            Reads++;
            if (Fault == "denied") throw new UnauthorizedAccessException();
            if (Fault == "persistent" || ((Fault == "once" || Fault == "action") && Reads == 1))
                throw new COMException("Synthetic failure", unchecked((int)0x80004005));
            if (Fault == "action") return new object[] { this };
            if (Fault == "stale" && Reads == 1) throw new ElementNotAvailableException();
            return new object[] {
                new { Current = new { ProcessId = Owner + 1, IsOffscreen = false, Name = "Import" }, Index = 1 },
                new { Current = new { ProcessId = Owner, IsOffscreen = true, Name = "Import" }, Index = 2 },
                new { Current = new { ProcessId = Owner, IsOffscreen = false, Name = "Import profile" }, Index = 3 },
                new { Current = new { ProcessId = Owner, IsOffscreen = false, Name = "Import" }, Index = 4 }
            };
        }
    }
}
'@
        . ([scriptblock]::Create([Console]::In.ReadToEnd()))
        $app=Get-Process -Id $PID
        $app | Add-Member -Force NoteProperty MainWindowHandle 42
        $mode='confirm'
        $uia=[Windows.Automation.AutomationElement]
        $uia::Owner=$app.Id
        function Get-Date { return [datetime]::UnixEpoch.AddSeconds($script:seconds) }
        function Start-Sleep([int]$Milliseconds){$script:seconds+=$step}
        function Reset-Provider([string]$fault){
            $script:seconds=0
            $uia::Reads=0
            $uia::Roots=0
            $uia::Fault=$fault
        }
        $step=1
        foreach($fault in 'once','stale'){
            Reset-Provider $fault
            $node=Wait-Label $app @('Import') -Exact
            if($node.Index -ne 4 -or $uia::Roots -ne 2 -or $uia::Reads -ne 2){
                throw 'Expected a fresh tree with the exact visible owned label.'
            }
        }
        Reset-Provider 'none'
        if((Wait-LabelText $app @('Import')) -cne 'Import profile' -or $uia::Reads -ne 1){
            throw 'Unexpected retry or text result.'
        }
        Reset-Provider 'action'
        $actionError=$null
        try { Quit-Editor $app } catch { $actionError=$_.Exception.GetBaseException().Message }
        if($uia::Reads -ne 2 -or $uia::Actions -ne 1 -or $actionError -ne 'Synthetic action failure'){
            throw 'The observer must propagate an action failure without replaying it.'
        }
        foreach($test in @(
            @{fault='persistent';step=1;reads=4;message='failure 4.*HRESULT 0x80004005'},
            @{fault='once';step=26;reads=1;message='Missing requested visible control.*HRESULT 0x80004005'},
            @{fault='denied';step=1;reads=1;message='UnauthorizedAccessException HRESULT 0x80070005'}
        )){
            Reset-Provider $test.fault
            $step=$test.step
            $failure=$null
            try { $null=Wait-LabelText $app @('Import') -Exact }
            catch { $failure=$_.Exception.Message }
            if($failure -notmatch $test.message -or $uia::Reads -ne $test.reads -or $uia::Roots -ne $test.reads){
                throw "Unexpected handling of $($test.fault) after $($uia::Reads) reads ($failure)"
            }
        }
        """
        run = subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command', check],
                             input=CONTROLS.read_text('ascii'), capture_output=True, timeout=15, encoding='utf-8')
        self.assertEqual(run.returncode, 0, run.stderr)

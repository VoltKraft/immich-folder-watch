"""Run the Windows observer's real label wait against a disposable UIA provider."""
import json
import os
from pathlib import Path
import re
import runpy
import subprocess
import unittest


CONTROLS = Path(__file__).with_name('launch_controls.ps1')
FIRST = runpy.run_path(str(CONTROLS.with_name('verify_first_scan.py')))
EN = '1 uploaded  ·  0 downloaded  ·  0 unchanged  ·  0 pending  ·  0 failed'
DE = '1 hochgeladen  ·  0 heruntergeladen  ·  0 unverändert  ·  0 ausstehend  ·  0 fehlgeschlagen'
RESTART = '0 hochgeladen  ·  0 heruntergeladen  ·  1 unverändert  ·  0 ausstehend  ·  0 fehlgeschlagen'
PREVIOUS = 'fea47882d9e42d8743e26b331e1b099eb1ec18bf'


class FirstScanTests(unittest.TestCase):
    def test_guest_and_host_select_the_same_legacy_revisions(self):
        self.assertIn(PREVIOUS, FIRST['LEGACY'])
        self.assertEqual(set(re.findall(r"'([a-f0-9]{40})'", CONTROLS.read_text('ascii'))), FIRST['LEGACY'])

    def test_exact_counters_across_restart_and_original_receipts(self):
        verify = FIRST['verify']
        candidate = PREVIOUS[:-1] + '0'
        first = dict(scanHeading='Letzter Durchlauf', overview=DE)
        again = dict(scanHeading='Letzter Durchlauf', overview=RESTART)
        en_again = EN.replace('1 uploaded', '0 uploaded').replace('0 unchanged', '1 unchanged')
        self.assertTrue(verify(candidate, first, again))
        self.assertTrue(verify(candidate, dict(first, overview=DE.replace('0 fehl', '0 gelöscht  ·  0 fehl')), again))
        self.assertTrue(verify(candidate, dict(scanHeading='Last scan', overview=EN),
                               dict(scanHeading='Last scan', overview=en_again)))
        self.assertTrue(verify(PREVIOUS, dict(first, overview=EN), dict(again, overview=en_again)))
        self.assertTrue(verify(PREVIOUS, dict(overview=EN), dict(overview=en_again)))
        self.assertFalse(verify(PREVIOUS, first, again))
        self.assertFalse(verify(candidate, dict(overview=EN), dict(overview=en_again)))
        self.assertFalse(verify(candidate, first, dict(scanHeading='Last scan', overview=en_again)))
        self.assertFalse(verify(candidate, first, first))
        for invalid in (EN, '1' + DE, DE + '  ·  0 failed', DE.replace('0 fehl', '1 fehl'),
                        DE.replace('0 fehl', '1 gelöscht  ·  0 fehl'), DE.replace('hochgeladen', 'uploaded')):
            with self.subTest(line=invalid):
                self.assertFalse(verify(candidate, dict(first, overview=invalid), again))


@unittest.skipUnless(os.environ.get('IFW_TEST_PWSH'), 'Set IFW_TEST_PWSH for the local PowerShell checks')
class LabelWaitTests(unittest.TestCase):
    def test_composed_scan_observers_parse(self):
        names = ('first_immich_controls', 'video_ui', 'three_folders', 'missing_album', 'upload_order',
                 'guided_import', 'repeat_import', 'retired_login', 'ordinary_launch', 'return_copy', 'key_display')
        scripts = {name: CONTROLS.with_name(name + '.ps1').read_text('utf-8') for name in names}
        scripts['controls'] = CONTROLS.read_text('ascii')
        check = r"""
        $data=[Console]::In.ReadToEnd() | ConvertFrom-Json
        foreach($file in $data.psobject.Properties){
            if($file.Name -eq 'controls'){continue}
            $tokens=$null;$errors=$null
            $null=[Management.Automation.Language.Parser]::ParseInput(
                ($data.controls+$file.Value),[ref]$tokens,[ref]$errors)
            if($errors){throw ($file.Name+' '+($errors.Message -join ', '))}
        }
        """
        run = subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command', check],
                             input=json.dumps(scripts), capture_output=True, timeout=15, encoding='utf-8')
        self.assertEqual(run.returncode, 0, run.stderr)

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
        object Label(string name) => new { Current = new { ProcessId = Owner, IsOffscreen = false, Name = name }};
        public object[] FindAll(TreeScope scope, bool condition) {
            Reads++;
            if (Fault == "scan") {
                var heading = Label("Letzter Durchlauf");
                var current = Label("1 hochgeladen  ·  0 unverändert  ·  0 fehlgeschlagen");
                if (Reads == 1) return new object[] {heading, Label("1 uploaded  ·  0 failed"), current};
                if (Reads == 2) return new object[] {heading, Label("11 hochgeladen  ·  0 fehlgeschlagen"), current};
                return new object[] {heading, current};
            }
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
        Reset-Provider 'scan'
        $row=Wait-Scan $app @{uploaded=1;failed=0}
        if($uia::Reads -ne 3 -or $row.canonical -cne '1 uploaded  ·  0 unchanged  ·  0 failed' -or
           $row.visible -cne '1 hochgeladen  ·  0 unverändert  ·  0 fehlgeschlagen'){
            throw 'The scan must be the next label in the current language, with exact counts.'
        }
        Reset-Provider 'scan'
        $failure=$null
        try { $null=Wait-Scan $app @{uploaded=0;failed=0} }
        catch { $failure=$_.Exception.Message }
        if($uia::Reads -ne 26 -or $failure -notlike '*Expected failed=0,uploaded=0. Last visible counts 1 uploaded  ·  0 unchanged  ·  0 failed.*'){
            throw "A later scan must not satisfy the transfer check ($failure)"
        }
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

    def test_scan_order_language_and_omissions(self):
        check = r"""
        $ErrorActionPreference='Stop'
        . ([scriptblock]::Create([Console]::In.ReadToEnd()))
        $de='Letzter Durchlauf'
        $en='1 uploaded  ·  2 downloaded  ·  3 unchanged  ·  4 pending  ·  5 deleted  ·  6 failed'
        $line='1 hochgeladen  ·  2 heruntergeladen  ·  3 unverändert  ·  4 ausstehend  ·  5 gelöscht  ·  6 fehlgeschlagen'
        $scan=Read-OverviewScan $de $line $false
        if($scan.canonical -cne $en -or $scan.visible -cne $line -or $scan.counts.deleted -ne 5){throw 'German line'}
        if((Read-OverviewScan $de $en $true).visible -cne $en){throw 'Legacy line'}
        if((Read-OverviewScan 'Last scan' $en $false).visible -cne $en){throw 'English line'}
        if((Read-OverviewScan 'Last scan' $line $false) -or (Read-OverviewScan $de $line $true)){throw 'Wrong language'}
        $subset=Read-OverviewScan $de '0 hochgeladen  ·  3 unverändert' $false
        if((Test-ScanCounts $subset.counts @{pending=0}) -or -not (Test-ScanCounts $subset.counts @{uploaded=0})){
            throw 'Missing count was treated as zero'
        }
        foreach($bad in @($en,'Scanbericht empfangen','0 hochgeladen  ·  1 failed','0 hochgeladen  ·  1 hochgeladen',
            '0 fehlgeschlagen  ·  1 hochgeladen','0 hochgeladen · 1 gelöscht','01 ausstehend','18446744073709551616 gelöscht')){
            if(Read-OverviewScan $de $bad $false){throw "Accepted invalid line $bad"}
        }
        """
        run = subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-Command', check],
                             input=CONTROLS.read_text('ascii'), capture_output=True, timeout=15, encoding='utf-8')
        self.assertEqual(run.returncode, 0, run.stderr)

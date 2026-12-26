"""Synthetic host checks for the optional console contrast and guided handover report."""
import base64
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import runpy
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import guided_contrast
import install
import test_wpf_rdp


def evidence():
    inputs, desktop, result = test_wpf_rdp.observations()
    del inputs['wpfRdpGuard'], result['wpfRdpGuard'], desktop['rdpCertificateSha256']
    # The offline handover reopens exactly the two originals, then WPF uploads the third.
    del result['uploads']['rdp']
    for stage in result['msi'].values():
        del stage['rdpAdapter']
    rows = result['rows']
    for stage in ('rust', 'restored', 'wpfBeforeWitness'):
        rows[stage] = deepcopy(rows['reopened'])
    for stage in ('returned', 'wpfReopened'):
        del rows[stage]['sync_entries'][2]
    result['wpf']['returned']['visibleClock'].update(text='02.01.2026 03:04:02', expected='02.01.2026 03:04:02')
    inputs['contrast'] = 'fixed'
    donor = result['rust']['imported']['donorBefore']
    proof = result['contrast'] = dict(mode='fixed', console=dict(session=1, explorer=11),
                                      donorBefore=donor.copy(), donorAfter=donor.copy(),
                                      pid=501, hwnd=502, quitExit=0, mismatches=[],
                                      restoredPortable=True, restoredSystem=True)
    for phase in ('ordinary', 'dark', 'light', 'restored'):
        dark = phase == 'dark'
        paper, ink = ([0]*3, [255]*3) if dark else ([255]*3, [0]*3)
        colors = dict(window=paper, text=ink, highlight=ink, highlightText=paper, buttonText=ink,
                      button=[28, 37, 73] if dark else [230, 215, 187], disabledText=ink, link=ink)
        state = dict(colors=colors, flags=3 if phase in ('dark', 'light') else 2, scheme=phase if dark else 'white')
        crops = {}
        for key, (name, background, foreground) in guided_contrast.CONTROLS.items():
            crops[key] = dict(name=name, roleMatched=True, expectedPaper=colors[background],
                              expectedInk=colors[foreground], dominantRgb=colors[background],
                              rect=[0, 0, 18, 12], pixels=216, rasterSha256='cd'*32,
                              inkPixels=12, glyphColumns=5, enabled=key != 'disabled')
        proof[phase] = dict(pid=501, hwnd=502, controls=crops, system=state,
                            foregroundAtCapture=True, resumedFromMinimize=phase == 'light')
    proof['initial'] = deepcopy(proof['ordinary']['system'])
    proof['afterCleanup'] = deepcopy(proof['initial'])
    proof['startup'] = dict(heading='Import your .NET profile?', quitExit=0, verifiedClicks=1, aimAttempts=1)
    proof['startupFrame'] = dict(pid=503, hwnd=504, system=deepcopy(proof['dark']['system']),
                                 controls=dict(label=dict(proof['dark']['controls']['label'],
                                                          name=proof['startup']['heading'])))
    return inputs, desktop, result


class GuidedContrast(unittest.TestCase):
    @unittest.skipUnless(os.getenv('IFW_TEST_PWSH'), 'Local PowerShell parser required')
    def test_request_focus_only_on_one_eligible_button_in_the_same_window(self):
        source = (install.QA/'shipping-handover/windows/contrast_pixels.ps1').read_text('ascii')
        functions = source[source.index('function Request-ContrastFocus'):source.index('function Write-Result')]
        script = r"""
$ErrorActionPreference='Stop'
Add-Type -TypeDefinition @'
namespace Windows.Automation {
    public class ElementNotAvailableException : System.Exception {}
    public class AutomationElement {
        public static object Root;
        public static object FromHandle(System.IntPtr h) {return Root;}
    }
    public enum TreeScope {Descendants}
    public class Condition {public static object TrueCondition;}
}
public class NativeEditor {
    public static bool Active;
    public static bool Foreground(int pid,System.IntPtr hwnd) {return pid==7 && hwnd==(System.IntPtr)11 && Active;}
    public static uint ExitCode(System.IntPtr process,uint millis) {return process==(System.IntPtr)21 ? 42u : 0u;}
}
public class ContrastCrop {
    public static string Token="3:editor";
    public static bool Iconic;
    public static int Requests;
    public static bool SetForegroundWindow(System.IntPtr h) {
        if(h!=(System.IntPtr)11)throw new System.Exception("Wrong activation");
        Requests++;
        return true;
    }
    public static bool IsIconic(System.IntPtr h) {return Iconic;}
    public static System.IntPtr[] Candidates(System.IntPtr process,int pid) {return new[]{(System.IntPtr)11};}
    public static string Identity(System.IntPtr h,System.IntPtr process,int pid) {
        return h==(System.IntPtr)11 && process==(System.IntPtr)21 && pid==7 ? Token : null;
    }
    public static string Describe(System.IntPtr app,System.IntPtr process) {return "original="+app+" held="+process;}
    public struct Rect {public int Left,Top,Right,Bottom;}
    public static Rect Frame;
    public static int Moves, Samples, Block;
    public static Rect Bounds(System.IntPtr app) {return Frame;}
    public static bool Move(System.IntPtr app,int x,int y) {
        Moves++;
        Frame.Right+=x-Frame.Left;Frame.Bottom+=y-Frame.Top;
        Frame.Left=x;Frame.Top=y;
        return app==(System.IntPtr)11;
    }
    public static string Obstruction(System.IntPtr app,int x,int y) {
        Samples++;
        if(app!=(System.IntPtr)11 || x<140 || x>235 || y<657 || y>676)throw new System.Exception("Wrong point");
        return Block-- > 0 ? "root=38 owner=8" : null;
    }
}
'@
""" + functions + r"""
$heldProcess=[IntPtr]21
$phase='restored'
$window=[IntPtr]11
$proc=[pscustomobject]@{Id=7;HasExited=$false;MainWindowHandle=$window}
$proc | Add-Member ScriptMethod Refresh {}
$button=[pscustomobject]@{Requests=0;Current=@{Name='Connection';ProcessId=7;IsOffscreen=$false
    IsEnabled=$true;IsKeyboardFocusable=$true;ControlType=@{ProgrammaticName='ControlType.Button'}}}
$button | Add-Member ScriptMethod SetFocus {$this.Requests++;[NativeEditor]::Active=$true}
$panel=[pscustomobject]@{Current=@{ProcessId=7;NativeWindowHandle=11;IsOffscreen=$false;IsEnabled=$true}}
$panel | Add-Member ScriptMethod FindAll {return $script:items}
[Windows.Automation.AutomationElement]::Root=$panel
$script:items=@($button,$button)
if((Request-ContrastFocus $window @('Connection')) -ne 'ambiguous'){throw 'Duplicate'}
$script:items=@($button)
$null=Wait-ContrastNode @('Connection') Button -discover
if($original -ne $window -or $windowIdentity -cne '3:editor'){throw 'Wrong root'}
$script:items=@($button,$button)
try {Find-ContrastNode $original @('Connection') Button;throw 'Accepted duplicate'}
catch {if($_.Exception.Message -notlike 'Ambiguous Button *'){throw}}
$script:items=@($button)
foreach($name in @('IsEnabled','IsKeyboardFocusable','IsOffscreen','ProcessId','Name')){
    $prior=$button.Current[$name]
    $button.Current[$name]=if($name -eq 'ProcessId'){9}elseif($name -eq 'Name'){'Other'}else{-not $prior}
    if((Request-ContrastFocus $window @('Connection')) -eq 'requested'){throw $name}
    $button.Current[$name]=$prior
}
if($button.Requests){throw 'Focused a rejected control'}
function Start-Sleep([int]$Milliseconds){}
Activate-Product
if($button.Requests -ne 1 -or -not [NativeEditor]::Active){throw 'Unconfirmed foreground'}
[NativeEditor]::Active=$false
$button.Current.Name='Beenden'
Activate-Product @('Beenden','Quit')
if($button.Requests -ne 2 -or -not [NativeEditor]::Active){throw 'Prompt focus'}
$before=[ContrastCrop]::Requests
$proc | Add-Member -Force ScriptMethod Refresh {
    $this.HasExited=$script:next -eq 'exited'
    if(-not $this.HasExited){$this.MainWindowHandle=[IntPtr]$script:next}
}
foreach($script:next in @(0,12)){
    Activate-Product -window $window
    Assert-ContrastWindow $window after -requireFocus
}
foreach($token in @('','4:editor','3:other','exited')){
    $script:next=if($token -eq 'exited'){'exited'}else{12}
    [ContrastCrop]::Token=$token
    try {Activate-Product -window $window;throw 'Accepted changed editor'}
    catch {
        if($_.Exception.Message -notlike "Contrast phase=restored step=activation-0-untried pid=7 expected=11 actual=$script:next exited=* code=42 original=11 held=21*"){throw}
    }
}
$script:next=11
[ContrastCrop]::Token=$windowIdentity
[ContrastCrop]::Iconic=$true
Assert-ContrastWindow $window request -allowMinimized
try {Assert-ContrastWindow $window crop -requireFocus;throw 'Accepted minimized capture'}
catch {if($_.Exception.Message -notlike 'Contrast phase=restored step=crop *'){throw}}
[ContrastCrop]::Iconic=$false
$panel.Current.NativeWindowHandle=12
try {Assert-ContrastWindow $window crop -requireFocus;throw 'Accepted replaced UIA root'}
catch {if($_.Exception.Message -notlike 'Contrast phase=restored step=crop *'){throw}}
$panel.Current.NativeWindowHandle=11
[NativeEditor]::Active=$false
try {Assert-ContrastWindow $window after -requireFocus;throw 'Accepted background capture'}
catch {if($_.Exception.Message -notlike 'Contrast phase=restored step=after *'){throw}}
if([ContrastCrop]::Requests -ne $before -or $button.Requests -ne 2){throw 'Input after changed editor'}
[NativeEditor]::Active=$true
$workArea=[pscustomobject]@{Left=0;Top=0;Right=1024;Bottom=720;Width=1024;Height=720}
[ContrastCrop]::Frame=[ContrastCrop+Rect]@{Left=35;Top=103;Right=855;Bottom=733}
Place-ContrastWindow $window $workArea
Place-ContrastWindow $window $workArea
if([ContrastCrop]::Moves -ne 1 -or [ContrastCrop]::Frame.Top -ne 90 -or
   [ContrastCrop]::Frame.Left -ne 35){throw 'Unexpected move'}
$key='disabled';$name='Save changes'
$bounds=@(140,657,96,20)
$snapshot=@{rect='fixed';name=$name;kind='ControlType.Button';enabled=$false}
$node=[pscustomobject]@{Current=@{ProcessId=7;Name=$name;IsOffscreen=$false;IsEnabled=$false;ControlType=@{ProgrammaticName='ControlType.Button'};BoundingRectangle='fixed'}}
[ContrastCrop]::Block=2
Assert-ClearCrop $window $node $snapshot $bounds $key (Get-Date).AddSeconds(6)
if([ContrastCrop]::Samples -ne 11){throw 'Not all nine samples were checked after obstruction'}
foreach($after in @($true,$false)){
    [ContrastCrop]::Block=1
    $deadline=if($after){(Get-Date).AddSeconds(6)}else{(Get-Date).AddSeconds(-1)}
    try {Assert-ClearCrop $window $node $snapshot $bounds $key $deadline -afterCopy:$after;throw 'Accepted obscured sample'}
    catch {if($_.Exception.Message -notlike 'Occluded restored/disabled *root=38 owner=8*'){throw}}
}
$node.Current.BoundingRectangle='moved'
try {Assert-ClearCrop $window $node $snapshot $bounds $key (Get-Date);throw 'Accepted moved control'}
catch {if($_.Exception.Message -notlike 'Changed contrast control disabled *'){throw}}
"""
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'focus.ps1'
            path.write_text(script, encoding='ascii')
            subprocess.run([os.environ['IFW_TEST_PWSH'], '-NoProfile', '-NonInteractive', '-File', path],
                           check=True, timeout=30)

    def test_staged_observer_measures_real_bitmap_bytes(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, winreg=object()):
            root = Path(tmp)
            guided_contrast.stage(root, install.QA)
            observer = runpy.run_path(str(root/'contrast/contrast.py'))
            state = observer['COLORS']['State'](3, 'dark', dict(window=[0]*3, text=[255]*3))
            crop = dict(name='Immich API URL', rect=[0, 0, 8, 8])
            (root/'dark.json').write_text(json.dumps(dict(controls=dict(label=crop))))
            header = struct.pack('<2sI4xIIiiHHI20x', b'BM', 54+192, 54, 40, 8, 8, 1, 24, 0)
            for ink, matched in ((0, False), (4, True)):
                pixels = bytes(24*3+6) + bytes([255])*(3*ink) + bytes(192-78-3*ink)
                (root/'dark-label.bmp').write_bytes(header + pixels)
                packet = json.dumps(observer['frame'](root, 'dark', state))
                item = json.loads(packet)['controls']['label']
                self.assertIs(item['roleMatched'], matched)
                self.assertEqual(item['glyphColumns'], ink)
                if matched:
                    guided_contrast.check_crop(item, *guided_contrast.CONTROLS['label'], state.colors, contrast=True)

    def test_require_the_offline_standard_console(self):
        for trial, mode, flags in [('guided-repeat', 'encrypted-local', {}),
                                   ('guided-handover', 'ram-zstd', {}),
                                   ('guided-handover', 'encrypted-local', dict(connected_service=True)),
                                   ('guided-handover', 'encrypted-local', dict(wpf_rdp_guard=True))]:
            with self.subTest(trial=trial, mode=mode, flags=flags), self.assertRaisesRegex(ValueError, 'offline console'):
                install.prepare(None, None, None, None, None, mode, trial, None, contrast=True, **flags)

    def test_old_disc_stays_independent_of_the_optional_observer(self):
        inputs, desktop, result = evidence()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            original = install.observer_files(root/'original', 'guided-handover', root)
            extra = install.observer_files(root/'extra', 'guided-handover', root, contrast=True)
            expected = {'contrast/' + name for name in ('contrast.py', 'contrast.ps1', 'contrast_pixels.ps1',
                        'contrast_startup.ps1', 'launch_controls.ps1', 'windows_editor.py', 'windows_colors.py',
                        'guided_contrast.py')}
            self.assertEqual(extra.keys() - original.keys(), expected)
            self.assertEqual(original, {k: v for k, v in extra.items() if k not in expected})
            for name in expected:
                self.assertEqual(hashlib.sha256((root/'extra'/name).read_bytes()).hexdigest(), extra[name])
            self.assertEqual(install.manifest(inputs, extra)['contrast'], 'fixed')
            del inputs['contrast']
            self.assertNotIn('contrast', install.manifest(inputs, original))
            with self.assertRaisesRegex(RuntimeError, 'contrast evidence'):
                install.validate_result(inputs, desktop, result)
            del result['contrast']
            install.validate_result(inputs, desktop, result)

    def test_reject_incomplete_or_inconsistent_frames(self):
        inputs, desktop, result = evidence()
        install.validate_result(inputs, desktop, result)
        for path, replacement in [('console.session', 2), ('donorBefore.ntfsId', 50), ('quitExit', 1),
                                  ('dark.hwnd', 501), ('dark.controls.label.inkPixels', 2),
                                  ('light.controls.tab.glyphColumns', 2), ('light.controls.disabled.enabled', True),
                                  ('light.controls.tab.dominantRgb', [10, 10, 10]), ('light.resumedFromMinimize', False),
                                  ('restored.controls.label.rasterSha256', 'ff'*32), ('restoredSystem', False),
                                  ('afterCleanup.flags', 3), ('startup.quitExit', 2),
                                  ('startup.verifiedClicks', 2), ('startup.aimAttempts', 9),
                                  ('startupFrame.controls.label.roleMatched', False), ('mismatches', ['dark/tab'])]:
            with self.subTest(path=path):
                bad = deepcopy(result)
                item = bad['contrast']
                *prefix, key = path.split('.')
                for part in prefix:
                    item = item[part]
                item[key] = replacement
                with self.assertRaises(ValueError):
                    install.validate_result(inputs, desktop, bad)

    def test_retain_raw_receipt_and_require_both_checks(self):
        inputs, desktop, result = evidence()
        for fault in ('missing', 'handover', 'pixels', None):
            with self.subTest(fault=fault), tempfile.TemporaryDirectory() as tmp:
                observed = deepcopy(result)
                if fault == 'missing':
                    del observed['contrast']
                elif fault == 'handover':
                    observed['rust']['imported']['newScan'] = '0 uploaded'
                elif fault == 'pixels':
                    observed['contrast']['dark']['controls']['label']['roleMatched'] = False
                stats = dict(desktop=desktop, shippingReceipts=result['msi'])
                raw = json.dumps(observed).encode()
                install.save_result(Path(tmp), inputs, stats, base64.b64encode(raw))
                self.assertEqual((Path(tmp)/'native-com1-result.json').read_bytes(), raw)
                self.assertEqual(stats['nativeDesktopSha256'], hashlib.sha256(raw).hexdigest())
                self.assertIs(stats['uiResultAccepted'], fault is None)
                if fault:
                    with self.assertRaises(RuntimeError):
                        install.require_combined_checks(inputs, stats)
                else:
                    install.require_combined_checks(inputs, stats)


if __name__ == '__main__':
    unittest.main()

# The standard user edits only a private reference field and the synthetic album.
$ErrorActionPreference = 'Stop'
$WarningPreference = 'SilentlyContinue'
$mode = 'Japanese album edit'
$gui = 'C:\ifw-ui\app\immich-folder-watch.exe'
$area = $env:IFW_IME_AREA
$owner = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = [Security.Principal.WindowsPrincipal]::new($owner)
$session = (Get-Process -Id $PID).SessionId
if ($env:COMPUTERNAME -ine 'IFW-DESKTOP-QA' -or $env:USERNAME -ine 'ifw-ui' -or $env:GITHUB_ACTIONS -or
    $session -le 0 -or -not [Environment]::Is64BitProcess -or
    $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) -or
    $area -notmatch '^C:\\ifw-ui\\ime-[a-z0-9_]+$' -or
    [IO.DriveInfo]::new($PSScriptRoot).DriveType -ne 'CDRom' -or
    [IO.DriveInfo]::new($PSScriptRoot).VolumeLabel -cne 'IFWGUIJOB') { throw 'Expected the disposable user console.' }
Add-Type -Name Console -Namespace IfwQaIme -MemberDefinition @'
    [System.Runtime.InteropServices.DllImport("kernel32.dll")]
    public static extern uint WTSGetActiveConsoleSessionId();
'@
if ([IfwQaIme.Console]::WTSGetActiveConsoleSessionId() -ne $session) { throw 'The test console is inactive.' }
$ready = Get-Content -Raw -LiteralPath 'C:\ifw-runtime\product-ime-capability.json' | ConvertFrom-Json
if ($ready.state -cne 'ready' -or $ready.sourceRevision -cne $env:IFW_IME_REVISION -or
    $ready.capability -cne 'Language.Basic~~~ja-JP~0.0.1.0') { throw 'Guest preparation failed.' }
. (Join-Path $PSScriptRoot 'language-list.ps1')
. (Join-Path $PSScriptRoot 'launch_controls.ps1')
Add-Type -Path (Join-Path $PSScriptRoot 'product_ime_keys.cs')
. (Join-Path $PSScriptRoot 'product_ime_editor.ps1')
$result = [ordered]@{ session=$session; field='Immich album'; phase='inventory'; languageListRestored=$false
    layoutRestored=$false; gestures=@(); observations=@(); quitCodes=@(); status='failed' }
$seed = 'Album'
$text = $seed + [char]0x3042

function Press-Control([string]$name) {
    $button = Wait-Label $app @($name) -Exact
    $pattern = $null
    if ($button.TryGetCurrentPattern([Windows.Automation.InvokePattern]::Pattern,[ref]$pattern)) {
        $pattern.Invoke()
    } elseif ($button.TryGetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern,[ref]$pattern)) {
        $pattern.Select()
    } else { Click-Label $app @($name) }
}

function Get-Album {
    $app.Refresh()
    if ($app.HasExited -or $app.MainWindowHandle -ne $window) { throw 'The original editor window changed.' }
    $root = [Windows.Automation.AutomationElement]::FromHandle($window)
    $edits = [Windows.Automation.PropertyCondition]::new(
        [Windows.Automation.AutomationElement]::ControlTypeProperty,[Windows.Automation.ControlType]::Edit)
    $matches = @($root.FindAll([Windows.Automation.TreeScope]::Descendants,$edits) | Where-Object {
        $_.Current.Name -ceq $result.field -and $_.Current.ProcessId -eq $app.Id -and
        -not $_.Current.IsOffscreen -and -not $_.Current.IsPassword -and $_.Current.IsEnabled
    })
    if ($matches.Count -ne 1) { throw 'Expected one visible album editor.' }
    return $matches[0]
}

function Get-AlbumText([switch]$Focused) {
    $field = Get-Album
    if ($Focused -and (-not [NativeEditor]::Foreground($app.Id,$window) -or
        -not $field.Current.HasKeyboardFocus -or
        -not [Windows.Automation.Automation]::Compare($field,[Windows.Automation.AutomationElement]::FocusedElement))) {
        throw 'Album field lost foreground or keyboard focus.'
    }
    $pattern = $field.GetCurrentPattern([Windows.Automation.TextPattern]::Pattern)
    $value = $pattern.DocumentRange.GetText(-1).TrimEnd([char]13,[char]10)
    if ($result.phase -ceq 'preedit' -or ($result.phase -ceq 'cancel' -and $result.gestures[-1] -ceq 'escape')) {
        $result[$result.phase + 'Sample'] = Get-FixtureSample $pattern $value
    }
    return $value
}

function Get-FixtureValue([string]$Value) {
    if ($Value -cin @($seed,$text,($seed + 'a'))) { return $Value }
    return 'other'
}

function Get-FixtureSample($Pattern,[string]$Value) {
    # Keep only known fixture values and the type of selection exposed by AccessKit.
    $sample = [ordered]@{ value=(Get-FixtureValue $Value); selection='unknown' }
    try {
        $ranges = @($Pattern.GetSelection())
        if ($ranges.Count -eq 1) {
            $selected = $ranges[0].GetText(-1)
            if ($selected -ceq '') { $sample.selection = 'caret' }
            elseif ($selected -ceq [string][char]0x3042) { $sample.selection = 'kana' }
            else { $sample.selection = 'other' }
        }
    } catch { } # Optional detail only. The original DocumentRange check remains mandatory.
    return $sample
}

# A stock EDIT can establish whether Escape dismisses a candidate list first.
# It never supplies any of the album observations.
function Test-CandidateDismissal($Preedit,$First) {
    return ($Preedit.value -ceq $seed -and $Preedit.starts -eq 1 -and $Preedit.ends -eq 0 -and
        $Preedit.results -eq 0 -and $Preedit.candidateOpens -eq 1 -and $Preedit.candidateCloses -eq 0 -and
        $First.value -ceq $seed -and $First.starts -eq 1 -and $First.ends -eq 0 -and
        $First.results -eq 0 -and $First.candidateOpens -eq 1 -and $First.candidateCloses -eq 1)
}

function Test-CandidateCancellation($Probe) {
    $rows = $Probe.samples
    $last = $rows[-1]
    return ($Probe.layoutRestored -and $rows.Count -ge 5 -and $rows[-3].key -ceq 'a' -and
        $rows[-2].key -ceq 'escape' -and $last.key -ceq 'escape' -and
        (Test-CandidateDismissal $rows[-3] $rows[-2]) -and $last.value -ceq $seed -and
        $last.starts -eq 1 -and $last.ends -eq 1 -and $last.results -eq 0 -and
        $last.candidateOpens -eq 1 -and $last.candidateCloses -eq 1)
}

function Test-SecondEscape($Probe,$Gestures,$Layout) {
    if (-not (Test-CandidateCancellation $Probe) -or $Probe.japaneseLayout -ne $Layout) { return $false }
    $keys = @($Probe.samples | ForEach-Object { $_.key })
    if (($keys[0..($keys.Count-2)] -join ',') -cne ($Gestures -join ',')) { return $false }
    foreach ($row in $Probe.samples[0..($keys.Count-4)]) {
        $expected = if ($row.key -ceq 'a') { $seed + 'a' } else { $seed }
        if ($row.value -cne $expected -or $row.starts -ne 0 -or $row.ends -ne 0 -or
            $row.results -ne 0 -or $row.candidateOpens -ne 0 -or $row.candidateCloses -ne 0) { return $false }
    }
    return $true
}

function Compare-NativeEscape {
    $probe = $result.reference = [ordered]@{ samples=@(); layoutRestored=$false }
    Add-Type -AssemblyName System.Windows.Forms
    Add-Type -ReferencedAssemblies System.Windows.Forms,System.Drawing -TypeDefinition @'
using System;
using System.Windows.Forms;
namespace IfwQaIme {
    public sealed class Reference : TextBox {
        public int Starts, Ends, Results, CandidateOpens, CandidateCloses;
        protected override void WndProc(ref Message message) {
            switch (message.Msg) {
                case 0x10d: ++Starts; break; // WM_IME_STARTCOMPOSITION
                case 0x10e: ++Ends; break;   // WM_IME_ENDCOMPOSITION
                case 0x10f: // WM_IME_COMPOSITION with GCS_RESULTSTR
                    if ((message.LParam.ToInt64() & 0x800) != 0) ++Results;
                    break;
                case 0x282: // WM_IME_NOTIFY
                    if (message.WParam.ToInt64() == 5) ++CandidateOpens;
                    if (message.WParam.ToInt64() == 4) ++CandidateCloses;
                    break;
            }
            base.WndProc(ref message);
        }
    }
}
'@
    function Pump-Messages([int]$Milliseconds) {
        $timer = [Diagnostics.Stopwatch]::StartNew()
        do {
            [Windows.Forms.Application]::DoEvents()
            Start-Sleep -Milliseconds 10
        } while ($timer.ElapsedMilliseconds -lt $Milliseconds)
    }
    function Set-ReferenceLayout([IntPtr]$Layout) {
        [IfwQaIme.Native]::RequestLayout($form.Handle,$PID,$Layout)
        for ($i=0; $i -lt 50; $i++) {
            Pump-Messages 50
            if ([IfwQaIme.Native]::GetKeyboardLayout($tid) -eq $Layout) { return }
        }
        throw 'The reference layout did not change.'
    }
    $form = [Windows.Forms.Form]::new()
    try {
        $box = [IfwQaIme.Reference]::new()
        $box.Text = $seed
        $form.Controls.Add($box)
        $form.Show()
        $form.Activate()
        $null = $box.Focus()
        Pump-Messages 250
        $tid = [IfwQaIme.Native]::OwnedThread($form.Handle,$PID)
        $before = [IfwQaIme.Native]::GetKeyboardLayout($tid)
        # The language list can update before the new keyboard is available.
        for ($i=0; $i -lt 60; $i++) {
            $layouts = @([IfwQaIme.Native]::Layouts() | Where-Object { ($_.ToInt64() -band 65535) -eq 0x0411 })
            if ($layouts.Count) { break }
            Pump-Messages 100
        }
        if (-not $layouts.Count) { throw 'No reference Japanese layout.' }
        $layout = $layouts[0]
        $probe.japaneseLayout = $layout.ToInt64()
        if ($before -eq [IntPtr]::Zero) { throw 'Missing reference layout.' }
        try {
            Set-ReferenceLayout $layout
            function Send-ReferenceKey([string]$key) {
                if (-not $box.Focused -or [IfwQaIme.Native]::GetKeyboardLayout($tid) -ne $layout) {
                    throw 'The reference lost focus or changed layout.'
                }
                [IfwQaIme.Native]::SendFixtureKey($form.Handle,$PID,$key)
                Pump-Messages 220
                $probe.samples += [ordered]@{ key=$key; value=(Get-FixtureValue $box.Text)
                    starts=$box.Starts; ends=$box.Ends; results=$box.Results
                    candidateOpens=$box.CandidateOpens; candidateCloses=$box.CandidateCloses }
            }
            Send-ReferenceKey 'end'
            Send-ReferenceKey 'ime-on'
            Send-ReferenceKey 'a'
            if ($probe.samples[-1].value -ceq ($seed + 'a') -and $box.Starts -eq 0) {
                Send-ReferenceKey 'backspace'
                Send-ReferenceKey 'alt-backquote'
                Send-ReferenceKey 'a'
            }
            Send-ReferenceKey 'escape'
            if (Test-CandidateDismissal $probe.samples[-2] $probe.samples[-1]) {
                Send-ReferenceKey 'escape'
            }
        } finally {
            Set-ReferenceLayout $before
            $probe.layoutRestored = [IfwQaIme.Native]::GetKeyboardLayout($tid) -eq $before
        }
    } finally { $form.Dispose() }
}

function Wait-Album([string]$Expected,[switch]$Focused,[switch]$AllowLiteral,[switch]$AllowPending) {
    $end = [DateTime]::UtcNow.AddSeconds(6)
    $seen = $null
    do {
        try {
            $seen = Get-AlbumText -Focused:$Focused
            if ($seen -ceq $Expected) { return $seen }
        } catch [Windows.Automation.ElementNotAvailableException] { }
        Start-Sleep -Milliseconds 100
    } until ([DateTime]::UtcNow -gt $end)
    if ($AllowPending -and $seen -ceq $text) { return $seen }
    if ($AllowLiteral -and $seen -ceq ($seed + 'a')) { return $seen }
    throw 'The expected synthetic album edit did not appear.'
}

function Select-Layout([IntPtr]$Layout) {
    [IfwQaIme.Native]::RequestLayout($window,$app.Id,$Layout)
    $end = [DateTime]::UtcNow.AddSeconds(6)
    do {
        if ([IfwQaIme.Native]::GetKeyboardLayout($thread) -eq $Layout) { return }
        Start-Sleep -Milliseconds 100
    } until ([DateTime]::UtcNow -gt $end)
    throw 'Editor input layout did not change.'
}

function Send-Gesture([string]$name,[switch]$RequirePending) {
    if ([IfwQaIme.Native]::OwnedThread($window,$app.Id) -ne $thread -or
        [IfwQaIme.Native]::GetKeyboardLayout($thread) -ne $japanese) { throw 'Japanese input is not active.' }
    $current = Get-AlbumText -Focused
    if ($RequirePending) {
        if ($current -cne $text) { throw 'The preedit changed before the second Escape.' }
        $result.firstEscapeSample = $result.cancelSample
    }
    [IfwQaIme.Native]::SendFixtureKey($window,$app.Id,$name)
    $result.gestures += $name
}

function Observe-Composition {
    $result.phase = 'focus'
    $field = Get-Album
    $rect = $field.Current.BoundingRectangle
    [NativeEditor]::Click($app.Id,[int]($rect.Right-12),[int]($rect.Top+$rect.Height/2))
    $result.observations += Wait-Album $seed -Focused
    $thread = [IfwQaIme.Native]::OwnedThread($window,$app.Id)
    $initial = [IfwQaIme.Native]::GetKeyboardLayout($thread)
    $layouts = @([IfwQaIme.Native]::Layouts() | Where-Object { ($_.ToInt64() -band 65535) -eq 0x0411 })
    if ($initial -eq [IntPtr]::Zero -or ($initial.ToInt64() -band 65535) -eq 0x0411 -or -not $layouts.Count) {
        throw 'Expected an initial non-Japanese keyboard and an available Japanese layout.'
    }
    $japanese = $layouts[0]
    $result.initialLayout = $initial.ToInt64()
    $result.japaneseLayout = $japanese.ToInt64()
    $result.enabledTsf = @([IfwQaIme.Native]::JapaneseProfiles() | Where-Object { $_.Flags -band 2 }).Count
    $result.immIme = [IfwQaIme.Native]::ImmIsIME($japanese)
    if (-not ($result.enabledTsf -or $result.immIme)) { throw 'No Japanese input service is enabled.' }
    try {
        $result.phase = 'layout'
        Select-Layout $japanese
        $null = Wait-Album $seed -Focused
        Send-Gesture 'end'
        $result.phase = 'preedit'
        foreach ($gesture in @('ime-on','alt-backquote')) {
            Send-Gesture $gesture
            Start-Sleep -Milliseconds 220
            Send-Gesture 'a'
            $seen = Wait-Album $text -Focused -AllowLiteral
            if ($seen -ceq $text) { break }
            if ($gesture -ne 'ime-on') { throw 'Only literal Latin input was observed.' }
            Send-Gesture 'backspace'
            $null = Wait-Album $seed -Focused
        }
        $result.observations += $seen
        $result.phase = 'cancel'
        Send-Gesture 'escape'
        $twoKeys = Test-SecondEscape $result.reference $result.gestures $result.japaneseLayout
        $after = Wait-Album $seed -Focused -AllowPending:$twoKeys
        if ($twoKeys -and $after -ceq $text) {
            Send-Gesture 'escape' -RequirePending
            $after = Wait-Album $seed -Focused
        }
        $result.observations += $after
        $result.phase = 'repeat'
        Send-Gesture 'a'
        $result.observations += Wait-Album $text -Focused
        $result.phase = 'commit'
        Send-Gesture 'enter'
        Start-Sleep -Milliseconds 300
        $result.observations += Wait-Album $text
    } finally {
        Select-Layout $initial
        $result.finalLayout = [IfwQaIme.Native]::GetKeyboardLayout($thread).ToInt64()
        $result.layoutRestored = $result.finalLayout -eq $result.initialLayout
    }
}

function Visit-Editor([bool]$Reopen) {
    $result.phase = if ($Reopen) { 'reopen' } else { 'launch' }
    $app = Start-Editor (Join-Path $area 'profile')
    try {
        $held = $app.Handle
        $null = Wait-Label $app @('0 failed')
        $window = $app.MainWindowHandle
        $result.windows += [ordered]@{pid=$app.Id; hwnd=$window.ToInt64()}
        Press-Control 'Stop watching'
        $null = Wait-Label $app @('Watching stopped')
        Click-Label $app @('Folders')
        $null = Wait-Label $app @($result.field) -Exact
        if ($Reopen) {
            $result.observations += Wait-Album $text
        } else {
            Observe-Composition
            $result.phase = 'save'
            Press-Control 'Save changes'
            $null = Wait-Label $app @('Configuration saved') -Exact
        }
        Press-Control 'Quit'
        $code = [NativeEditor]::ExitCode($held,15000)
        if ($code -ne 0) { throw 'Ordinary editor Quit failed.' }
        $result.quitCodes += $code
    } finally {
        try {
            if (-not $app.HasExited) { $app.Kill() }
            $result.editorStopped = $app.WaitForExit(8000)
        } finally { $app.Dispose() }
    }
}

try {
    $result.windows = @()
    $original = Get-WinUserLanguageList
    $result.originalLanguages = @($original | ForEach-Object LanguageTag)
    if (@(Get-IfwJapaneseLanguage $original).Count) { throw 'The fresh test account already has Japanese configured.' }
    Invoke-IfwJapaneseLanguage $original $result {
        $result.phase = 'reference'
        Compare-NativeEscape
        if (-not $result.reference.layoutRestored) { throw 'The reference keyboard layout was not restored.' }
        Visit-Editor $false
    }
    if (-not $result.languageListRestored -or -not $result.layoutRestored) { throw 'Keyboard restoration failed.' }
    Visit-Editor $true
    $result.status = 'passed'
} catch {
    $result.failureLine = $_.InvocationInfo.ScriptLineNumber
    $result.failureType = $_.Exception.GetType().Name
    throw
} finally {
    [NativeEditor]::Restore($cursor)
    $null = [NativeEditor]::SetThreadDpiAwarenessContext($prior)
    [IO.File]::WriteAllText((Join-Path $area 'ui.json'),($result | ConvertTo-Json -Depth 6 -Compress),[Text.UTF8Encoding]::new($false))
}

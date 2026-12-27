from copy import deepcopy
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from private_selection import TARGET, select_build, verify_selection, verify_trace, window_lifetime
from test_private_source import NAME, console


class PrivateSelectionTests(unittest.TestCase):
    def test_current_and_archived_subject_use_the_verified_profile(self):
        baseline = dict(binarySha256="ab" * 32, target=TARGET, receiptSha256="cd" * 32)
        retained = dict(baseline, rendererProfile="ordinary-arm64-dx12", windowLifetime="retained")
        original = dict(binarySha256="ef" * 32, target=TARGET, currentReceiptSha256=baseline["receiptSha256"])
        for current, lifetime in ((baseline, "teardown"), (retained, "retained")):
            self.assertEqual(window_lifetime(select_build(current, current["binarySha256"])), lifetime)
            replay = select_build(current, original["binarySha256"], original)
            self.assertEqual(window_lifetime(replay), lifetime)
            self.assertEqual(replay["binarySha256"], original["binarySha256"])
        for current, digest, archive in (
                (dict(baseline, windowLifetime="retained"), baseline["binarySha256"], None),
                (retained, baseline["binarySha256"], original),
                (retained, original["binarySha256"], dict(original, currentReceiptSha256="00" * 32)),
                (baseline, original["binarySha256"], dict(original, windowLifetime="retained"))):
            with self.assertRaises(ValueError):
                select_build(current, digest, archive)

    def test_original_process_logs_require_the_selected_device_lifetime(self):
        field = dict(primaryPid=6092, secondaryPid=1088, reopenedHwnd=786906)
        secondary = "LAUNCHER_FOREGROUND_GRANT server=6092 state=granted\nLAUNCHER_SECONDARY server=6092\n"
        start = ("LAUNCHER_PRIMARY pid=6092\nREADY Visible Available\nGRAPHICS_ATTEMPT generation=1 policy=preferred\n"
                 "GRAPHICS_READY generation=1\nADAPTER Dx12 Cpu Microsoft Basic Render Driver\n")
        opened = "LAUNCHER_OPEN client=1088\n"
        end = ("WINDOW_FOREGROUND_REQUEST pid=6092 hwnd=786906 accepted=true\nWINDOW_RELEASED passes=72\n"
               "CONTROL_READER_STOPPED\nDRAINED passes=72\n")
        old = start + "WINDOW_RELEASED passes=53\n" + opened + (
            "GRAPHICS_ATTEMPT generation=2 policy=preferred\nGRAPHICS_READY generation=2\n"
            "ADAPTER Dx12 Cpu Microsoft Basic Render Driver\n") + end
        kept = start + "WINDOW_HIDDEN\n" + opened + end
        verify_trace(old, secondary, field, "teardown")
        verify_trace(kept, secondary, field, "retained")
        for primary, other, lifetime in (
                (kept, secondary, "teardown"), (old, secondary, "retained"),
                (kept.replace(opened, opened + "GRAPHICS_READY generation=2\n"), secondary, "retained"),
                (kept.replace(opened, "GRAPHICS_LOST generation=1 reason=Destroyed\n" + opened), secondary, "retained"),
                (kept.replace(opened, "WINDOW_RELEASED passes=53\n" + opened), secondary, "retained"),
                (kept.replace("WINDOW_HIDDEN\n" + opened, opened + "WINDOW_HIDDEN\n"), secondary, "retained"),
                (kept.replace("hwnd=786906", "hwnd=42"), secondary, "retained"),
                (kept.replace("DRAINED passes=72", ""), secondary, "retained"),
                (kept, secondary.replace("granted", "denied"), "retained")):
            with self.assertRaises(ValueError):
                verify_trace(primary, other, field, lifetime)

    def test_powershell_file_with_implicit_qa_root_reaches_the_host_guard(self):
        shell = shutil.which("powershell.exe") if os.name == "nt" else shutil.which("pwsh")
        if not shell:
            self.skipTest("PowerShell is required for the direct observer entry point")
        script = Path(__file__).resolve().parents[1] / "windows-text/reopen-selection.ps1"
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "absent"
            child = subprocess.run([shell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
                                    "-File", str(script), "-Binary", "unused.exe", "-OutputDirectory", str(output)],
                                   cwd=temp, capture_output=True, text=True, timeout=30,
                                   env={**os.environ, "COMPUTERNAME": "outside-fixture", "NO_COLOR": "1"})
            self.assertNotEqual(child.returncode, 0)
            self.assertIn("Select the local disposable x64 Windows console", child.stderr)
            self.assertFalse(output.exists())

    def test_focus_direction_origin_and_return_desktop_are_required(self):
        session = dict(workerPid=10, workerExit=0, jobClosed=True, beforeSwitch=console("Default"),
                       returnedDesktop=console("Default"), created=dict(requested=NAME, actual=NAME),
                       afterSwitch=console(NAME), switchToFixture=True,
                       cleanup=dict(inputAfterRestore="Default", switchBack=True, namedClosed=True,
                                    originalHandleClosed=True), build=dict(binarySha256="ab" * 32))
        worker = dict(pid=10, before=console(NAME), after=console(NAME), exit=0, hiddenWindowDestroyed=True,
                      profileRemoved=True, transport=dict(status="observed", code=0, transport="console"))
        field = dict(status="passed", observerDesktop=NAME, binarySha256="AB" * 32, primaryPid=92, secondaryPid=95,
                     firstHwnd=24, reopenedHwnd=61, profileRemoved=True, closedAlive=True, primaryExit=0, secondaryExit=0,
                     closedWindow=dict(hwnd=24, exists=False, visible=False, tid=0, pid=0), windowLifetime="teardown")
        initial = "Grüße – Sommer.jpg"
        stages = field["stages"] = {}
        for stage, hwnd, value, index, selected in (
                ("beforeClose", 24, initial, 2, "üße"), ("afterReopen", 61, initial, 2, "üße"),
                ("afterShiftLeft", 61, initial, 1, "rüße"), ("afterReplacement", 61, "Gx – Sommer.jpg", 2, "")):
            stages[stage] = dict(pid=92, hwnd=hwnd, foregroundHwnd=hwnd, inputDesktop=True, focusedElementMatches=True,
                                 hasKeyboardFocus=True, foreground=True, value=value, document=value,
                                 selection=dict(start=index, text=selected))
        verify_selection(session, worker, field, NAME)
        for stage, key, wrong in (("afterReopen", "hasKeyboardFocus", False), ("afterReopen", "foregroundHwnd", 24),
                                  ("afterShiftLeft", "selection", {"start": 2, "text": "üß"}),
                                  ("afterReplacement", "document", initial), ("afterReplacement", "pid", 95)):
            with self.subTest(stage=stage, key=key):
                broken = deepcopy(field)
                broken["stages"][stage][key] = wrong
                with self.assertRaises(ValueError):
                    verify_selection(session, worker, broken, NAME)
        with self.assertRaises(ValueError):
            verify_selection({**session, "returnedDesktop": console(NAME)}, worker, field, NAME)
        with self.assertRaises(ValueError):
            verify_selection(session, {**worker, "transport": {"status": "observed", "code": 2, "transport": "RDP"}},
                             field, NAME)
        kept = deepcopy(field)
        kept.update(windowLifetime="retained", firstHwnd=61, closedWindow=dict(hwnd=61, exists=True, visible=False,
                                                                             tid=109, pid=92))
        kept["stages"]["beforeClose"].update(hwnd=61, foregroundHwnd=61)
        build = dict(session["build"], rendererProfile="ordinary-arm64-dx12", windowLifetime="retained")
        retained_session = dict(session, build=build)
        verify_selection(retained_session, worker, kept, NAME)
        for key, value in (("visible", True), ("exists", False), ("pid", 95), ("tid", 0), ("hwnd", 24)):
            with self.subTest(key=key), self.assertRaises(ValueError):
                altered = dict(kept["closedWindow"], **{key: value})
                verify_selection(retained_session, worker, dict(kept, closedWindow=altered), NAME)
        with self.assertRaises(ValueError):
            verify_selection(retained_session, worker, dict(kept, reopenedHwnd=79), NAME)
        with self.assertRaises(ValueError):
            verify_selection(session, worker, kept, NAME)

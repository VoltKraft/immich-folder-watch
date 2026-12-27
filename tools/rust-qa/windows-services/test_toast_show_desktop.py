"""Exercise the guarded public Shell switch without acting on a real desktop."""
from copy import deepcopy
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import toast_show_desktop as d


def window(hwnd, pid, cls, image, rect):
    return dict(hwnd=hex(hwnd), tid=pid + 1, pid=pid, rect=rect, executable=image, **{"class": cls})


def fixture():
    screen, taskbar = [0, 0, 1024, 768], [0, 720, 1024, 768]
    app = window(91, 8, "Windows.UI.Core.CoreWindow", "WWAHost.exe", screen)
    shell = window(41, 10, "Progman", "explorer.exe", screen)
    bar = window(53, 10, "Shell_TrayWnd", "explorer.exe", taskbar)
    ctx = dict(windowStation="WinSta0", stationVisible=True, session=2, activeConsoleSession=2, threadDesktop="Default",
               inputDesktop="Default", threadReceivesInput=True, inputObjectReceivesInput=True,
               wts=dict(session=2, connectionState=0, lockFlags=1))
    host = dict(verified=True, taskbar_session=2, taskbar_pid=10, shell_pid=10, taskbar_tid=11, shell_tid=11,
                taskbar_creation=123, taskbar_desktop="Default", shell_hwnd=41, taskbar_hwnd=53, context=ctx)
    def row(tick, expose):
        return dict(shell=deepcopy(host), application=app.copy(), appCreation=456, appSession=2, systemApp=True, appIconic=False,
                    foreground=shell if expose else app, screen=screen, stable=True, points=[[512, 384], [512, 744]],
                    hits=[shell, bar] if expose else [app, app], state=dict(hresult=0, state=5 if expose else 7,
                                                                         beginQpc=tick, endQpc=tick+1))
    report = dict(before=row(12, False), showIntent=row(15, False), afterShow=row(20, True), senderEligibility=row(22, True), beforeRestore=row(55, True), restoreIntent=row(60, True),
                  afterRestore=row(70, False), venue=dict(session=2))
    wait = dict(session=2, samples=[dict(windows=dict(endQpc=10, foreground=dict(sameOwner=True, window=app, session=2),
                                                    shell=dict(sameOwner=True, window=shell, session=2)))])
    return report, wait, row(30, True)


class ShowDesktopTests(unittest.TestCase):
    def test_workflow_entry_imports_with_only_the_script_directory(self):
        script = Path(d.__file__).resolve()
        env = {name: value for name, value in os.environ.items() if not name.startswith("PYTHON")}
        with tempfile.TemporaryDirectory() as cwd:
            result = subprocess.run([sys.executable, "-B", str(script), "--help"], cwd=cwd, env=env,
                                    capture_output=True, text=True, check=True)
        self.assertIn("--restore", result.stdout)

    def test_positive_and_replay_refusals(self):
        report, wait, launch = fixture()
        with tempfile.TemporaryDirectory() as area:
            path = Path(area) / "transition.json"
            def verify(value):
                d.save(path, value)
                d.verify(path, {"session": 2}, [launch], wait, (1000, 40, 43))

            verify(report)
            minimized = deepcopy(report)
            for phase in ("afterShow", "senderEligibility", "beforeRestore", "restoreIntent"):
                minimized[phase]["application"]["rect"] = [-32000, -32000, -31840, -31972]
                minimized[phase]["appIconic"] = True
            verify(minimized)
            for phase in ("afterShow", "restoreIntent"):
                ambiguous = deepcopy(minimized)
                ambiguous[phase]["appIconic"] = False
                with self.subTest(phase=phase), self.assertRaises(ValueError):
                    verify(ambiguous)
            for key, replacement in (("hwnd", "0x1234"), ("pid", 999), ("tid", 9999),
                                     ("class", "OtherWindow"), ("executable", "explorer.exe")):
                impostor = deepcopy(minimized)
                impostor["restoreIntent"]["application"][key] = replacement
                with self.subTest(key=key), self.assertRaises(ValueError):
                    verify(impostor)
            minimized["afterShow"]["state"]["state"] = 7
            minimized["afterRestore"]["state"]["state"] = 5
            verify(minimized)
            for phase, key, change in [
                    ("showIntent", "appCreation", 812), ("afterShow", "stable", False),
                    ("afterShow", "hits", [report["before"]["application"]] * 2),
                    ("beforeRestore", "foreground", window(234, 500, "OtherFrame", "other.exe", [1, 1, 10, 10])),
                    ("afterRestore", "appIconic", True), ("afterRestore", "foreground", launch["foreground"]), ("afterRestore", "systemApp", False)]:
                changed = deepcopy(report)
                changed[phase][key] = change
                with self.subTest(phase=phase, key=key), self.assertRaises(ValueError):
                    verify(changed)
            with self.assertRaises(ValueError):
                verify({**report, "restoreIntent": launch})
            replaced = deepcopy(wait)
            replaced["samples"][-1]["windows"]["shell"]["window"]["hwnd"] = "0x1123"
            self.assertFalse(d.from_wait(report["before"], replaced))

    def test_restore_never_retoggles_a_returned_or_foreign_desktop(self):
        record, _, _ = fixture()
        before = record["before"]
        with tempfile.TemporaryDirectory() as area:
            file = Path(area) / "transition.json"
            for sample, initial, toggles, fails in [(before, {"showIntent": before}, [], False),
                    (record["afterShow"], {}, [], False),
                    ({**record["afterShow"], "appCreation": 999}, {"showIntent": before}, [], True),
                    (record["afterShow"], {"showIntent": before, "restoreIntent": record["afterShow"]}, [], True)]:
                d.save(file, dict(venue=record["venue"], before=before, **initial))
                sent = []
                with patch.object(d, "location", return_value=file), patch.object(d, "invoke", side_effect=sent.append), \
                     patch.object(d, "venue", return_value=(record["venue"], lambda original: sample)), \
                     patch.object(d, "poll", side_effect=lambda read, classify: read()):
                    if fails:
                        with self.assertRaises(ValueError):
                            d.restore()
                    else:
                        d.restore()
                self.assertEqual(sent, toggles)

    def test_unavailable_sender_state_and_duplicate_intent_refuse(self):
        report, _, launch = fixture()
        self.assertFalse(d.eligible({**launch, "state": {"state": 7, "hresult": 0}}, report["before"]))
        self.assertFalse(d.eligible({**launch, "state": {"state": 5, "hresult": -1}}, report["before"]))
        with tempfile.TemporaryDirectory() as area:
            file = Path(area) / "transition.json"
            d.save(file, report)
            with patch.object(d, "location", return_value=file), \
                 patch.object(d, "venue", return_value=(report["venue"], lambda original: report["before"])), \
                 self.assertRaises(ValueError):
                d.arm("show")

    def test_only_one_native_toggle_can_claim_each_run_bound_action(self):
        report, _, _ = fixture()
        native = {**report["venue"], "head": "a" * 40}
        original = report["before"]
        with tempfile.TemporaryDirectory() as area:
            file = Path(area) / "transition.json"
            def reset_report():
                d.save(file, dict(venue=native, before=original))
            reset_report()
            with patch.object(d, "location", return_value=file), \
                 patch.object(d, "venue", return_value=(native, lambda expected: original)):
                d.arm("show")
                self.assertEqual((file.parent / "show.permit").read_text().strip(), native["head"])
                # Replaying the previous record cannot reacquire the single action permit.
                reset_report()
                with self.assertRaises(FileExistsError):
                    d.arm("show")

    def test_minimized_original_is_restored_after_show_leaves_notification_state_unchanged(self):
        record, wait, _ = fixture()
        native = {**record["venue"], "head": "b" * 40}
        original = record["before"]
        desktop = deepcopy(record["afterShow"])
        desktop.update(appIconic=True, state={**desktop["state"], "state": 7})
        desktop["application"]["rect"] = [-32000, -32000, -31840, -31972]
        current = original
        actions = []
        def toggle(action):
            nonlocal current
            d.arm(action)
            actions.append(action)
            current = desktop if action == "show" else original
        def sample_once(read, classify):
            row = read()
            return row if classify(row) else {**row, "stable": False}
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            wait_path = base / ("toast-eligibility-" + d.e.ARM) / "wait.json"
            wait_path.parent.mkdir()
            d.save(wait_path, {**native, **wait})
            with patch.object(d.e, "ART", base), patch.object(d.e, "completed_wait", return_value=True), \
                 patch.object(d, "venue", return_value=(native, lambda prior=None: current)), \
                 patch.object(d, "poll", side_effect=sample_once), patch.object(d, "invoke", side_effect=toggle):
                with self.assertRaisesRegex(ValueError, "notification eligibility"):
                    d.show()
                d.restore()
                saved = d.load_current(d.location(), native)
            self.assertEqual(actions, ["show", "restore"])
            for phase in ("afterShow", "beforeRestore", "restoreIntent"):
                self.assertEqual(d.surface(saved[phase], original), "desktop", phase)
                self.assertEqual(saved[phase]["state"]["state"], 7)
            self.assertFalse(d.eligible(saved["senderEligibility"], original))
            self.assertEqual(d.surface(saved["afterRestore"], original), "covered")

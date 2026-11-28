"""Exercise the independent QPC, file coverage, compiler and ZIP boundaries."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import performance_replay as replay


def window_row():
    requests = [dict(action=("close", "reopen")[i%2], hwnd=7, issuedQpc=100+i*30, responseQpc=105+i*30)
                for i in range(20)]
    return dict(metrics={"startup_ms": 100.0}, idleVisibilityMs={"close":[50.0]*8,"reopen":[50.0]*8},
                windowTiming=dict(pid=21, creation100ns=42, initialHwnd=7, frequency=100, startupQpc=[30,40], requests=requests),
                controls={"wholeProcessTree":{"21":{"image":"ImmichFolderWatch.exe","creation100ns":42}}})


class PerformanceReplayTests(unittest.TestCase):
    def test_duplicate_windows_archive_member_is_ambiguous(self):
        with ZipFile(BytesIO(), "w") as archive:
            archive.writestr("observations/run.log", b"one")
            archive.writestr("observations\\run.log", b"two")
            with self.assertRaisesRegex(ValueError, "Ambiguous"):
                replay.GuestFiles(archive)

    def test_recorded_native_request_and_startup_clocks(self):
        row = window_row()
        values, limitations = replay.timing(row, "wpf", "teardown", 100, True)
        self.assertEqual(values, dict(startup_ms=100,idle_close_p95_ms=50,idle_reopen_p95_ms=50))
        self.assertEqual(limitations, [])
        for kind in ("pid-creation", "clock", "hwnd", "measure", "missing"):
            bad = deepcopy(row)
            if kind == "pid-creation":
                bad["windowTiming"]["creation100ns"] += 1
            elif kind == "clock":
                bad["windowTiming"]["requests"][5]["issuedQpc"] = 1
            elif kind == "hwnd":
                bad["windowTiming"]["requests"][2]["hwnd"] = 42
            elif kind == "measure":
                bad["idleVisibilityMs"]["close"][0] += 1
            else:
                del bad["windowTiming"]
            with self.subTest(kind=kind), self.assertRaises(ValueError):
                replay.timing(bad, "wpf", "teardown", 100, True)

    def test_early_wpf_subject_discloses_both_missing_raw_clocks(self):
        row = window_row()
        del row["windowTiming"]
        values, limits = replay.timing(row, "wpf", "teardown", 100, False)
        self.assertEqual(values["startup_ms"], 100)
        self.assertEqual(len(limits), 2)
        with self.assertRaises(ValueError):
            replay.timing(row, "wpf", "teardown", 100, True)

    def test_only_teardown_can_replace_the_window_on_a_normal_reopen(self):
        row = window_row()
        row["controls"]["wholeProcessTree"]["21"]["image"] = "native-gui-assessment.exe"
        requests = row["windowTiming"]["requests"]
        requests[1]["hwnd"] = requests[2]["hwnd"] = 99
        replay.timing(row, "rust", "teardown", 100, True)
        with self.assertRaisesRegex(ValueError, "visibility request"):
            replay.timing(row, "rust", "retained", 100, True)

    def test_space_or_provider_refusal_keeps_the_scan_unprepared(self):
        facts = dict(etw={"files": dict(scanEnabled=False, admitted=True, freeBytes=3 * 1024**3)},
                     workload=dict(directories=0, files=0, fileBytes=0, scanPrepared=False))
        replay.check_workload(facts)
        facts["etw"]["files"]["freeBytes"] = 4 * 1024**3
        with self.assertRaisesRegex(ValueError, "admission and space"):
            replay.check_workload(facts)
        facts["etw"]["files"]["admitted"] = False
        replay.check_workload(facts)

    def test_wrong_input_digest_refuses_before_historical_verifier(self):
        from types import SimpleNamespace
        with TemporaryDirectory() as temp:
            path = Path(temp) / "archive"
            path.write_bytes(b"original")
            args = SimpleNamespace(desktop=path, desktop_sha256="0"*64, tray=path, tray_sha256="0"*64)
            with patch.object(replay, "original_revision") as history:
                with self.assertRaisesRegex(ValueError, "ZIP SHA-256"):
                    replay.historical_inputs(args, "a"*40, {})
                history.assert_not_called()

    def test_scan_requires_both_original_directory_sweeps(self):
        class Files:
            def json(self, _):
                return dict(guiPid=1,inventoryPid=2,frequency=100,requests=[],firstCompleteQpc=5,secondCompleteQpc=15)

            def text(self, _):
                return "READY 2 rust\nD 0 0 2 1000\nB 0 2 3 1\nCOUNTS 400000 400000 0 0 0 0 0 0\nCOMPLETE\n"

        record = dict(guiPid=1,inventoryPid=2,inventoryCreation100ns=1,allRequests=[],unchangedWorker=True,
                      completedPasses=2,rootWindowEvents={"show":6,"hide":6},decodedEtlBytes=55,decodedEtlSha256="a"*64)
        with self.assertRaisesRegex(ValueError, "100,000"):
            replay.scan_result(Files(), "rust-1", record, "rust", 100, "teardown")

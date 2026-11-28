"""Exercise the independent QPC, file coverage, compiler and ZIP boundaries."""
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import runpy
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import performance_replay as replay
from performance_scan_frames import scan_delivery


def window_row():
    requests = [dict(action=("close", "reopen")[i%2], hwnd=7, issuedQpc=100+i*30, responseQpc=105+i*30)
                for i in range(20)]
    return dict(metrics={"startup_ms": 100.0}, idleVisibilityMs={"close":[50.0]*8,"reopen":[50.0]*8},
                windowTiming=dict(pid=21, creation100ns=42, initialHwnd=7, frequency=100, startupQpc=[30,40], requests=requests),
                controls={"wholeProcessTree":{"21":{"image":"ImmichFolderWatch.exe","creation100ns":42}}})


class PerformanceReplayTests(unittest.TestCase):
    def scan_frames(self, lifetime, *, changes=(), skip_work=None):
        _, frames, metrics, _, _ = replay.modules()
        fixture = runpy.run_path(str(replay.QA / "windows-performance/test_cpu_frames.py"))
        requests = []
        for i, issued in enumerate((100, 200, 300, 400)):
            gen = 1 if lifetime == "retained" else (i+1)//2+1
            requests.append(dict(action=("close", "reopen")[i%2], hwnd=fixture["sample"](gen)["hwnd"],
                                 issuedQpc=issued, responseQpc=issued+5))
        lines = []
        for i in range(1 if lifetime == "retained" else 3):
            gen = i+1
            lines.append(f"GRAPHICS_ATTEMPT generation={gen} policy=preferred")
            if lifetime == "retained":
                lines.append("GRAPHICS_MEMORY generation=1 hint=MemoryUsage")
            lines.extend([frames.MODE, f"GRAPHICS_READY generation={gen}", frames.ADAPTER])
            # The first reopen paints before the observer polls the HWND, then again after it.
            ticks = (90,202,212,410) if lifetime == "retained" else ((90,), (202,212), (410,))[i]
            for seq, tick in enumerate(ticks, 1):
                lines.extend(fixture["frame"](gen, tick, seq=seq, index=seq))
            lines.extend([f"GDI_PRESENT_END frames={len(ticks)} partial=0", "WINDOW_RELEASED passes=2"])
        log = "\n".join([*lines, "DRAINED passes=2"])
        for original, replacement in changes:
            log = log.replace(original, replacement, 1)
        trace = "\n".join(f"B 0 {i} {i+10} 32" for i in range(50, 501, 10)
                          if skip_work is None or not skip_work[0] <= i < skip_work[1])
        meta = dict(guiPid=410, frequency=100, requests=requests)
        return scan_delivery(log, trace, meta, requests, lifetime, frames, metrics)

    def test_scanning_mesh_delivery_is_bounded_by_real_next_close_for_both_policies(self):
        for policy in ("retained", "teardown"):
            with self.subTest(policy=policy):
                proof = self.scan_frames(policy)
                self.assertEqual((proof["eligibleReopens"], proof["withNextClose"]), (2,1))
                self.assertEqual(proof["firstTransferAfterRequest"], dict(count=1,p95Ms=30))
                self.assertEqual(proof["firstTransferAfterObservedVisible"], dict(count=1,p95Ms=130))
                self.assertEqual(proof["fullMeshTransfers"], 2)
                self.assertEqual(proof["fullMeshTransfersBeforeNextClose"], 2)
                self.assertEqual(proof["fileQualifiedFullMeshTransfers"], 2)
                self.assertEqual(proof["firstTransferStartedBeforeVisible"], 1)
                self.assertEqual(proof["reportedExtents"], [(640,400)])

    def test_scan_rejects_foreign_gdi_and_unverified_file_clock(self):
        with self.assertRaisesRegex(ValueError, "match|Foreign"):
            self.scan_frames("retained", changes=[("hwnd=901 tid=411 start=", "hwnd=902 tid=411 start=")])
        with self.assertRaisesRegex(ValueError, "file activity"):
            self.scan_frames("teardown", skip_work=(150,290))
        with self.assertRaisesRegex(ValueError, "CPU frame|flushed CPU"):
            self.scan_frames("teardown", changes=[("flushed=1","flushed=0")])

    def test_clear_or_file_inactive_transfer_cannot_supply_a_frame(self):
        original = "end=203 width=640 height=400 meshes=1 vertices=3 indices=3"
        clear = self.scan_frames("teardown", changes=[
            (original, "end=203 width=640 height=400 meshes=0 vertices=0 indices=0")])
        self.assertEqual(clear["fullMeshTransfers"], 1)
        self.assertEqual(clear["fullMeshTransfersBeforeNextClose"], 1)
        self.assertEqual(clear["firstTransferAfterRequest"], dict(count=1,p95Ms=130))
        inactive = self.scan_frames("retained", skip_work=(210,290))
        self.assertEqual(inactive["fullMeshTransfers"], 1)
        self.assertEqual(inactive["fullMeshTransfersBeforeNextClose"], 2)
        self.assertEqual(inactive["firstTransferAfterObservedVisible"], dict(count=0,p95Ms=None))

    def test_complete_frames_outside_the_file_clock_window_keep_their_own_count(self):
        _, frames, metrics, _, _ = replay.modules()
        # Clocks of the three consecutive flushed frames in rust-1 of the 6eb3a12 guest trial.
        hwnd, pid = 983654, 3656
        requests = [dict(action=action, issuedQpc=issued, responseQpc=seen, hwnd=hwnd) for action, issued, seen in (
            ("close", 18037831989, 18038096234), ("reopen", 18038781930, 18038849631),
            ("close", 18040270408, 18040439945))]
        spans = [(18039350569, 18039370833, 18039370834, 18039383928),
                 (18039408176, 18039417559, 18039417560, 18039424147),
                 (18039442274, 18039451922, 18039451923, 18039457180)]
        lines = ["GRAPHICS_ATTEMPT generation=1 policy=preferred", "GRAPHICS_MEMORY generation=1 hint=MemoryUsage",
                 frames.MODE, "GRAPHICS_READY generation=1", frames.ADAPTER]
        for number, (begin, raster, start, end) in enumerate(spans, 1):
            timing = f"start={start} end={end} width=640 height=400"
            lines.extend((f"GDI_PRESENT frame={number} hwnd={hwnd} tid=1416 {timing} lines=400",
                          f"CPU_FRAME seq={number} pid={pid} hwnd={hwnd} tid=1416 begin={begin} rasterEnd={raster} "
                          f"{timing} meshes=4 vertices=384 indices=1224 sets=0 frees=0 lines=400 flushed=1"))
        log = "\n".join([*lines, "GDI_PRESENT_END frames=3 partial=0", "WINDOW_RELEASED passes=4", "DRAINED passes=4"])
        meta = dict(guiPid=pid, requests=requests, frequency=10_000_000)
        proof = scan_delivery(log, "B 0 18034079801 18043286667 32", meta, [requests[1]], "retained", frames, metrics)
        window, = proof["windows"]
        self.assertEqual((proof["fullMeshTransfersBeforeNextClose"], window["fullTransfersBeforeNextClose"]), (3, 3))
        self.assertEqual((proof["fileQualifiedFullMeshTransfers"], window["fileQualifiedFullTransfers"]), (0, 0))
        self.assertEqual((proof["fullMeshTransfers"], window["fullTransfers"]), (0, 0))
        self.assertIsNone(window["firstAfterVisible"])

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

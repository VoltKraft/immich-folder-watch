"""Exercise ordinary-root painter reconstruction with an independent clock and native window samples."""
from copy import deepcopy
import unittest

import cpu_frames as cpu

PID, HZ = 410, 100
ETW = "READY\nQPC 410 100\nCOMPLETE\n"


def sample(gen):
    # Reuse a numeric HWND in a later generation, as Windows may do after destruction.
    return dict(pid=PID, tid=411, hwnd=900 + gen % 3, width=640, height=400)


def frame(gen, tick, *, index=1, full=True, rows=400, mesh=True, seq=1):
    hwnd = sample(gen)["hwnd"]
    shape = f"hwnd={hwnd} tid=411"
    timing = f"start={tick} end={tick+1} width=640 height=400"
    return [f"GDI_{'PRESENT' if full else 'PARTIAL'} frame={index} {shape} {timing} lines={rows}",
            f"CPU_FRAME seq={seq} pid=410 {shape} begin={tick-2} rasterEnd={tick-1} {timing} "
            f"meshes={int(mesh)} vertices={3 if mesh else 0} indices={3 if mesh else 0} sets=0 frees=0 lines={rows} flushed=1"]


def trial():
    requests = []
    def pair(gen, close, reopen):
        requests.extend([dict(action="close", issuedQpc=close, responseQpc=close+5, root=sample(gen)),
                         dict(action="reopen", issuedQpc=reopen, responseQpc=reopen+5, root=sample(gen+1))])
    pair(1, 150, 180)
    pair(2, 1820, 3710)
    for i in range(cpu.SWITCHES):
        pair(i+3, 3810+i*40, 3830+i*40)
    w = dict(initial=sample(1), pid=PID, frequency=HZ, startupQpc=[100, 110], requests=requests,
             spans=dict(visible=[300, 1800], hidden=[2200, 3700]), controls=[[180, 270], [3710, 3795]])
    logs = []
    for gen, visible in enumerate([110]+[q["responseQpc"] for q in requests if q["action"]=="reopen"], 1):
        logs.extend([f"GRAPHICS_ATTEMPT generation={gen} policy=preferred", cpu.MODE,
                     f"GRAPHICS_READY generation={gen}", cpu.ADAPTER, *frame(gen, visible+6),
                     "GDI_PRESENT_END frames=1 partial=0", f"WINDOW_RELEASED passes={gen*2}"])
    return "\n".join([*logs, f"DRAINED passes={gen*2}"])+"\n", w


class OrdinaryCpuFrameTests(unittest.TestCase):
    def setUp(self):
        self.log, self.windows = trial()

    def observe(self, text=None, windows=None, etw=ETW):
        return cpu.idle_counts(self.log if text is None else text, self.windows if windows is None else windows, etw)

    def test_idle_zero_has_two_complete_reopen_controls_and_new_device_for_each_root(self):
        rates, evidence = self.observe()
        self.assertEqual(rates, dict(visible_present_per_second=0, hidden_present_per_second=0))
        self.assertEqual(evidence["reopenControls"], [1, 1])
        self.assertEqual(len(evidence["generations"]), 11)
        self.assertEqual(evidence["generations"][0]["root"], evidence["generations"][3]["root"])
        self.assertEqual(evidence["generations"][3]["firstFullBlitQpc"], [3841, 3842])

    def test_visible_partial_zero_line_and_clear_only_calls_are_counted(self):
        end = "GDI_PRESENT_END frames=1 partial=0\nWINDOW_RELEASED passes=4"
        replacement = [*frame(2, 450, full=False, rows=0, seq=2),
                       *frame(2, 460, index=2, mesh=False, seq=3), end.replace("partial=0","partial=1").replace("frames=1","frames=2")]
        rates, evidence = self.observe(self.log.replace(end,"\n".join(replacement)))
        self.assertEqual(rates["visible_present_per_second"], 2/15)
        self.assertEqual(evidence["idlePositiveTransfers"], dict(visible=1, hidden=0))
        self.assertEqual(evidence["generations"][1]["fullEditorFrames"], 1)

    def test_an_unpainted_short_reopen_is_recorded_but_cannot_calibrate_zero(self):
        def blank(gen, tick):
            return self.log.replace("\n".join([*frame(gen, tick),"GDI_PRESENT_END frames=1 partial=0"]),
                                    "GDI_PRESENT_END frames=0 partial=0")
        rates, result = self.observe(blank(4, 3841))
        self.assertEqual(0, result["generations"][3]["transfers"])
        self.assertIsNone(result["generations"][3]["firstFullBlitQpc"])
        self.assertEqual(0, rates["hidden_present_per_second"])
        with self.assertRaisesRegex(ValueError, "deliberate reopen"):
            self.observe(blank(2, 191))

    def test_an_incomplete_etw_trace_keeps_gdi_evidence_but_cannot_supply_both_metrics(self):
        for etw in ("ENABLE_ERROR 5\n", "READY\nTRACE_ERROR 0 1 0\n"):
            rates, evidence = self.observe(etw=etw)
            self.assertEqual(rates,{})
            self.assertFalse(evidence["etwComplete"])
            self.assertEqual(evidence["reopenControls"], [1,1])
        for etw in (ETW.replace("410","411"), ETW.replace("100","101"),
                    ETW.replace("COMPLETE","P DXGI 300\nCOMPLETE")):
            with self.assertRaisesRegex(ValueError, "ETW"):
                self.observe(etw=etw)

    def test_source_cannot_claim_the_wrong_window_or_unfinished_transfer(self):
        for before, after in (("generation=2 policy=preferred", "generation=1 policy=preferred"),
                              (cpu.ADAPTER,"ADAPTER Dx12 Cpu other"),("flushed=1", "flushed=0"),
                              ("seq=1","seq=2"),("pid=410","pid=509"),("tid=411","tid=410"),
                              ("hwnd=901","hwnd=902"),("width=640","width=641"),("lines=400","lines=200"),
                              ("vertices=3","vertices=1"),("frames=1 partial=0","frames=2 partial=0"),
                              ("WINDOW_RELEASED passes=2", "WINDOW_RELEASED unknown"),
                              ("DRAINED passes=22","")):
            with self.subTest(before=before), self.assertRaises(ValueError):
                self.observe(self.log.replace(before,after,1))

    def test_forged_reopen_bounds_and_out_of_lifetime_writes_fail(self):
        for tick in (True, 100.5, 0, -5, "100"):
            bad = deepcopy(self.windows)
            bad["startupQpc"][0] = tick
            with self.subTest(tick=tick), self.assertRaisesRegex(ValueError, "clock interval"):
                self.observe(windows=bad)
        bad = deepcopy(self.windows)
        bad["requests"][2]["root"] = sample(3)
        with self.assertRaisesRegex(ValueError, "closing root"):
            self.observe(windows=bad)
        hidden = self.log.replace("\n".join(frame(2,191)), "\n".join(frame(2,2400)))
        with self.assertRaisesRegex(ValueError, "lifetime"):
            self.observe(hidden)
        bad = deepcopy(self.windows)
        bad["controls"][1][0] += 1
        with self.assertRaisesRegex(ValueError, "intervals"):
            self.observe(windows=bad)
        with self.assertRaisesRegex(ValueError, "generations|generation"):
            self.observe(self.log.replace("WINDOW_RELEASED passes=2\n", "", 1))

    def retained_trial(self):
        windows = deepcopy(self.windows)
        for request in windows["requests"]:
            request["root"] = windows["initial"]
        records = ["GRAPHICS_ATTEMPT generation=1 policy=preferred", "GRAPHICS_MEMORY generation=1 hint=MemoryUsage",
                   cpu.MODE, "GRAPHICS_READY generation=1", cpu.ADAPTER, *frame(1, 116)]
        for i, request in enumerate(windows["requests"][1::2], 2):
            records.extend(["WINDOW_HIDDEN", *frame(1, request["responseQpc"] + 6, index=i, seq=i)])
        records.extend(["GDI_PRESENT_END frames=11 partial=0", "WINDOW_RELEASED passes=12", "DRAINED passes=12"])
        return "\n".join(records), windows

    def test_retained_root_uses_one_generation_for_ten_visible_reopens(self):
        log, windows = self.retained_trial()
        rates, evidence = cpu.idle_counts(log, windows, ETW, lifetime="retained")
        self.assertEqual(rates, dict(visible_present_per_second=0, hidden_present_per_second=0))
        self.assertEqual(evidence["generations"], [dict(generation=1, root=windows["initial"], transfers=11)])
        self.assertEqual(evidence["hiddenIntervals"], 10)
        self.assertEqual(evidence["reopenControls"], [1, 1])
        self.assertTrue(all(opening["firstFullBlitQpc"] for opening in evidence["visibility"]))
        partial, detail = cpu.idle_counts(log, windows, "START_ERROR 5\n", lifetime="retained")
        self.assertEqual(partial, {})
        self.assertFalse(detail["etwComplete"])
        with self.assertRaisesRegex(ValueError, "numbers"):
            cpu.idle_counts(log, windows, ETW)
        with self.assertRaisesRegex(ValueError, "generation"):
            cpu.idle_counts(self.log, self.windows, ETW, lifetime="retained")

    def test_retained_root_refuses_hidden_draws_new_hwnds_missing_reopens_or_device_recovery(self):
        log, windows = self.retained_trial()
        original = "\n".join(frame(1, 191, index=2, seq=2))
        for before, after in [
                (original, "\n".join(frame(1, 164, index=2, seq=2))),
                (original, "\n".join(frame(1, 182, index=2, seq=2))),
                ("WINDOW_HIDDEN", ""), (cpu.ADAPTER, "ADAPTER other"),
                ("GDI_PRESENT_END", "GRAPHICS_LOST generation=1 reason=Unknown\nGDI_PRESENT_END"),
                ("flushed=1", "flushed=0"), ("lines=400", "lines=399")]:
            with self.subTest(before=before, after=after), self.assertRaises(ValueError):
                cpu.idle_counts(log.replace(before, after, 1), windows, ETW, lifetime="retained")
        bad = deepcopy(windows)
        for idx in (1, 2):
            bad["requests"][idx]["root"] = sample(2)
        with self.assertRaisesRegex(ValueError, "replaced"):
            cpu.idle_counts(log, bad, ETW, lifetime="retained")

    def test_direct_native_visibility_can_precede_enumeration_but_must_precede_the_entire_blit(self):
        log, windows = self.retained_trial()
        rows = []
        for idx in (1, 3):
            close = windows["requests"][idx-1]["responseQpc"]
            request = windows["requests"][idx]
            tick = request["issuedQpc"]
            seq = (idx+3)//2
            replace = lambda start: "\n".join(frame(1, start, index=seq, seq=seq))
            log = log.replace(replace(request["responseQpc"]+6), replace(tick+2))
            owner = dict(hwnd=request["root"]["hwnd"], tid=411, pid=410, root=True)
            rows.append(dict(method="IsWindowVisible", callerTid=21, observerTid=22, observerPid=20,
                             ownerBefore=owner.copy(), ownerAfter=owner.copy(),
                             hiddenRead=dict(visible=False, qpc=[close+1, close+2]),
                             shownRead=dict(visible=True, qpc=[tick, tick+1])))
        with self.assertRaisesRegex(ValueError, "became visible"):
            cpu.idle_counts(log, windows, ETW, lifetime="retained")
        windows["visibilityControls"] = rows
        _, detail = cpu.idle_counts(log, windows, ETW, lifetime="retained")
        self.assertEqual(detail["reopenControls"], [1, 1])
        self.assertEqual(detail["visibility"][1]["visibleQpc"], 185)
        self.assertEqual(detail["visibility"][1]["confirmedVisibleQpc"], 181)
        for name, change in (
            ("owner", lambda row: row["ownerAfter"].update(pid=412)),
            ("hwnd", lambda row: row["ownerBefore"].update(hwnd=5)),
            ("root", lambda row: row["ownerAfter"].update(root=False)),
            ("same thread", lambda row: row.update(observerTid=21)),
            ("same process", lambda row: row.update(observerPid=410)),
            ("not hidden", lambda row: row["hiddenRead"].update(visible=True)),
            ("not shown", lambda row: row["shownRead"].update(visible=False)),
            ("old control", lambda row: row["shownRead"].update(qpc=[140,141])),
            ("blit before returned", lambda row: row["shownRead"].update(qpc=[180,183])),
            ("timeout", lambda row: row.update(error="timeout")),
        ):
            changed = deepcopy(windows)
            change(changed["visibilityControls"][0])
            with self.subTest(name=name), self.assertRaises(ValueError):
                cpu.idle_counts(log, changed, ETW, lifetime="retained")


if __name__ == "__main__":
    unittest.main()

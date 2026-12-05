"""Check local observer identity, standard-user trace admission and the timestamp of the WPF budget freeze."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import performance_guest as guest


class LocalPerformanceTests(unittest.TestCase):
    def test_original_native_helper_inputs_are_pinned_to_their_historical_source(self):
        record = guest.observer_receipt(history=True)
        self.assertEqual(guest.TARGET, record["target"])
        self.assertEqual({"present.exe", "file-observer.exe"}, set(record["observers"]))
        for facts in record["observers"].values():
            self.assertEqual(2, len(facts["sources"]))
            for name, value in facts["sources"].items():
                self.assertEqual(guest.SOURCE_DIGESTS[name], value)

    def test_isolated_python_can_load_the_same_measurement_and_gdi_observers(self):
        command = ("import runpy,sys; b=runpy.run_path(sys.argv[1]); r,n,f,*_=b['load_recorder'](); "
                   "assert r.HERE == b['QA'] / 'windows-performance'; assert f.measured_reader().gdi.FRAME")
        subprocess.run([sys.executable, "-IB", "-c", command, str(guest.HERE / "performance_guest.py")],
                       cwd=guest.ROOT, check=True)

    def test_access_denied_is_open_and_never_requests_stop_on_an_unacquired_session(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(subprocess, "CREATE_NO_WINDOW", 0, create=True), \
                patch.object(subprocess, "run", return_value=SimpleNamespace(returncode=3, stdout=b"START_ERROR 5\r\n")) as run:
            result = guest.probe_trace(Path("observer.exe"), Path(temp) / "admission", True)
            self.assertEqual({"admitted": False, "exit": 3, "output": "START_ERROR 5\r\n"}, result)
            self.assertEqual(1, run.call_count)

    def test_only_the_exact_created_session_can_be_finished_and_admitted(self):
        for present, text, admitted in ((True, "READY\nCOMPLETE\n", True),
                (False, f"READY {os.getpid()} rust\nCOMPLETE\n", True),
                (False, "READY 7 wpf\nCOMPLETE\n", False), (True, "READY\n", False)):
            with self.subTest(present=present, text=text), tempfile.TemporaryDirectory() as temp, \
                    patch.object(subprocess, "CREATE_NO_WINDOW", 0, create=True), patch.object(subprocess, "run") as execute:
                execute.side_effect = [SimpleNamespace(returncode=0, stdout=text.encode()), Mock()]
                path = Path(temp) / "probe"
                self.assertEqual(admitted, guest.probe_trace(Path("observer.exe"), path, present)["admitted"])
                start, stop = [c.args[0] for c in execute.call_args_list]
                self.assertEqual([start[0], "--stop-owned", start[2 if present else 3], start[3 if present else 2]], stop)
                self.assertEqual(path, execute.call_args_list[1].kwargs["cwd"])

    def test_three_complete_reference_trials_precede_every_candidate_and_partial_rows_survive(self):
        sys.path.insert(0, str(guest.QA / "windows-performance"))
        self.addCleanup(sys.path.remove, str(guest.QA / "windows-performance"))
        import metrics
        from native import CleanupUnconfirmed
        ticks = []
        class Offline:
            def setsockopt(self, *args): pass
            def bind(self, target):
                self.target = target
            def getsockname(self):
                return self.target[0], 54321

        @contextmanager
        def offline(*args):
            yield Offline()

        with tempfile.TemporaryDirectory() as temp, patch.object(guest.socket, "socket", offline), \
                patch.object(guest.socket, "SO_EXCLUSIVEADDRUSE", 0, create=True):
            path = Path(temp)
            guest.write(path / "inputs.json", {"synthetic": True})
            def trial(api, fixture, subject, image, present, area, endpoint, sid, machine, log, token, **kwargs):
                self.assertEqual(kwargs["window_lifetime"], "retained")
                self.assertEqual("http://127.0.0.1:54321", endpoint)
                self.assertEqual(subject == "rust", (path / "reference-budget.json").is_file())
                ticks.append(subject)
                kwargs["partial"]["metrics"]["startup_ms"] = 2 if subject == "wpf" else 3
                raise TimeoutError("later window transition")
            recorder = SimpleNamespace(load_windows_fixture=Mock(), sid=lambda: "synthetic",
                TRIALS=3, SETTLE_SECONDS=3, IDLE_SECONDS=15, budgets=metrics.budgets, summarize=metrics.summarize,
                comparison=metrics.comparison, trial=trial, CleanupUnconfirmed=CleanupUnconfirmed)
            report = {"trials": {"rust": [], "wpf": []}}
            probes = {"files": {"scanEnabled": False, "skipReason": "File ETW admission: START_ERROR 5"},
                      "present": {"admitted": False, "output": "START_ERROR 5"}}
            guest.compare_trials(recorder, Mock(), Mock(), path, SimpleNamespace(output=path), report, path,
                                 path, path, Mock(), path, "token", probes, "retained")
            self.assertEqual(ticks, ["wpf"] * 3 + ["rust"] * 3)
            self.assertEqual(["startup_ms"], [k for k,v in report["comparison"].items() if v["passed"] is True])
            self.assertEqual(10, sum(row["passed"] is None for row in report["comparison"].values()))
            budget = json.loads((path / "reference-budget.json").read_bytes())
            self.assertEqual(budget["maximums"], {"startup_ms": 12})
            self.assertIn("later window transition", report["trials"]["wpf"][1]["idleError"])


if __name__ == "__main__":
    unittest.main()

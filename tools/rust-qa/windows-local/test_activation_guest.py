from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import Mock, patch

g = runpy.run_path(str(Path(__file__).with_name("activation_guest.py")), run_name="activation_guest")
tray = g["native_tray"]
TOKEN = "3" * 32


class OrdinaryActivationTests(unittest.TestCase):
    def test_default_renderer_selection_rejects_the_historical_wait_override(self):
        original = {"WGPU_DX12_COMPILER": "Fxc", "IFW_QA_BENCHMARK": "1"}
        self.assertEqual(g["check_environment"](original), {"WGPU_DX12_COMPILER": "Fxc"})
        for key, value in (("WGPU_DX12_USE_FRAME_LATENCY_WAITABLE_OBJECT", "Wait"),
                           ("IFW_QA_GRAPHICS", "recovery"), ("WGPU_DX12_COMPILER", "Dxc")):
            with self.subTest(key=key), self.assertRaises(ValueError):
                g["check_environment"](original | {key: value})

    def test_untouched_shell_registration_only_qualifies_the_second_process_route(self):
        observed = "LAUNCHER_PRIMARY pid=18\ngui_tray.initial.add=true\ngui_tray.initial.version4=true\n"
        observed += "TRAY_BIND phase=initial pid=18 hwnd=43 id=23 shell_pid=81 shell_hwnd=51 verified=1\n"
        observed += f"TRAY_REGISTER phase=initial pid=18 hwnd=43 id=23 token={TOKEN} added=1 version4=1\n"
        observed += "gui_tray.shutdown=true\nTRAY_CLEANUP pid=18 hwnd=43 id=23 registered=1 removed=1\nDRAINED passes=8\n"
        process = Mock(pid=18)
        process.poll.return_value = 0
        probe = tray.NativeTray(Mock(), Mock(), "Default", TOKEN)
        probe.desk.owner.return_value = 0
        probe.api.wait_job_empty.return_value = True
        probe.witness = Mock(confirmed=True, markers=0)
        probe.activation_checks["initialAck"] = True
        with patch.object(tray, "shell_rect", return_value={"hresult": -1}):
            state = {}
            probe.check_drain(process, 1, observed, state, launcher_only=True)
            probe.qualify_quiet_shell(observed, state, no_host=False)
            state = {}
            probe.check_drain(process, 1, observed, state)
            with self.assertRaises(tray.Unavailable):
                probe.qualify_quiet_shell(observed, state, no_host=False)
            probe.witness.markers = 1
            probe.check_drain(process, 1, observed, state, launcher_only=True)
            with self.assertRaises(tray.Unavailable):
                probe.qualify_quiet_shell(observed, state, no_host=False)

    def test_wrong_renderer_fails_before_any_secondary_or_shell_report_is_consumed(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            for name in g["CASES"]:
                path = folder / ("resident-primary.log" if name.startswith("shell-") else name + "-primary.log")
                path.write_text("ADAPTER Dx12 Cpu Microsoft Basic Render Driver\n")
                with self.assertRaisesRegex(ValueError, "original native CPU editor"):
                    g["read_case"](folder, name, {})


if __name__ == "__main__":
    unittest.main()

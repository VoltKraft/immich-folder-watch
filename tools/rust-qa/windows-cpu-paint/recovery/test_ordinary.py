"""Bind the ordinary device loss to the original compiler evidence, console and changed HWNDs."""
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import ordinary
from test_device_recovery import fixture


class OrdinaryRecoveryTests(unittest.TestCase):
    def test_native_close_and_hidden_loss_flags_cannot_select_the_same_observation(self):
        cli = Path(ordinary.__file__)
        result = subprocess.run([sys.executable, "-IB", str(cli), "--desktop", "desktop.zip",
                                 "--desktop-sha256", "1" * 64, "--tray", "tray.zip", "--tray-sha256", "2" * 64,
                                 "--head", "3" * 40, "--output", "test", "--hidden-loss", "--close-loss"],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("not allowed with argument --hidden-loss", result.stderr)

    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.out = Path(temp.name)
        self.gui = self.out / "native-gui-assessment.exe"
        self.worker = self.out / ordinary.recovery.WORKER
        self.args = SimpleNamespace(tray=self.out / "tray.zip", tray_sha256="1" * 64,
                                    desktop=self.out / "gui.zip", desktop_sha256="2" * 64, head="3" * 40)
        self.receipt = dict(windowLifetime="retained", desktopArchiveSha256=self.args.desktop_sha256,
                            trayArchiveSha256=self.args.tray_sha256)
        self.archives = Mock()
        self.archives.select_pair.return_value = (self.gui, self.worker, {"gui": "4" * 64, "worker": "5" * 64}, self.receipt)

    def test_only_the_authenticated_native_retained_pair_can_be_recovered(self):
        with patch.object(ordinary.recovery.recorder, "pe_machine", return_value=0x8664):
            _, _, inputs = ordinary.compiler_inputs(self.args, self.archives, self.out)
            self.archives.select_pair.assert_called_once_with(self.args.tray, self.args.tray_sha256, self.args.head,
                self.out, self.args.desktop, self.args.desktop_sha256, archived_scan_observer=True)
            self.assertEqual(inputs["compilerRevision"], self.args.head)
            self.assertEqual(inputs["images"], ["4" * 64, "5" * 64])
            for key in ("windowLifetime", "desktopArchiveSha256", "trayArchiveSha256"):
                original = self.receipt[key]
                self.receipt[key] = "other"
                with self.subTest(key=key), self.assertRaisesRegex(ValueError, "matching native worker"):
                    ordinary.compiler_inputs(self.args, self.archives, self.out)
                self.receipt[key] = original
            del self.receipt["windowLifetime"]
            with self.assertRaisesRegex(ValueError, "retained x64"):
                ordinary.compiler_inputs(self.args, self.archives, self.out)
            self.receipt["windowLifetime"] = "retained"
        with patch.object(ordinary.recovery.recorder, "pe_machine", side_effect=[0x8664, 0xAA64]):
            with self.assertRaisesRegex(ValueError, "matching native worker"):
                ordinary.compiler_inputs(self.args, self.archives, self.out)

    def test_detached_observations_bind_both_fields_to_the_host_and_ordinary_image(self):
        record = fixture(self.out)
        for row in record["workers"]:
            for member in row["job"]["members"]:
                if member["role"] == "primary":
                    member["image"] = self.gui.name
        inputs = dict(compiler=self.receipt, compilerRevision=self.args.head, images=["4" * 64, "5" * 64])
        source = {"recovery.py": "6" * 64}
        console = dict(windowStation="WinSta0", stationVisible=True, threadDesktop="Default", inputDesktop="Default",
                       threadReceivesInput=True, inputObjectReceivesInput=True, session=2, activeConsoleSession=2,
                       wts=dict(session=2, connectionState=0, lockFlags=1))
        record.update(**inputs, observerRevision="7" * 40, sources=source, target=ordinary.TARGET,
                      host=dict(user=r"ifw-qa25\ifw-test", vm=True), originalConsole=console, returnedConsole=console)
        _, _, _, native = ordinary.helpers()
        def observe(item):
            return ordinary.observations(self.out, item, inputs, "7" * 40, source, native["ordinary_console"], self.gui.name)
        self.assertEqual(observe(record)["meshFramesDuringEdits"], [1, 1])
        for key, value in (("target", "aarch64-pc-windows-msvc"), ("sources", {}), ("compilerRevision", "8" * 40),
                           ("lossVisibility", "hidden"),
                           ("returnedConsole", {**console, "threadReceivesInput": False}),
                           ("host", dict(user=r"ifw-qa25\administrator", vm=True))):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "provenance"):
                observe({**record, key: value})
        wrong = deepcopy(record)
        wrong["workers"][1]["job"]["members"][0]["image"] = "cpu.exe"
        with self.assertRaisesRegex(ValueError, "changed"):
            observe(wrong)

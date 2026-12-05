"""Bind each residency observation to the native window lifetime of its original build."""
from contextlib import nullcontext
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import inputs
import observe
from gui import windows_arm64, windows_build


class ResidencySubjectTests(unittest.TestCase):
    def test_selects_only_the_verified_baseline_and_preserves_teardown_controls(self):
        target = windows_arm64.TARGET
        with TemporaryDirectory() as tmp, patch.object(inputs, "ROOT", Path(tmp)):
            folder = Path(tmp) / "artifacts/rust/gui-native" / target
            folder.mkdir(parents=True)
            path = folder / "build.json"
            receipt = {"source": "1" * 40, "target": target, "binarySha256": "image"}
            run = {"revision": receipt["source"], "baseline": "image"}

            def choose(extra):
                row = {**receipt, **extra}
                path.write_text(json.dumps(row))
                run["baselineReceipt"] = inputs.sha(path)
                with patch.object(windows_build, "release_sources", return_value={"main.rs": "source"}), \
                        patch.object(windows_build, "verify_release_sources") as verify:
                    selected = inputs.baseline_residency(target, run)
                    verify.assert_called_once_with(Path(tmp), row, folder, target, {"main.rs": "source"}, comparison=True)
                    return selected

            for profile in (None, "comparison-wgpu"):
                extra = {} if profile is None else {"rendererProfile": profile}
                self.assertEqual(choose(extra), ("cold-residency", {"rendererProfile": profile, "windowLifetime": "teardown"}))
            ordinary = dict(rendererProfile=windows_arm64.PROFILE, windowLifetime="retained", retained={"sourceArchiveSha256": "zip"})
            self.assertEqual(choose(ordinary), (inputs.ORDINARY_ARM64_RESIDENCY, {
                "rendererProfile": windows_arm64.PROFILE, "windowLifetime": "retained", "sourceArchiveSha256": "zip"}))
            with patch.object(windows_build, "release_sources", return_value={}), \
                    patch.object(windows_build, "verify_release_sources", side_effect=ValueError("unverified original")), \
                    self.assertRaisesRegex(ValueError, "unverified original"):
                inputs.baseline_residency(target, run)
            run["baseline"] = "other image"
            with self.assertRaisesRegex(ValueError, "original wgpu baseline"):
                inputs.baseline_residency(target, run)

    def test_native_lifetime_and_device_are_required_at_each_sample(self):
        ready = ["GRAPHICS_READY generation=1"]
        rows = ["GRAPHICS_ATTEMPT generation=1 policy=preferred", "GRAPHICS_DX12_WAIT generation=1 policy=Wait",
                "GRAPHICS_MEMORY generation=1 hint=MemoryUsage", "ADAPTER Dx12 Cpu Test adapter", *ready,
                "GRAPHICS_SURFACE generation=1 desktop=WindowsDx12Cpu offered=[Fifo, Mailbox]",
                "GRAPHICS_PRESENT generation=1 desktop=WindowsDx12Cpu mode=Mailbox latency=Some(1)",
                "WINDOW_RELEASED passes=12", "DRAINED passes=12"]
        cycle = dict(hidden=17, reopened=17, generationBefore=ready, generationAfter=ready)
        self.assertEqual(observe.ordinary_residency_result(rows, cycle)["GRAPHICS_READY"], ready)
        for replacement in (dict(reopened=18), dict(generationAfter=[]), dict(generationBefore=[])):
            with self.subTest(replacement=replacement), self.assertRaisesRegex(ValueError, "did not retain"):
                observe.ordinary_residency_result(rows, {**cycle, **replacement})
        for changed in (rows + ["GRAPHICS_READY generation=2"], [r for r in rows if not r.startswith("GRAPHICS_PRESENT")],
                        rows + ["WGPU_ALLOCATOR unavailable"], rows + ["WINDOW_RELEASED passes=12"]):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                observe.ordinary_residency_result(changed, cycle)

    def test_ordinary_launch_uses_no_diagnostic_wait_or_allocator_request(self):
        for name in (inputs.ORDINARY_ARM64_RESIDENCY, "warm-residency"):
            with self.subTest(name=name), TemporaryDirectory() as tmp:
                root = Path(tmp)
                with patch.dict(os.environ, {"RUNNER_TEMP": tmp, inputs.DX12_WAIT_OPTION: "DontWait",
                                             "IFW_QA_WINDOWS_RESIDENCY": "inherited"}), \
                        patch.object(observe, "owned_directory", return_value=nullcontext(root)), \
                        patch.object(observe.subprocess, "Popen", side_effect=OSError("captured launch")) as launch, \
                        self.assertRaisesRegex(OSError, "captured launch"):
                    observe.drive(None, None, root / "selected.exe", root / "observations", name)
                arguments, options = launch.call_args
                self.assertEqual(arguments, ([root / "selected.exe"],))
                env = options["env"]
                if name == inputs.ORDINARY_ARM64_RESIDENCY:
                    self.assertNotIn(inputs.DX12_WAIT_OPTION, env)
                    self.assertNotIn("IFW_QA_WINDOWS_RESIDENCY", env)
                else:
                    self.assertEqual(env[inputs.DX12_WAIT_OPTION], "Wait")
                    self.assertEqual(env["IFW_QA_WINDOWS_RESIDENCY"], "1")

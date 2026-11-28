"""Check native ARM64 language detection, editor ownership and disposable startup settings."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

import arm64
import arm64_replay as proof


class PrivateEditorTests(unittest.TestCase):
    def test_real_windows_languages_and_native_observer_architecture(self):
        record = dict(preferred=["de-AT", "en-US"], currentUI="de-AT", currentIso="de", firstIso="de",
                      processMachine=0, nativeMachine=0xaa64, pid=177,
                      image=r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
                      edition="Desktop", psVersion="5.1", clr="4.0", coreLibrary="mscorlib", os="10.0")
        self.assertEqual(proof.check_culture(record), "de")
        self.assertEqual(proof.check_culture(dict(record, preferred=["fr-CA"], currentUI="fr-CA", currentIso="fr", firstIso="fr")), "en")
        for fields in (dict(processMachine=0x8664), dict(nativeMachine=0x8664), dict(preferred=[]),
                       dict(preferred=["en-US", "de-AT"]), dict(currentIso="en"), dict(currentUI="en-US"),
                       dict(coreLibrary=""), dict(pid=0)):
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                proof.check_culture({**record, **fields})

    def test_owned_profiles_start_empty_or_hold_exact_saved_values(self):
        for case in proof.CASES:
            with self.subTest(case=case), tempfile.TemporaryDirectory() as tmp:
                trial = Path(tmp).resolve()
                local, evidence = trial / "LOCALAPPDATA", trial / "evidence"
                local.mkdir()
                evidence.mkdir()
                env = {"LOCALAPPDATA": str(local)}
                marker, config = arm64.stage_settings(trial, env, case, evidence)
                self.assertEqual(marker.read_bytes(), proof.MARKER)
                self.assertEqual(env["IFW_QA_LANGUAGE_PROFILE"], str(trial))
                self.assertEqual(env["USERPROFILE"], str(trial))
                self.assertEqual(config, local / "Immich Folder Watch/config.yaml")
                if case == "auto":
                    self.assertFalse(config.exists())
                    self.assertFalse((evidence / "config.yaml").exists())
                else:
                    self.assertEqual(config.read_bytes(), proof.shared.preference(case))
                    self.assertEqual((evidence / "config.yaml").read_bytes(), config.read_bytes())
                with self.assertRaises(FileExistsError):
                    arm64.stage_settings(trial, env, case, evidence)

    def test_editor_requires_all_four_visible_localized_controls_from_one_primary(self):
        for language in ("de", "en"):
            labels = (*proof.shared.EDITORS[language], "Beenden" if language == "de" else "Quit")
            editor = dict(pid=10, hwnd=399, title="Desktop input probe", controls=[
                dict(name=name, pid=10, role="ControlType.Edit" if i < 2 else "ControlType.Button",
                     runtimeId=[23, i], password=i == 1, rect=[10, 20 + i*30, 120, 40 + i*30])
                for i, name in enumerate(labels)])
            proof.check_editor(editor, 10, 399, language)
            for i, field, value in ((0, "name", "unrelated"), (1, "password", False), (2, "pid", 75),
                                    (3, "role", "ControlType.Edit"), (3, "runtimeId", [23, 2]),
                                    (3, "rect", [0, 0, 0, 0]), (3, "name", labels[2])):
                changed = deepcopy(editor)
                changed["controls"][i][field] = value
                with self.subTest(change=(i, field, value)), self.assertRaises(ValueError):
                    proof.check_editor(changed, 10, 399, language)

    def test_original_private_arm64_fallback_roles(self):
        original = proof.ROOT / "artifacts/rust/ordinary-gui-language-reports/windows-arm64-15261487514.zip"
        if not original.exists():
            self.skipTest("Original immutable ARM64 display control is not present locally")
        self.assertEqual(proof.verify_control(original), ["Dateiname", "Kennwort", "English", "Beenden"])


if __name__ == "__main__":
    unittest.main()

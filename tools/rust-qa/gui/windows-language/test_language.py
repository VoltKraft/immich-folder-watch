"""Verify independent editor, known-folder and temporary profile evidence."""
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

import replay
from windows_observer import private_gui_environment, seed_german_editor


class LanguageTests(unittest.TestCase):
    def test_german_fixture_is_exclusive_and_runs_under_its_own_profile(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d).resolve()
            env = private_gui_environment(folder)
            path = folder / "LOCALAPPDATA/Immich Folder Watch/config.yaml"
            self.assertEqual(path.read_bytes(), replay.preference("de"))
            self.assertEqual(env["IFW_QA_LANGUAGE_PROFILE"], env["USERPROFILE"])
            self.assertEqual((folder / "language.owner").read_bytes(), b"ifw-language-profile-v1\n")
            with self.assertRaises(FileExistsError):
                seed_german_editor(folder, env)
            with self.assertRaises(ValueError):
                seed_german_editor(folder, {**env, "LOCALAPPDATA": d + "/other"})
            self.assertEqual(path.read_bytes(), replay.preference("de"))

    def test_refuses_new_profile_with_existing_language_marker(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d).resolve()
            local = folder / "LOCALAPPDATA"
            local.mkdir()
            (folder / "language.owner").write_text("prior")
            with self.assertRaises(FileExistsError):
                seed_german_editor(folder, {"LOCALAPPDATA": str(local)})
            self.assertEqual((folder / "language.owner").read_text(), "prior")
            self.assertFalse((local / "Immich Folder Watch").exists())

    def test_dotnet_reference_compares_actual_account_and_os_ui_culture(self):
        folder = r"C:\Users\ifw-test\AppData\Local"
        row = dict(pid=30, architecture="X64", runtime="10.0.12", knownFolder=folder,
                   config=folder + r"\Immich Folder Watch\config.yaml", environmentLocal=folder, preference="auto", resolved="de", uiCulture="de-CH")
        self.assertEqual(replay.check_reference(row, "auto"), "de")
        for change in ({"uiCulture": "en-US"}, {"knownFolder": r"D:\temp"}, {"preference": "en"}, {"runtime": "9.0.0"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replay.check_reference({**row, **change}, "auto")
        self.assertEqual(replay.check_reference({**row, "uiCulture": "fr-CA", "resolved": "en"}, "auto"), "en")

    def test_redirected_child_matches_its_real_dotnet_folder_and_opposes_system_language(self):
        root = replay.PureWindowsPath(r"C:\Temp\ifw-rw02-123\rust-1\LOCALAPPDATA")
        row = dict(pid=20, architecture="X64", runtime="10.0.12", uiCulture="de-DE", preference="en",
                   resolved="en", knownFolder=str(root), environmentLocal=str(root),
                   config=str(root / "Immich Folder Watch/config.yaml"))
        self.assertEqual(replay.case_preference("redirected", "de"), "en")
        self.assertEqual(replay.case_preference("redirected", "en"), "de")
        self.assertEqual(replay.check_reference(row, "en", root), "en")
        for change in ({"environmentLocal": str(replay.ACCOUNT_LOCAL)}, {"config": str(replay.ACCOUNT_LOCAL / "Immich Folder Watch/config.yaml")}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                replay.check_reference({**row, **change}, "en", root)
        with self.assertRaises(ValueError):
            replay.check_reference(row, "en")

    def test_native_editor_requires_all_three_labels_roles_identity_and_masking(self):
        for language, labels in replay.EDITORS.items():
            rows = [dict(name=name, role="ControlType.Button" if i == 2 else "ControlType.Edit", password=i == 1,
                         pid=10, runtimeId=[8, 9, i], rect=[0, 0, 20, 10]) for i, name in enumerate(labels)]
            record = dict(pid=10, hwnd=455, title="Desktop input probe", controls=rows)
            replay.check_editor(record, 10, 455, language)
            replay.check_editor({**record, "controls": list(reversed(rows))}, 10, 455, language)
            for index, field, value in [(0, "name", "other"), (1, "password", False), (1, "runtimeId", [8, 9, 0]),
                                        (2, "pid", 6), (2, "role", "ControlType.Edit")]:
                changed = deepcopy(record)
                changed["controls"][index][field] = value
                with self.subTest(language=language, field=field), self.assertRaises(ValueError):
                    replay.check_editor(changed, 10, 455, language)


if __name__ == "__main__":
    unittest.main()

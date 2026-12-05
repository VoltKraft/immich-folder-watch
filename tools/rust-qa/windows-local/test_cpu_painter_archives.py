import json
from copy import deepcopy
from pathlib import Path
import runpy
import sys
import tempfile
import unittest
from zipfile import ZipFile

original_path = list(sys.path)
guest = runpy.run_path(str(Path(__file__).with_name("cpu_painter_guest.py")))
sys.path[:] = original_path


class PainterDesktopRestoration(unittest.TestCase):
    def test_replay_requires_the_worker_on_its_original_console_and_closed_desktop(self):
        name = "IfwQa_" + "a" * 32
        original = dict(windowStation="WinSta0", stationVisible=True, session=1, activeConsoleSession=1,
                        threadReceivesInput=True, inputObjectReceivesInput=True, threadDesktop="Default",
                        inputDesktop="Default", wts=dict(session=1, connectionState=0, lockFlags=1))
        private = dict(original, threadDesktop=name, inputDesktop=name)
        run = dict(observerPid=521, before=private, after=private)
        session = dict(workerPid=521, created=dict(actual=name), beforeSwitch=original, returnedDesktop=original,
                       cleanup=dict(inputBeforeRestore=name, inputAfterRestore="Default", switchBack=True,
                                    namedClosed=True, originalHandleClosed=True))
        guest["verify_console"](run, session)
        for section, field, value in (("cleanup", "switchBack", False), ("cleanup", "namedClosed", False),
                                      ("cleanup", "originalHandleClosed", False), ("returnedDesktop", "session", 2),
                                      ("returnedDesktop", "inputDesktop", name), ("", "workerPid", 928)):
            changed = deepcopy(session)
            (changed[section] if section else changed)[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                guest["verify_console"](run, changed)


class DesktopArchiveAdmission(unittest.TestCase):
    def build(self, root, receipt, names=()):
        archive = root / "input.zip"
        with ZipFile(archive, "w") as kit:
            kit.writestr("build.json", json.dumps(receipt))
            for name in names:
                kit.writestr(name, b"fixture")
        return archive

    def test_original_wgpu_archive_cannot_stand_in_for_the_ordinary_desktop_zip(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            head = "a" * 40
            archive = self.build(root, {"source": head, "target": guest["TARGET"], "rendererProfile": "comparison-wgpu"})
            with self.assertRaisesRegex(ValueError, "integrated Windows"):
                guest["desktop_image"](archive, guest["sha"](archive), head, root / "ordinary")

    def test_archive_digest_and_painter_files_are_checked_before_extraction(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            head = "a" * 40
            record = {"source": head, "target": guest["TARGET"], "painter": {"graphSha256": "b" * 64}}
            archive = self.build(root, record, ["cpu-graph.json", "unlisted.exe"])
            with self.assertRaisesRegex(ValueError, "Actions digest"):
                guest["desktop_image"](archive, "c" * 64, head, root / "ordinary")
            with self.assertRaisesRegex(ValueError, "Unexpected members"):
                guest["desktop_image"](archive, guest["sha"](archive), head, root / "ordinary")
            self.assertEqual(list((root / "ordinary").iterdir()), [])

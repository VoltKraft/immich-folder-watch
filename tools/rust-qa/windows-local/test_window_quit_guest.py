import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import window_quit_guest as guest
import ordinary_gui_archive as ordinary


class CanonicalWindowQuitTests(unittest.TestCase):
    def test_only_the_original_canonical_gui_is_selected(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            kit = base / "kit.zip"
            key = "canonical/native-gui-assessment.exe"
            with ZipFile(kit, "w") as archive:
                archive.writestr(key, b"ordinary GUI")
                archive.writestr("native-gui-assessment.exe", b"retained GUI")
            worker = base / "ifw-performance-worker.exe"
            worker.write_bytes(b"inventory")
            sha = hashlib.sha256(b"ordinary GUI").hexdigest()
            record = {"revision": "a" * 40, "files": {key: sha},
                      "inventory": {"worker": guest.local_tray.file_sha(worker)}}
            with patch.object(guest.local_tray, "stage", return_value=(record, {})) as stage:
                with self.assertRaisesRegex(ValueError, "requested revision"):
                    guest.canonical_pair(kit, "digest", "b" * 40, base)
                gui, selected_worker, hashes, actual = guest.canonical_pair(kit, "digest", "a" * 40, base)
                stage.assert_called_with(kit, "digest", base)
                self.assertEqual((gui.read_bytes(), selected_worker, hashes["gui"], actual),
                                 (b"ordinary GUI", worker, sha, record))

    def test_changed_canonical_bytes_are_rejected_after_archive_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            base = Path(temp)
            kit = base / "kit.zip"
            key = "canonical/native-gui-assessment.exe"
            with ZipFile(kit, "w") as archive:
                archive.writestr(key, b"different GUI")
            (base / guest.local_tray.WORKER).write_bytes(b"inventory")
            record = {"revision": "a" * 40, "files": {key: "0" * 64},
                      "inventory": {"worker": hashlib.sha256(b"inventory").hexdigest()}}
            with patch.object(guest.local_tray, "stage", return_value=(record, {})):
                with self.assertRaisesRegex(ValueError, "after staging"):
                    guest.canonical_pair(kit, "digest", "a" * 40, base)

    def test_a_painter_revision_requires_both_original_archives(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            with patch.object(ordinary.subprocess, "check_output", return_value=b"tracked painter"):
                with self.assertRaisesRegex(ValueError, "requires the ordinary desktop ZIP"):
                    ordinary.select_pair(root / "tray.zip", "a" * 64, "b" * 40, root)
            with self.assertRaisesRegex(ValueError, "together"):
                ordinary.select_pair(root / "tray.zip", "a" * 64, "b" * 40, root, root / "desktop.zip")

    def test_current_editor_uses_its_own_compiler_receipt_and_the_matching_worker(self):
        head, tray_sha, desktop_sha = "a" * 40, "b" * 64, "c" * 64
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            image = root / "ordinary" / ordinary.local_tray.GUI
            image.parent.mkdir()
            image.write_bytes(b"ordinary CPU painter")
            (image.parent / "build.json").write_bytes(b"desktop compiler")
            worker = root / ordinary.local_tray.WORKER
            worker.write_bytes(b"inventory")
            tray = {"revision": head, "run": "100", "attempt": "1", "inventory": {"worker": ordinary.sha(worker)},
                    "files": {name: "d" * 64 for name in (ordinary.local_tray.GUI, "canonical/" + ordinary.local_tray.GUI)}}
            args = (root / "tray.zip", tray_sha, head, root, root / "desktop.zip", desktop_sha)
            with (patch.object(ordinary.local_tray, "stage", return_value=(tray, {})) as stage,
                  patch.object(ordinary, "desktop_image", return_value=(image, {"binarySha256": ordinary.sha(image), "painter": {}})) as read):
                selected, inventory, images, receipts = ordinary.select_pair(*args)
                stage.assert_called_once_with(args[0], tray_sha, root)
                read.assert_called_once_with(args[4], desktop_sha, head, image.parent)
                self.assertEqual((selected, inventory, images), (image, worker, {"gui": ordinary.sha(image), "worker": ordinary.sha(worker)}))
                self.assertEqual(receipts["compilerReceipt"], ordinary.sha(image.parent / "build.json"))
                self.assertEqual((receipts["desktopArchiveSha256"], receipts["trayArchiveSha256"]), (desktop_sha, tray_sha))
                self.assertNotIn("windowLifetime", receipts)
                read.return_value[1]["painter"]["windowLifetime"] = "retained"
                self.assertEqual(ordinary.select_pair(*args)[3]["windowLifetime"], "retained")
                read.return_value[1]["painter"]["windowLifetime"] = "unverified"
                with self.assertRaisesRegex(ValueError, "window lifetime"):
                    ordinary.select_pair(*args)
                tray["revision"] = "e" * 40
                with self.assertRaisesRegex(ValueError, "same compiler revision"):
                    ordinary.select_pair(*args)
                tray["revision"] = head
                tray["files"]["canonical/" + ordinary.local_tray.GUI] = ordinary.sha(image)
                with self.assertRaisesRegex(ValueError, "ordinary desktop PE"):
                    ordinary.select_pair(*args)

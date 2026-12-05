"""Reject swapped binaries, incomplete native runs and focus changes in paired desktop evidence."""
import hashlib
import json
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import desktop_readback as reader


class DesktopReadback(unittest.TestCase):
    def test_both_architectures_and_both_distinct_cargo_outputs(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "bin").mkdir()
            for target, machine in reader.MACHINES.items():
                receipt = {"passed": True, "target": target, "images": {}, "programs": {}}
                for name, crate in reader.PROGRAMS.items():
                    header = bytearray(64)
                    header[:7] = b"\x7fELF\x02\x01\x01"
                    struct.pack_into("<HH", header, 16, 3, machine)
                    blob = bytes(header) + name.encode()
                    (root / "bin" / name).write_bytes(blob)
                    source = "/project/tools/rust-qa/" + crate
                    receipt["images"][name] = {"sha256": hashlib.sha256(blob).hexdigest()}
                    receipt["programs"][name] = dict(manifest=source + "/Cargo.toml", source=source + "/src/main.rs",
                                                      executable=f"/build/{target}/release/{name}")
                self.assertEqual(set(reader.programs(root, receipt)), set(reader.PROGRAMS))
                binary = root / "bin/ifw-combined-assessment"
                binary.write_bytes((root / "bin/native-gui-assessment").read_bytes())
                with self.assertRaisesRegex(ValueError, "Wrong executable SHA-256"):
                    reader.programs(root, receipt)
                receipt["images"]["ifw-combined-assessment"]["sha256"] = reader.sha(binary)
                with self.assertRaisesRegex(ValueError, "same ELF"):
                    reader.programs(root, receipt)
                header = bytearray(binary.read_bytes())
                struct.pack_into("<H", header, 18, 183 if machine == 62 else 62)
                binary.write_bytes(header)
                receipt["images"]["ifw-combined-assessment"]["sha256"] = reader.sha(binary)
                with self.assertRaisesRegex(ValueError, "Wrong native ELF architecture"):
                    reader.programs(root, receipt)

    def test_hidden_quit_cannot_have_mapped_or_produced_a_frame(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            lines = ["READY BackgroundStartup Available", "DRAINED passes=0"]
            log = folder / "background-quit.log"
            log.write_text("\n".join(lines))
            row = {"case": "background-quit", "steps": [{"action": s} for s in ("observed startup", "desktop Quit")],
                   "application": lines, "exit": 0, "window_events": []}
            reader.lifecycle(folder, "wayland", row)
            with self.assertRaisesRegex(ValueError, "mapped or rendered"):
                reader.lifecycle(folder, "wayland", {**row, "window_events": [{"event": "map"}]})
            lines[-1] = "DRAINED passes=3"
            log.write_text("\n".join(lines))
            with self.assertRaisesRegex(ValueError, "mapped or rendered"):
                reader.lifecycle(folder, "wayland", row)

    def test_reopened_selection_must_keep_its_owner_and_caret_direction(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            owner = {"pid": 4, "busName": ":1.2"}
            launch = {"primaryPid": 4, "secondaryPid": 8, "ownerBefore": owner, "ownerAfter": owner,
                      "secondaryExit": 0, "primaryExit": None}
            selection = {"primaryPid": 4, "close": reader.CLOSE["wayland"], "secondLaunch": launch}
            for stage, text, caret, spans in (("beforeClose", reader.FILENAME, 2, [[2, 5]]),
                                              ("afterReopen", reader.FILENAME, 2, [[2, 5]]),
                                              ("afterShiftLeft", reader.FILENAME, 1, [[1, 5]]),
                                              ("afterReplacement", "Gx – Sommer.jpg", 2, [])):
                selection[stage] = dict(name="Filename", role="entry", text=text, focused=True, caret=caret, selections=spans)
            data = {"backend": "wayland", "selectionReopen": selection, "tab_order": ["Kennwort", "English"],
                    "password_accessible_text": "•••", "clipboard": {"text": reader.FILENAME, "native_owner_or_selection_serial": "3"}}
            for key, name, password, mask, button in (("initial", "Dateiname", "Kennwort", "", "English"),
                                                       ("after_keyboard_language_switch", "Filename", "Password", "•••", "Deutsch")):
                data[key] = [dict(role="application", process_id=4), dict(role="entry", name=name, text=reader.FILENAME),
                             dict(role="password text", name=password, text=mask), dict(role="button", name=button)]
            (folder / "input-app.log").write_text("DRAINED passes=7\n")
            (folder / "input-secondary.json").write_text(json.dumps(launch))
            sidecar = folder / "selection-reopen.json"
            sidecar.write_text(json.dumps(selection))
            self.assertEqual(reader.editor_input(folder, "wayland", data), 4)
            selection["afterReopen"]["caret"] = 5
            with self.assertRaisesRegex(ValueError, "selection sidecar"):
                reader.editor_input(folder, "wayland", data)
            sidecar.write_text(json.dumps(selection))
            with self.assertRaisesRegex(ValueError, "Wrong AT-SPI selection at afterReopen"):
                reader.editor_input(folder, "wayland", data)
            launch["ownerAfter"] = {"pid": 8, "busName": ":1.3"}
            (folder / "input-secondary.json").write_text(json.dumps(launch))
            sidecar.write_text(json.dumps(selection))
            with self.assertRaisesRegex(ValueError, "original D-Bus owner"):
                reader.editor_input(folder, "wayland", data)


if __name__ == "__main__":
    unittest.main()

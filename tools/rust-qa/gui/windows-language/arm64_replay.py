"""Verify an owned Windows ARM64 first-editor observation from its original display archive."""
import argparse
from hashlib import sha256
import json
from pathlib import Path, PureWindowsPath
import re
import struct
import subprocess
from zipfile import ZipFile

import replay as shared
from win32 import ordinary_console

HERE = Path(__file__).resolve().parent
QA, ROOT = HERE.parents[1], HERE.parents[3]
TARGET = "aarch64-pc-windows-msvc"
PATH = f"gui-native/{TARGET}/windows-language-private/"
PAIR = "windows-display-inputs/"
CASES = ("auto", "en", "de")
MARKER = b"ifw-language-profile-v1\n"
GUI, WORKER = "canonical/native-gui-assessment.exe", "ifw-performance-worker.exe"
CONTROL = "341b873df3ce13b0a013a26e34d0d81fc61780b676180cf323fad7816841b61d"
SOURCES = [HERE / "arm64.py", HERE / "arm64_replay.py", HERE / "arm64_observe.ps1", HERE / "replay.py",
           QA / "windows-desktop/run.py", QA / "windows-desktop/job.py", QA / "windows-desktop/win32.py",
           QA / "windows-launcher/observe.py", QA / "windows-performance/run.py", QA / "windows-inventory/scan.py",
           QA / "observe-windows-gui.py", ROOT / ".github/workflows/rust-windows-arm64-display.yaml"]


def digest(data):
    return sha256(data).hexdigest()


def source_hashes(head, *, verify_checkout=False):
    if not re.fullmatch(r"[a-f0-9]{40}", head):
        raise ValueError("Expected the full source revision")
    sources = {}
    for path in SOURCES:
        name = path.relative_to(ROOT).as_posix()
        spec = head + ":" + name
        blob = subprocess.check_output(["git", "show", spec], cwd=ROOT)
        if verify_checkout and path.read_bytes() != blob:
            checked_out = subprocess.check_output(["git", "cat-file", "--filters", spec], cwd=ROOT)
            if path.read_bytes() != checked_out:
                raise ValueError("The checkout differs from the original observer: " + name)
        sources[name] = digest(blob)
    return sources


def check_culture(record):
    preferred = record["preferred"]
    if (record["nativeMachine"] != 0xaa64 or record["processMachine"] != 0 or record["pid"] <= 0
            or PureWindowsPath(record["image"]).name.lower() not in ("powershell.exe", "pwsh.exe")
            or record["edition"] not in ("Desktop", "Core")
            or not all(record.get(k) for k in ("os", "psVersion", "clr", "coreLibrary", "currentUI", "currentIso"))
            or not isinstance(preferred, list) or not preferred or not all(isinstance(s, str) and s for s in preferred)
            or not re.fullmatch(r"[a-z]{2,3}", record["firstIso"])
            or preferred[0].split("-")[0].lower() != record["firstIso"]
            or record["currentUI"].split("-")[0].lower() != record["currentIso"].lower()
            or record["currentIso"].lower() != record["firstIso"].lower()):
        raise ValueError("The native ARM64 host, unchanged current UI culture and first Windows MUI language must agree")
    return "de" if record["firstIso"].lower() == "de" else "en"


def check_roles(rows, pid, language):
    names = (*shared.EDITORS[language], "Beenden" if language == "de" else "Quit")
    if len(rows) != len(names) or {r["name"] for r in rows} != set(names):
        raise ValueError("The four first-editor labels differ")
    ids = set()
    for r in rows:
        if (r["pid"] != pid or r["role"] != ("ControlType.Edit" if r["name"] in names[:2] else "ControlType.Button")
                or r["password"] is not (r["name"] == names[1]) or not r["runtimeId"]
                or not all(type(n) is int for n in r["runtimeId"]) or tuple(r["runtimeId"]) in ids):
            raise ValueError("First-editor role, owner, password masking or runtime identity differs")
        ids.add(tuple(r["runtimeId"]))


def check_editor(editor, pid, hwnd, language):
    check_roles(editor["controls"], pid, language)
    rows = [r for r in editor["controls"] if r["name"] in shared.EDITORS[language]]
    shared.check_editor({**editor, "controls": rows}, pid, hwnd, language)
    extra, = [r for r in editor["controls"] if r["name"] not in shared.EDITORS[language]]
    x, y, right, bottom = extra["rect"]
    if not (x < right and y < bottom):
        raise ValueError("The localized fallback Quit control has no visible rectangle")


def verify_control(archive):
    """Check the historical German controls only. This archive predates the ARM64 language cases."""
    if shared.local_tray.file_sha(archive) != CONTROL:
        raise ValueError("Expected original Actions artifact 15261487514")
    prefix = f"gui-native/{TARGET}/windows-quit-keyboard-private/"
    with ZipFile(archive) as z:
        row = json.loads(z.read(prefix + "window-quit.json"))
        session = json.loads(z.read(prefix + "session.json"))
        from window_quit import verify_quit
        verify_quit(z.read(prefix + "gui.log").decode(), row, keyboard=True)
        if (row["target"] != TARGET or row["source"] != "446fc1f7cd0b2ac7f0cfb3d7df79b4ecfb4770c1"
                or not row["verified"] or not row["cleanupConfirmed"] or not session["verified"]):
            raise ValueError("The original ARM64 desktop or profile evidence differs")
        check_roles([{**r, "password": r["isPassword"]} for r in row["button"]["focus"]], row["primaryPid"], "de")
        return [r["name"] for r in row["button"]["focus"]]


def verify_case(row, editor, culture, log, images, case, session, name):
    system = check_culture(culture)
    language = system if case == "auto" else case
    pid, hwnd, worker = row["primaryPid"], row["window"]["hwnd"], row["inventoryPid"]
    check_editor(editor, pid, hwnd, language)
    settings = None if case == "auto" else digest(shared.preference(case))
    expected = {"config": settings, "marker": digest(MARKER)}
    root = PureWindowsPath(row["languageRoot"])
    if (not root.is_absolute() or root.parts[-2:] != ("ifw-rw02-" + row["profile"], "rust-1")
            or PureWindowsPath(row["languageConfig"]) != root / "LOCALAPPDATA/Immich Folder Watch/config.yaml"
            or PureWindowsPath(row["userProfile"]) != root or PureWindowsPath(row["localAppData"]) != root / "LOCALAPPDATA"):
        raise ValueError("The language configuration was outside the owning trial")
    if (row["settingsBefore"] != expected or row["settingsAfter"] != expected or row["case"] != case
            or not re.fullmatch("[a-f0-9]{32}", row["profile"]) or row["stagedProfile"]["inventoryToken"] != row["profile"]
            or any(row["stagedProfile"][k] != images[k] for k in images) or row["cleanupConfirmed"] is not True
            or row["stagedDirectory"]["removed"] is not True or row["observerPid"] != session["workerPid"]
            or row["primaryExit"] != 0 or row["workerAliveAfterQuit"] is not False or worker <= 0 or worker == pid or pid <= 0
            or row["workerAtCapture"] != [pid, WORKER] or row["window"]["pid"] != pid
            or row["window"]["desktop"] != name or row["window"]["matches"] != 1 or row["window"]["visible"] is not True
            or row["window"]["session"] != session["beforeSwitch"]["session"] or not ordinary_console(row["before"], name)
            or not ordinary_console(row["after"], name) or row["after"]["session"] != row["window"]["session"]
            or row["before"]["session"] != row["window"]["session"] or row["guiArguments"] != []):
        raise ValueError("The original process, profile, first window or cleanup differs")
    patterns = [f"LAUNCHER_PRIMARY pid={pid}", f"INVENTORY_WORKER pid={worker}", "gui_tray.initial.add=false",
                rf"TRAY_REGISTER phase=initial pid={pid} hwnd=[1-9][0-9]* id=23 token={row['profile']} added=0 version4=0",
                "READY Visible Unavailable", "INVENTORY_COMPLETE files=1 changed=0 pass=1",
                f"WORKER_EXIT pid={worker} reason=quit success=true", "CONTROL_READER_STOPPED", r"DRAINED passes=[1-9][0-9]*"]
    positions = []
    for pattern in patterns:
        match, = re.finditer("^" + pattern + "$", log, re.M)
        positions.append(match.start())
    if (positions != sorted(positions) or re.search(r"^(?:LAUNCHER_SECONDARY|WORKER_RESTART|TRAY_MENU_OPENED|EDIT )", log, re.M)):
        raise ValueError("The launcher, GUI and worker did not complete the original untouched startup")
    return language


def verify(archive, expected, head):
    if shared.local_tray.file_sha(archive) != expected:
        raise ValueError("The original display archive differs from its Actions digest")
    with ZipFile(archive) as z:
        if len(z.namelist()) != len(set(z.namelist())):
            raise ValueError("Duplicate archive members")
        read = lambda key: json.loads(z.read(key))
        session = read(PATH + "session.json")
        pair = read(PAIR + "display-build.json")
        build = read(PAIR + "canonical/build.json")
        images = {"gui": pair["files"][GUI], "worker": pair["files"][WORKER]}
        if (pair["revision"] != head or build["source"] != head or session["source"] != head
                or {record["target"] for record in (session, pair, build)} != {TARGET}
                or (pair["run"], pair["attempt"]) != (session["run"], session["attempt"])
                or images != {"gui": build["binarySha256"], "worker": pair["inventory"]["worker"]}
                or pair["files"]["canonical/gui-unit-tests.log"] != build["unitTestLogSha256"]
                or pair["files"]["canonical/graph.json"] != build["graphSha256"]
                or any(digest(z.read(PAIR + f)) != h for f, h in pair["files"].items())
                or session["pairReceipt"] != digest(z.read(PAIR + "display-build.json"))
                or session["observerSources"] != source_hashes(head)):
            raise ValueError("The native compiler, original images, source revision or observations differ")
        for image in (GUI, WORKER):
            pe = z.read(PAIR + image)
            offset, = struct.unpack_from("<I", pe, 60)
            if pe[:2] != b"MZ" or pe[offset:offset+6] != b"PE\x00\x00\x64\xaa":
                raise ValueError("Expected native ARM64 GUI and inventory images")
        for path, pin in build["compilerSources"].items():
            if digest(subprocess.check_output(["git", "show", head + ":" + path], cwd=ROOT)) != pin:
                raise ValueError("Canonical compiler source changed: " + path)
        name = session["created"]["requested"]
        if (session["verified"] is not True or not re.fullmatch("IfwQa_[0-9a-f]{32}", name)
                or session["workerExit"] != 0 or session["jobClosed"] is not True
                or session["created"]["actual"] != name or session["switchToFixture"] is not True
                or session["afterSwitch"]["inputDesktop"] != name or session["cleanup"]["inputAfterRestore"] != "Default"
                or not all(session["cleanup"][k] is True for k in ("switchBack", "namedClosed", "originalHandleClosed"))
                or not all(ordinary_console(session[k], "Default") for k in ("beforeSwitch", "returnedDesktop"))
                or session["beforeSwitch"]["session"] != session["returnedDesktop"]["session"]):
            raise ValueError("The original console or its private desktop was not restored")
        result, profiles, os_languages = {}, set(), set()
        for case in CASES:
            prefix = PATH + case + "/"
            row, culture = read(prefix + "case.json"), read(prefix + "culture.json")
            system = (culture["currentUI"], tuple(culture["preferred"]))
            os_languages.add(system)
            profiles.add(row["profile"])
            result[case] = verify_case(row, read(prefix + "editor.json"), culture,
                                       z.read(prefix + "gui.log").decode().replace("\r\n", "\n"), images, case, session, name)
            if case != "auto" and z.read(prefix + "config.yaml") != shared.preference(case):
                raise ValueError("The captured preference changed")
            if case == "auto" and prefix + "config.yaml" in z.namelist():
                raise ValueError("The automatic case contains a settings file")
        if len(profiles) != len(CASES) or len(os_languages) != 1:
            raise ValueError("Expected three fresh profiles under one unchanged OS UI language")
        return {"firstEditors": result, "osUICulture": next(iter(os_languages))[0]}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--archive-sha256")
    parser.add_argument("--head")
    parser.add_argument("--historical-control", action="store_true")
    args = parser.parse_args()
    if not args.historical_control and not (args.head and args.archive_sha256):
        parser.error("Supply both the source revision and original Actions ZIP digest")
    print(json.dumps(verify_control(args.archive) if args.historical_control else
                     verify(args.archive, args.archive_sha256, args.head), indent=2))

"""Replay the canonical Windows GUI's original editor and native Shell menu language."""
import argparse
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
QA, ROOT = HERE.parents[1], HERE.parents[3]
sys.path[:0] = [str(QA / "windows-launcher"), str(QA)]
import local_tray
import tray_menu

DOTNET = "21a46f1e5235cf4e844b9de5429f0e198b9c97a41f0503a66442f1d639ca3ee6"
ORACLE = {
    "LanguageReference.dll": "4544a9b62aa48329f1910b1f9d4f104990fbfdcb529ace0058720715a83907f1",
    "LanguageReference.runtimeconfig.json": "9950d4583cfc9a106857c0d5b8a75b53e8774852b57b80bc3823a74d44a4d87f",
    "LanguageReference.deps.json": "ce906b6b821bee2cda847a2fab7bfb0ae336c639ae5fc6a38943c6e62e2e89f5",
}
EDITORS = {"en": ("Filename", "Password", "Deutsch"), "de": ("Dateiname", "Kennwort", "English")}
ACCOUNT_LOCAL = PureWindowsPath(r"C:\Users\ifw-test\AppData\Local")
CASES = ("auto", "de", "en", "redirected")
REFROOT = ROOT / "src"
SOURCES = [*tray_menu.OBSERVERS, Path(__file__).resolve(), HERE / "guest.py", HERE / "editor.ps1",
           HERE / "reference/Program.cs", HERE / "reference/LanguageReference.csproj",
           REFROOT / "ImmichFolderWatch.Core/Installation/InstallationPaths.cs",
           REFROOT / "ImmichFolderWatch.App.Shared/Services/LocalizationService.cs",
           REFROOT / "ImmichFolderWatch.App.Shared/Resources/Strings.Designer.cs",
           *[QA / name for name in ("windows-local/window_quit_guest.py", "windows_observer.py",
                                    "windows-performance/run.py", "windows-performance/native.py",
                                    "windows-inventory/scan.py", "observe-windows-gui.py",
                                    "windows-launcher/window_readback.py", "windows-desktop/job.py",
                                    "windows-warm-window/window_lifetime.py")]]
PAIR_SOURCE = QA / "windows-local/ordinary_gui_archive.py"


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def verify_oracle(directory):
    files = {name: local_tray.file_sha(directory / name) for name in ORACLE}
    if files != ORACLE:
        raise ValueError("The .NET reference differs from the source-bound SDK 10.0.401 build")
    return files


def preference(language):
    return ("localization:\n  language: " + language + "\n").encode("ascii")


def check_editor(editor, pid, hwnd, language):
    rows = editor["controls"]
    names = EDITORS[language]
    if ((editor["pid"], editor["hwnd"], editor["title"]) != (pid, hwnd, "Desktop input probe")
            or len(rows) != 3 or {row["name"] for row in rows} != set(names)):
        raise ValueError("The original window did not expose its three expected localized controls")
    ids = set()
    for row in rows:
        name = row["name"]
        rid = row["runtimeId"]
        x1, y1, x2, y2 = row["rect"]
        if (row["pid"] != pid or row["role"] != ("ControlType.Button" if name == names[2] else "ControlType.Edit")
                or row["password"] is not (name == names[1]) or not rid or any(type(x) != int for x in rid)
                or tuple(rid) in ids or not (x1 < x2 and y1 < y2)):
            raise ValueError("An original UIA control changed identity, role, geometry or masking")
        ids.add(tuple(rid))


def case_preference(case, system):
    return ("en" if system == "de" else "de") if case == "redirected" else case


def check_reference(reference, case, expected_local=ACCOUNT_LOCAL):
    folder = PureWindowsPath(reference["knownFolder"])
    config = folder / "Immich Folder Watch/config.yaml"
    if (folder != expected_local or PureWindowsPath(reference["environmentLocal"]) != expected_local or
            PureWindowsPath(reference["config"]) != config or reference["architecture"] != "X64"
            or reference["runtime"] != "10.0.12" or reference["pid"] <= 0 or reference["preference"] != case):
        raise ValueError("Unexpected .NET runtime, account directory or preference")
    expected = case if case != "auto" else ("de" if reference["uiCulture"].split("-")[0].lower() == "de" else "en")
    if reference["resolved"] != expected:
        raise ValueError("The shipping language resolver disagrees with the requested or automatic language")
    return expected


def verify(folder, archive, digest, head, oracle, desktop=None, desktop_digest=None):
    # The ARM64 editor uses this module's language checks without the x64 guest archive reader.
    sys.path.insert(0, str(QA / "windows-local"))
    try:
        from ordinary_gui_archive import select_pair
    finally:
        sys.path.pop(0)
    manifest = read(folder / "result.json")
    if (manifest["status"] != "passed" or manifest["archiveSha256"] != digest or manifest["head"] != head
            or not re.fullmatch("[a-f0-9]{40}", head) or manifest["host"]["user"].lower() != r"ifw-qa25\ifw-test"
            or manifest["host"]["vm"] is not True or not tray_menu.launcher.ordinary_console(manifest["desktop"], "Default")
            or manifest["profileRemoved"] is not True or manifest["dotnetSha256"] != DOTNET
            or manifest["oracle"] != verify_oracle(oracle)):
        raise ValueError("Missing the original local Windows console, .NET reference, or cleanup")
    if manifest["evidence"] != {p.relative_to(folder).as_posix(): local_tray.file_sha(p)
                                for p in folder.rglob("*") if p.is_file() and p != folder / "result.json"}:
        raise ValueError("The original guest evidence changed")
    with ZipFile(folder / "observers.zip") as kit:
        paths = {p.relative_to(ROOT).as_posix() for p in SOURCES}
        if "observerRevision" in manifest:
            expected_observer = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
            if manifest["observerRevision"] != expected_observer:
                raise ValueError("Select the observer checkout that recorded the native language run")
            paths.add(PAIR_SOURCE.relative_to(ROOT).as_posix())
        if sorted(kit.namelist()) != sorted(paths) or set(manifest["sources"]) != paths:
            raise ValueError("The archived native observer source list changed")
        for name in paths:
            raw = kit.read(name)
            if (hashlib.sha256(raw).hexdigest() != manifest["sources"][name] or
                    raw.replace(b"\r\n", b"\n") != (ROOT / name).read_bytes().replace(b"\r\n", b"\n")):
                raise ValueError(f"Native observer source changed: {name}")
    with TemporaryDirectory() as stage:
        _, _, images, receipts = select_pair(archive, digest, head, Path(stage), desktop, desktop_digest)
        required = receipts if desktop is not None else {"compilerReceipt": receipts["compilerReceipt"]}
        if (manifest["images"] != images or ("desktopArchiveSha256" in manifest) != (desktop is not None)
                or any(manifest.get(key) != value for key, value in required.items())):
            raise ValueError("The ordinary GUI or its inventory worker differs from the original compiler evidence")
    account = read(folder / "account.json")
    check_reference(account, "auto")
    result = {}
    for case in CASES:
        root = folder / case
        row, reference = read(root / "menu.json"), read(root / "dotnet.json")
        profile = row["caseProfile"]
        code = case_preference(case, account["resolved"])
        staged = PureWindowsPath(row["inventoryLocal"])
        if (not staged.is_absolute() or ".." in staged.parts
                or staged.parts[-3:] != ("ifw-rw02-" + profile["profile"], "rust-1", "LOCALAPPDATA")
                or staged == ACCOUNT_LOCAL):
            raise ValueError("Unexpected synthetic inventory directory")
        selected = staged if case == "redirected" else ACCOUNT_LOCAL
        alternate = ACCOUNT_LOCAL if case == "redirected" else staged
        language = check_reference(reference, code, selected)
        others = "de" if language == "en" else "en"
        if (reference["uiCulture"] != account["uiCulture"] or profile["cleanupConfirmed"] is not True
                or profile["stagedProfile"]["inventoryToken"] != profile["profile"]):
            raise ValueError("The guest culture, original inventory owner or its cleanup changed")
        for key, base, value in (("selected", selected, code), ("alternate", alternate, others)):
            original = root / (key + ".yaml")
            proof = row[key]
            if (PureWindowsPath(proof["path"]) != base / "Immich Folder Watch/config.yaml"
                    or (value == "auto") != (not original.exists())
                    or (value != "auto" and original.read_bytes() != preference(value))
                    or proof["after"] != proof["before"]
                    or proof["before"] != (local_tray.file_sha(original) if original.exists() else None)):
                raise ValueError("The original saved preference or unchanged alternate path differs")
        summary = tray_menu.replay_actions(root, row)
        if (row["sequence"] != list(tray_menu.ACTIONS) or row["primaryExit"] != 0 or row["stdinQuit"] is not False
                or profile["stagedProfile"]["gui"] != images["gui"] or profile["stagedProfile"]["worker"] != images["worker"]
                or row["actions"]["open"]["menu"]["language"] != language):
            raise ValueError("The physical first Shell menu disagrees with the .NET reference or the original binaries")
        check_editor(read(root / "editor.json"), row["primaryPid"], int(row["openedWindow"]["hwnd"], 16), language)
        result[case] = {"language": language, "uiCulture": reference["uiCulture"], "primary": summary["primary"],
                        "config": reference["config"], "window": row["openedWindow"]["hwnd"]}
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--archive-sha256", required=True)
    parser.add_argument("--desktop", type=Path, help="original ordinary x64 desktop ZIP")
    parser.add_argument("--desktop-sha256")
    parser.add_argument("--head", required=True)
    parser.add_argument("--reference", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(verify(args.output, args.archive, args.archive_sha256, args.head, args.reference,
                            args.desktop, args.desktop_sha256), indent=2))

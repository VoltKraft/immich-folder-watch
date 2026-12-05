"""Exercise the original WPF apphost on the offline IFW-QA25 Windows x64 guest."""
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time


IMAGE = Path(r"C:\Program Files\Immich Folder Watch\bin\ImmichFolderWatch.exe")
WORK = Path(r"C:\Program Files\IFW-Handover-QA")
STOCK = "{50554B02-DB63-4388-A959-8F0B25856F5A}"
SUCCESSOR = "{C09DB689-221F-4AE3-8C72-2D5B5C92DD82}"
IMAGE_HASH = "b8354424bd6c6eba133bb7939ce0de42afbe234bcbb77853b30c25dd645f8675"
MSI_HASH = "3e45db4d06362e12640a81e984515ea585e87b62c028700074da2d4d90fc45c2"

kernel = ctypes.WinDLL("kernel32", use_last_error=True)
msi = ctypes.WinDLL("msi", use_last_error=True)
DWORD = wintypes.DWORD
HANDLE = wintypes.HANDLE
STRING = wintypes.LPCWSTR
PTR = wintypes.LPVOID
GENERIC_READ = 0x80000000
FILE_SHARE_DELETE = 4


def api(lib, name, returns, *args):
    fn = getattr(lib, name)
    fn.restype, fn.argtypes = returns, args
    return fn


open_file = api(kernel, "CreateFileW", HANDLE, STRING, DWORD, DWORD, PTR, DWORD, DWORD, HANDLE)
close = api(kernel, "CloseHandle", wintypes.BOOL, HANDLE)
move_file = api(kernel, "MoveFileExW", wintypes.BOOL, STRING, STRING, DWORD)
file_info = api(kernel, "GetFileInformationByHandleEx", wintypes.BOOL, HANDLE, ctypes.c_int, PTR, DWORD)
final_name = api(kernel, "GetFinalPathNameByHandleW", DWORD, HANDLE, wintypes.LPWSTR, DWORD, DWORD)
product_info = api(msi, "MsiGetProductInfoExW", DWORD, STRING, STRING, DWORD, STRING, wintypes.LPWSTR, ctypes.POINTER(DWORD))
install = api(msi, "MsiInstallProductW", DWORD, STRING, STRING)
internal_ui = api(msi, "MsiSetInternalUI", DWORD, DWORD, PTR)
enable_log = api(msi, "MsiEnableLogW", DWORD, DWORD, STRING, DWORD)


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def save(path, data):
    with path.open("w", encoding="utf-8") as output:
        json.dump(data, output, indent=2)
        output.flush()
        os.fsync(output.fileno())


def registration(code):
    buf = ctypes.create_unicode_buffer(32)
    size = DWORD(len(buf))
    rc = product_info(code, None, 4, "State", buf, ctypes.byref(size))
    return [rc, None if rc else buf.value]


def open_image(path, access, share):
    h = open_file(str(path), access, share, None, 3, 0x80, None)
    if h == HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    return h


def identity(handle):
    buf = (wintypes.BYTE * 24)()
    if not file_info(handle, 18, buf, len(buf)):  # FileIdInfo
        raise ctypes.WinError(ctypes.get_last_error())
    return bytes(buf).hex()


def current_name(handle):
    buf = ctypes.create_unicode_buffer(1024)
    n = final_name(handle, buf, len(buf), 0)
    return buf.value if 0 < n < len(buf) else ctypes.get_last_error()


def suspended_start(path, area):
    try:
        process = subprocess.Popen([str(path)], executable=str(path), cwd=area, creationflags=4,
                                   stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError as error:
        return {"created": False, "error": error.winerror}
    process.terminate()
    process.wait(timeout=10)
    return {"created": True, "pid": process.pid}


def matrix(area, label, access, share):
    folder = area / label
    folder.mkdir()
    original, alias, renamed = (folder / name for name in ("ImmichFolderWatch.exe", "alias.exe", "renamed.exe"))
    shutil.copyfile(IMAGE, original)
    os.link(original, alias)
    assert sha(original) == IMAGE_HASH
    result = {"access": access, "share": share, "before": suspended_start(original, area)}
    assert result["before"]["created"]
    h = open_image(original, access, share)
    try:
        result["id"] = identity(h)
        result["original"] = suspended_start(original, area)
        result["alias"] = suspended_start(alias, area)
        ok = move_file(str(original), str(renamed), 0)
        result["move"] = [bool(ok), 0 if ok else ctypes.get_last_error()]
        assert ok
        result["renamed"] = suspended_start(renamed, area)
        result["renamedAlias"] = suspended_start(alias, area)
    finally:
        close(h)
    result["released"] = suspended_start(renamed, area)
    assert result["released"]["created"]
    return result


def assert_stock():
    assert registration(STOCK) == [0, "5"] and registration(SUCCESSOR) == [1605, None]
    assert sha(IMAGE) == IMAGE_HASH


def transaction(mode, area, candidate, rollback):
    assert_stock()
    phase = "rollback" if rollback else "commit"
    journal, log = area / (phase + ".json"), area / (phase + ".log")
    h = open_image(IMAGE, GENERIC_READ, FILE_SHARE_DELETE)
    try:
        result = {"id": identity(h), "heldStart": suspended_start(IMAGE, area), "observations": []}
        assert result["heldStart"] == {"created": False, "error": 32}
        save(journal, result)
        options = "IFW_CUTOVER_TEST=1 REBOOT=ReallySuppress" + (" IFW_ROLLBACK=1" if rollback else "")
        if mode == "external":
            result["externalExit"] = subprocess.run(
                ["msiexec.exe", "/i", str(candidate), *options.split(), "/qn", "/l*v", str(log)], timeout=120,
            ).returncode
        else:
            internal_ui(2, None)  # INSTALLUILEVEL_NONE
            assert enable_log(0xffff, str(log), 2) == 0
            codes = []
            thread = threading.Thread(target=lambda: codes.append(install(str(candidate), options)))
            thread.start()
            start = time.monotonic()
            previous = None
            while thread.is_alive():
                observed = suspended_start(IMAGE, area)
                observed.pop("pid", None)
                snapshot = [observed, current_name(h)]
                if snapshot != previous:
                    result["observations"].append([round(time.monotonic() - start, 3), snapshot])
                    save(journal, result)
                    previous = snapshot
                thread.join(.04)
            enable_log(0, None, 0)
            result["MsiInstallProductW"] = codes
        result.update(heldFinalPath=current_name(h), finalId=identity(h), beforeRelease=suspended_start(IMAGE, area),
                      stock=registration(STOCK), successor=registration(SUCCESSOR))
    finally:
        close(h)
    result["afterRelease"] = suspended_start(IMAGE, area)
    save(journal, result)
    if mode == "client":
        assert result["MsiInstallProductW"] == [1603 if rollback else 0]
        assert all(not sample[1][0]["created"] for sample in result["observations"])
        assert result["id"] == result["finalId"]
        if rollback:
            assert_stock()
            restored = open_image(IMAGE, 0x80, 7)
            try:
                assert identity(restored) == result["id"]
            finally:
                close(restored)
            assert result["beforeRelease"] == {"created": False, "error": 32} and result["afterRelease"]["created"]
        else:
            assert result["stock"] == [1605, None] and result["successor"] == [0, "5"]
            assert result["afterRelease"]["error"] in (2, 3)


def observe(area, candidate):
    """Attempt a suspended start only at the first three outer MSI action boundaries."""
    ui_record = api(msi, "MsiSetExternalUIRecord", DWORD, PTR, DWORD, PTR, ctypes.POINTER(PTR))
    record_text = api(msi, "MsiRecordGetStringW", DWORD, DWORD, DWORD, wintypes.LPWSTR, ctypes.POINTER(DWORD))
    callback_type = ctypes.WINFUNCTYPE(ctypes.c_int, PTR, wintypes.UINT, wintypes.UINT)
    report = {"actions": [], "starts": {}}
    boundaries = ("InstallValidate", "InstallInitialize", "RemoveExistingProducts")

    @callback_type
    def callback(_context, message, record):
        try:
            if message & 0xff000000 == 0x08000000:  # INSTALLMESSAGE_ACTIONSTART
                buf = ctypes.create_unicode_buffer(1024)
                size = DWORD(len(buf))
                rc = record_text(record, 1, buf, ctypes.byref(size))
                if rc:
                    raise OSError(f"MsiRecordGetStringW returned {rc}")
                name = buf.value
                report["actions"].append(name)
                if name in boundaries and name not in report["starts"]:
                    report["starts"][name] = suspended_start(IMAGE, area)
        except Exception as error:
            report["observerError"] = repr(error)
        return 0

    internal_ui(2, None)
    previous = PTR()
    report["enableLog"] = enable_log(0xffff, str(area / "boundary.log"), 2)
    report["externalUi"] = ui_record(ctypes.cast(callback, PTR), 1 << 8, None, ctypes.byref(previous))
    assert report["enableLog"] == report["externalUi"] == 0
    try:
        report["MsiInstallProductW"] = install(str(candidate), "IFW_CUTOVER_TEST=1 IFW_ROLLBACK=1 REBOOT=ReallySuppress")
    finally:
        ui_record(None, 0, None, ctypes.byref(previous))
        enable_log(0, None, 0)
    report.update(stock=registration(STOCK), successor=registration(SUCCESSOR), originalSha256=sha(IMAGE))
    save(area / "boundary.json", report)
    assert_stock()
    assert "observerError" not in report and report["MsiInstallProductW"] == 1603
    indices = [report["actions"].index(name) for name in ("Wix4CloseApplications_X64", *boundaries)]
    assert indices == sorted(indices) and all(report["starts"][name]["created"] for name in boundaries)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("client", "external", "boundary"))
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    if not __debug__ or os.environ.get("COMPUTERNAME") != "IFW-QA25" or not ctypes.windll.shell32.IsUserAnAdmin():
        raise SystemExit("Use the offline disposable IFW-QA25 administrator without Python optimization.")
    subprocess.run(["powershell.exe", "-NoProfile", "-Command",
                    "if (@(Get-NetAdapter).Count -ne 0 -or @(Get-Process ImmichFolderWatch -ea SilentlyContinue).Count "
                    "-or -not (Get-CimInstance Win32_ComputerSystem).HypervisorPresent) {exit 1}"], check=True)
    candidate = args.candidate.resolve(strict=True)
    assert sha(candidate) == MSI_HASH
    assert_stock()
    area = WORK / ("image-sharing-" + args.mode)
    area.mkdir()
    save(area / "inputs.json", {"source": sha(Path(__file__)), "candidate": sha(candidate), "apphost": sha(IMAGE)})
    if args.mode == "boundary":
        observe(area, candidate)
        return
    if args.mode == "client":
        for label, access, share, blocked in (("attributes-only", 0x80, 4, False), ("read-delete-share", GENERIC_READ, 4, True),
                                              ("delete-delete-share", 0x10000, 4, True), ("read-sharing", GENERIC_READ, 5, False)):
            result = matrix(area, label, access, share)
            save(area / (label + ".json"), result)
            for name in ("original", "alias", "renamed", "renamedAlias"):
                assert result[name]["created"] != blocked
                if blocked:
                    assert result[name]["error"] == 32
    transaction(args.mode, area, candidate, True)
    if args.mode == "client":
        transaction(args.mode, area, candidate, False)


if __name__ == "__main__":
    main()

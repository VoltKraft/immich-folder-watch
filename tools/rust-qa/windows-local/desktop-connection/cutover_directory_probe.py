"""Measure the existing imported worker's NTFS directory admission through Windows Installer."""
import ctypes
from ctypes import wintypes
import json
from pathlib import Path
import time

KERNEL = ctypes.WinDLL("kernel32", use_last_error=True)
MSI = ctypes.WinDLL("msi")
INVALID = ctypes.c_void_p(-1).value


def api(library, name, return_type, *arguments):
    function = getattr(library, name)
    function.restype = return_type
    function.argtypes = arguments
    return function


CREATE = api(KERNEL, "CreateFileW", wintypes.HANDLE, wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
             ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
CLOSE = api(KERNEL, "CloseHandle", wintypes.BOOL, wintypes.HANDLE)
INSTALL = api(MSI, "MsiInstallProductW", wintypes.UINT, wintypes.LPCWSTR, wintypes.LPCWSTR)
LOG = api(MSI, "MsiEnableLogW", wintypes.UINT, wintypes.DWORD, wintypes.LPCWSTR, wintypes.DWORD)
UI = api(MSI, "MsiSetInternalUI", wintypes.UINT, wintypes.UINT, ctypes.c_void_p)
CALLBACK = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, wintypes.UINT, wintypes.UINT)
OBSERVE = api(MSI, "MsiSetExternalUIRecord", wintypes.UINT, ctypes.c_void_p, wintypes.DWORD,
              ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p))
FIELD = api(MSI, "MsiRecordGetStringW", wintypes.UINT, wintypes.UINT, wintypes.UINT,
            wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD))


def open_directory(directory, access):
    # Both opens use normal directory semantics and leave the directory unchanged.
    return CREATE(str(directory), access, 3, None, 3, 0x02000000 | 0x00200000, None)


def worker_directory_open(directory):
    handle = open_directory(directory, 0x100000 | 0x80 | 1)
    if handle == INVALID:
        return ctypes.get_last_error()
    CLOSE(handle)
    return 0


def exercise(stage, directory, msi, log, volume):
    state = log.parent
    report = {"stage": stage, "directoryId": directory.stat().st_ino, "actions": []}
    handle = open_directory(directory, 0x10000)  # DELETE access, never mark for deletion.
    error = ctypes.get_last_error() if handle == INVALID else 0
    report["directoryOpenError"] = error
    name = stage + "-directory-probe"
    def save():
        (volume/(name+".json")).write_text(json.dumps(report,indent=2),encoding="utf-8")
    def standard_worker(phase):
        label = name + "-" + phase
        (state/(label+".ready")).touch(exist_ok=False)
        answer = Path("C:/ifw-ui")/(label+".answer")
        deadline = time.monotonic() + 40
        while not answer.is_file() and time.monotonic() < deadline:
            time.sleep(.1)
        if not answer.is_file():
            raise TimeoutError("The ordinary user's worker did not answer the directory guard.")
    if handle == INVALID:
        save()
        return report
    try:
        if stage == "minor-active":
            raise ValueError("The update could acquire its directory while the imported worker was active.")
        assert worker_directory_open(directory) == 32
        standard_worker("before")
        @CALLBACK
        def observer(_context, message, record):
            if message & 0xff000000 == 0x08000000:
                buf = ctypes.create_unicode_buffer(256)
                length = wintypes.DWORD(len(buf))
                if FIELD(record,1,buf,ctypes.byref(length)) == 0 and buf.value in {
                        "InstallValidate","InstallExecute","InstallFinalize","TrialFailure"}:
                    report["actions"].append({"name":buf.value, "directoryOpenError":worker_directory_open(directory)})
            return 0
        prior = ctypes.c_void_p()
        UI(2, None)
        assert LOG(0xffff,str(log),2) == 0
        assert OBSERVE(ctypes.cast(observer,ctypes.c_void_p),1 << 8,None,ctypes.byref(prior)) == 0
        try:
            properties = "REINSTALL=ALL REINSTALLMODE=vamus REBOOT=ReallySuppress"
            if stage == "minor-rollback":
                properties += " IFW_ROLLBACK=1"
            report["installerExit"] = INSTALL(str(msi), properties)
        finally:
            OBSERVE(None,0,None,ctypes.byref(prior))
            LOG(0,None,0)
        report["directoryAfter"] = directory.stat().st_ino
        report["afterOpenError"] = worker_directory_open(directory)
        save()
        standard_worker("after")
    finally:
        CLOSE(handle)
        save()
    assert report["afterOpenError"] == 32
    assert report["directoryAfter"] == report["directoryId"]
    assert report["actions"] and all(a["directoryOpenError"] == 32 for a in report["actions"])
    return report

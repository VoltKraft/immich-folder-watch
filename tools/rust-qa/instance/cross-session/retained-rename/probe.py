"""Observe held and newly opened NTFS files across a single Windows rename."""
import argparse
from contextlib import contextmanager
import ctypes as c
from ctypes import wintypes as w
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile


GENERIC_READ = 0x80000000
GENERIC_WRITE = 0x40000000
READ_ATTRIBUTES = 0x80
DELETE = 0x10000
SHARE_READ = 1
SHARE_DELETE = 4
SHARE_ALL = 7
OPEN_EXISTING = 3
OPEN_REPARSE_POINT = 0x00200000
FILE_ID_INFO = 18
ACCOUNT = Path(r"C:\Users\ifw-test")
INPUTS = {
    "original.yaml": "b1e69783e1c277a896b74810190d0c5362f4f4df403e7be63bfe623d8a394404",
    "checked.yaml": "71260f4346c163674593c172e5b78ef8eb959d463be13de7a4afa2755c3c6a4b",
}


def require(value, detail):
    if not value:
        raise ValueError(detail)


def sha(data):
    return hashlib.sha256(data).hexdigest()


kernel = c.WinDLL("kernel32", use_last_error=True)


def api(name, argtypes, result=w.BOOL):
    fn = getattr(kernel, name)
    fn.argtypes = argtypes
    fn.restype = result
    return fn


open_file = api("CreateFileW", [w.LPCWSTR, w.DWORD, w.DWORD, w.LPVOID, w.DWORD, w.DWORD, w.HANDLE], w.HANDLE)
close = api("CloseHandle", [w.HANDLE])
get_info = api("GetFileInformationByHandleEx", [w.HANDLE, c.c_int, w.LPVOID, w.DWORD])
set_info = api("SetFileInformationByHandle", [w.HANDLE, c.c_int, w.LPVOID, w.DWORD])
seek = api("SetFilePointerEx", [w.HANDLE, c.c_int64, c.POINTER(c.c_int64), w.DWORD])
read_file = api("ReadFile", [w.HANDLE, w.LPVOID, w.DWORD, c.POINTER(w.DWORD), w.LPVOID])
volume_info = api("GetVolumeInformationByHandleW", [w.HANDLE, w.LPWSTR, w.DWORD, c.POINTER(w.DWORD),
                                                   c.POINTER(w.DWORD), c.POINTER(w.DWORD), w.LPWSTR, w.DWORD])
INVALID = w.HANDLE(-1).value


def check(ok):
    if not ok:
        raise c.WinError(c.get_last_error())


@contextmanager
def held(path, access, sharing):
    handle = open_file(str(path), access, sharing, None, OPEN_EXISTING, OPEN_REPARSE_POINT, None)
    if handle == INVALID:
        raise c.WinError(c.get_last_error())
    try:
        yield handle
    finally:
        check(close(handle))


def file_id(handle):
    identity = c.create_string_buffer(24)
    check(get_info(handle, FILE_ID_INFO, identity, len(identity)))
    require(any(identity.raw[:8]) and any(identity.raw[8:]), "Missing NTFS file identity")
    return identity.raw.hex()


def raw_state(handle):
    check(seek(handle, 0, None, 0))
    payload = c.create_string_buffer(4097)
    count = w.DWORD()
    check(read_file(handle, payload, len(payload), c.byref(count), None))
    require(count.value < len(payload), "Unexpected source length")
    return {"id": file_id(handle), "bytesHex": payload.raw[:count.value].hex()}


def named(path, access):
    try:
        with held(path, access, SHARE_ALL) as handle:
            if access == READ_ATTRIBUTES:
                return {"id": file_id(handle)}
            return raw_state(handle) if access == GENERIC_READ else {"opened": True}
    except OSError as error:
        return {"error": error.winerror}


def peer(root):
    return {"pid": os.getpid(), "entries": sorted(os.listdir(root)), "files": {
        path.name: {"identity": named(path, READ_ATTRIBUTES), "read": named(path, GENERIC_READ),
                    "write": named(path, GENERIC_WRITE)}
        for path in (root / "config.yaml", root / "draft.yaml", root / "writer.lock")}}


def inspect(root):
    run = subprocess.run([sys.executable, "-IB", __file__, "--peer", str(root)],
                         check=True, capture_output=True, text=True, timeout=20)
    result = json.loads(run.stdout)
    require(result["pid"] != os.getpid(), "Expected an independent file observer")
    return result


class Rename(c.Structure):
    _fields_ = [("flags", w.DWORD), ("parent", w.HANDLE), ("length", w.DWORD), ("first", w.WCHAR)]


def replace(handle, target, info, flags):
    encoded = str(target).encode("utf-16le")
    # Win32 accepts an absolute, NUL-terminated path. The counted byte length
    # excludes the terminator; reserve the full WCHAR in the input buffer.
    size = max(c.sizeof(Rename), Rename.first.offset + len(encoded) + c.sizeof(w.WCHAR))
    raw = c.create_string_buffer(size)
    header = Rename.from_buffer(raw)
    header.flags = flags
    header.length = len(encoded)
    c.memmove(c.addressof(raw) + Rename.first.offset, encoded, len(encoded))
    result = set_info(handle, info, raw, size)
    return 0 if result else c.get_last_error()


def initialize(path, contents):
    with path.open("xb") as output:
        output.write(contents)
        output.flush()
        os.fsync(output.fileno())


def trial(root, payloads, info, flags, delete_sharing, guard_data):
    root.mkdir()
    live, draft = root / "config.yaml", root / "draft.yaml"
    initialize(live, payloads["original.yaml"])
    initialize(draft, payloads["checked.yaml"])
    guard = root / "writer.lock"
    initialize(guard, b"")
    read_share = 0 if guard_data else SHARE_READ
    share = read_share | (SHARE_DELETE if delete_sharing else 0)
    old_access = GENERIC_READ | GENERIC_WRITE | DELETE if guard_data else GENERIC_READ
    draft_access = old_access | DELETE
    with held(guard, GENERIC_READ | GENERIC_WRITE, 0), held(live, old_access, share) as old, \
         held(draft, draft_access, read_share | SHARE_DELETE) as new:
        fs = c.create_unicode_buffer(32)
        check(volume_info(old, None, 0, None, None, None, fs, len(fs)))
        require(fs.value == "NTFS", "Expected an NTFS guest volume")
        out = {"informationClass": info, "flags": flags, "targetShareMode": share,
               "guardData": guard_data, "targetAccess": old_access, "sourceAccess": draft_access,
               "sourceShareMode": read_share | SHARE_DELETE,
               "filesystem": fs.value, "before": {"original": raw_state(old), "draft": raw_state(new)},
               "namedBefore": inspect(root)}
        out["error"] = replace(new, live, info, flags)
        out["after"] = {"original": raw_state(old), "draft": raw_state(new)}
        out["namedAfter"] = inspect(root)
    out["released"] = inspect(root)
    return out


def guest_user():
    require(os.environ.get("COMPUTERNAME") == "IFW-QA25" and os.environ.get("USERNAME", "").lower() == "ifw-test"
            and os.environ.get("SESSIONNAME", "").lower() == "console" and Path.home() == ACCOUNT,
            "Requires the disposable ifw-test console")
    require(c.sizeof(w.HANDLE) == 8 and Rename.first.offset == 20, "Expected the x64 Windows ABI")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--peer", type=Path)
    args = parser.parse_args()
    guest_user()
    if args.peer:
        require(args.peer.parent.parent == ACCOUNT and args.peer.parent.name.startswith("ifw-retained-rename-"),
                "Foreign writer fixture")
        print(json.dumps(peer(args.peer)))
        return
    payloads = {name: (Path(__file__).parent / name).read_bytes() for name in INPUTS}
    require({name: sha(data) for name, data in payloads.items()} == INPUTS, "Unexpected input YAML")
    root = Path(tempfile.mkdtemp(prefix="ifw-retained-rename-", dir=ACCOUNT))
    rows = []
    for kind, info, flags in [("ordinary", 3, 1), ("extended", 22, 1), ("posix", 22, 3)]:
        for guard_data in (False, True):
            for sharing in (False, True):
                case = kind + ("-guarded" if guard_data else "-read") + ("-delete" if sharing else "-keep")
                rows.append(trial(root / case, payloads, info, flags, sharing, guard_data))
    print(json.dumps({"host": platform.version(), "architecture": platform.machine(),
                      "pid": os.getpid(), "observations": rows, "inputs": INPUTS,
                      "probeSha256": sha(Path(__file__).read_bytes())}, indent=2))


if __name__ == "__main__":
    main()

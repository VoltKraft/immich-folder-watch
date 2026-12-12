"""Read the two public AppModel identifiers of the held covering Windows app host."""
import ctypes as c
from ctypes import wintypes as w
import os
from pathlib import PureWindowsPath
import re

from common import require

# Character limits exclude the terminating null. Win32 returns the required length including it.
FIELDS = {"GetPackageFamilyName": (64, 15700), "GetApplicationUserModelId": (130, 15703)}
QUERY_LIMITED_INFORMATION = 0x1000


def qualified(view):
    name = view["basename"]
    return isinstance(name, str) and name.casefold() == "wwahost.exe" and view["class"] == "Windows.UI.Core.CoreWindow"


def safe_value(value, limit):
    return isinstance(value, str) and 0 < len(value) <= limit and re.fullmatch(r"[A-Za-z0-9_.!\-]+", value) is not None


def query(function, handle, limit, absent):
    size = w.UINT()
    code = function(handle, c.byref(size), None)
    if code == 122:  # ERROR_INSUFFICIENT_BUFFER
        if not 2 <= size.value <= limit + 1:
            return {"status": "invalidResult", "win32Error": code}
        buffer = c.create_unicode_buffer(size.value)
        code = function(handle, c.byref(size), buffer)
        if code == 0 and 2 <= size.value <= len(buffer) and size.value == len(buffer.value) + 1 and safe_value(buffer.value, limit):
            return {"status": "observed", "value": buffer.value}
    if code == absent:
        return {"status": "absent", "win32Error": code}
    if code == 0:
        return {"status": "invalidResult", "win32Error": code}
    return {"status": "error", "win32Error": code}


def verify_fields(fields):
    require(set(fields) == set(FIELDS), "Unexpected AppModel queries")
    for key, (limit, absent) in FIELDS.items():
        row = fields[key]
        status, code = row["status"], row.get("win32Error")
        if status == "observed":
            require(set(row) == {"status", "value"} and safe_value(row["value"], limit), "Unexpected AppModel identifier")
        else:
            require(set(row) == {"status", "win32Error"} and type(code) is int and 0 <= code <= 0x7fffffff
                    and (status == "absent" and code == absent or status == "error" and code not in (0, absent)
                         or status == "invalidResult" and code in (0, 122)), "Unexpected AppModel return code")


def held_witness(samples, handle, target, probe):
    from native import checked
    api = samples.api
    require(api.process_id(handle) == target["pid"], "The AppModel handle identifies a different process")
    created = api.process_identity(handle)
    require(created > 0, "Missing app host process creation time")
    size = w.DWORD(32768)
    name = c.create_unicode_buffer(size.value)
    checked(samples.desk.image(handle, 0, name, c.byref(size)))
    require(PureWindowsPath(name.value) == PureWindowsPath(os.environ["SystemRoot"], "System32", "WWAHost.exe"),
            "The held process differs from the system app host")
    kind = c.create_unicode_buffer(256)
    require(samples.desk.window_class(target["hwnd"], kind, len(kind)) and kind.value == "Windows.UI.Core.CoreWindow",
            "The held app host no longer owns the original window class")
    # A held process object pins the PID across both physical reads and both AppModel queries.
    return {**probe(), "pid": target["pid"], "tid": target["tid"], "created100ns": created}


def observe(samples, target, probe):
    from native import bind, checked
    api = samples.api
    handle = checked(api.open(QUERY_LIMITED_INFORMATION, False, target["pid"]))
    try:
        before = held_witness(samples, handle, target, probe)
        fields = {}
        for key, (limit, absent) in FIELDS.items():
            function = bind(api.kernel, key, w.LONG, w.HANDLE, c.POINTER(w.UINT), w.LPWSTR)
            fields[key] = query(function, handle, limit, absent)
        after = held_witness(samples, handle, target, probe)
        require(before == after, "The covering process changed during its AppModel queries")
        verify_fields(fields)
        return {"before": before, "after": after, "queries": fields}
    finally:
        checked(api.close(handle))


def verify(row, target, physical):
    expected = {**physical, "pid": target["pid"], "tid": target["tid"]}
    before = row["before"]
    require(set(row) == {"before", "after", "queries"} and type(before.get("created100ns")) is int
            and before["created100ns"] > 0 and before == row["after"] == {**expected, "created100ns": before["created100ns"]},
            "The AppModel process lifetime or original physical foreground differs")
    verify_fields(row["queries"])

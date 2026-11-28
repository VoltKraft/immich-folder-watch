"""Read the primary tokens of the owned normal sender and its verified Explorer shell."""

from contextlib import ExitStack
import ctypes as c
from ctypes import wintypes as w
import os

SOURCE = "tools/rust-qa/windows-services/toast_token_context.py"
LEVELS = ((0x6000, "other"), (0x5000, "protected-process"), (0x4000, "system"), (0x3000, "high"),
          (0x2100, "medium-plus"), (0x2000, "medium"), (0x1000, "low"), (0, "untrusted"))


def integrity_class(label):
    # TOKEN_MANDATORY_LABEL uses a mandatory label SID (S-1-16) with one subauthority.
    if len(label) != 12 or label[:8] != bytes((1, 1, 0, 0, 0, 0, 0, 16)):
        raise ValueError("Unexpected mandatory label")
    rid = int.from_bytes(label[8:], "little")
    return next(name for minimum, name in LEVELS if rid >= minimum)


def sid_bytes(buffer, used):
    # Both TOKEN_USER and TOKEN_MANDATORY_LABEL begin with SID_AND_ATTRIBUTES.
    pointer = c.c_void_p.from_buffer(buffer).value
    start = c.addressof(buffer)
    end = start + used
    if (not pointer or used > c.sizeof(buffer) or pointer < start + c.sizeof(c.c_void_p) + 4
            or pointer > end - 8):
        raise ValueError("Token information did not contain a SID")
    revision, count = c.string_at(pointer, 2)
    length = 8 + count * 4
    if revision != 1 or not 1 <= count <= 15 or length > end - pointer:
        raise ValueError("Invalid token SID length")
    return c.string_at(pointer, length)


class TokenReader:
    def __init__(self):
        from win32 import bind
        adv = c.WinDLL("advapi32", use_last_error=True)
        self.open = bind(adv, "OpenProcessToken", w.BOOL, w.HANDLE, w.DWORD, c.POINTER(w.HANDLE))
        self.query = bind(adv, "GetTokenInformation", w.BOOL, w.HANDLE, c.c_int, c.c_void_p, w.DWORD, c.POINTER(w.DWORD))
        self.equal = bind(adv, "EqualSid", w.BOOL, c.c_void_p, c.c_void_p)

    def token(self, api, stack, process):
        from native import checked
        handle = w.HANDLE()
        checked(self.open(process, 0x0008, c.byref(handle)))  # TOKEN_QUERY
        stack.callback(lambda: checked(api.close(handle)))
        return handle

    def sid(self, token, info_class):
        from native import checked
        size = w.DWORD()
        if self.query(token, info_class, None, 0, c.byref(size)) or c.get_last_error() != 122:
            raise c.WinError(c.get_last_error())
        if not c.sizeof(c.c_void_p) + 4 <= size.value <= 65536:
            raise ValueError("Invalid token information size")
        buffer = c.create_string_buffer(size.value)
        checked(self.query(token, info_class, buffer, len(buffer), c.byref(size)))
        return sid_bytes(buffer, size.value)

    def compare(self, api, stack, sender, explorer):
        own = self.token(api, stack, sender)
        shell = self.token(api, stack, explorer)
        # User SIDs exist only in memory for EqualSid. Read the shell label only for the same account.
        same = bool(self.equal(self.sid(own, 1), self.sid(shell, 1)))  # TokenUser
        return (same, integrity_class(self.sid(own, 25)),  # TokenIntegrityLevel
                integrity_class(self.sid(shell, 25)) if same else None)


def observe(api, desk, session, proc):
    from notification_host import HOST_FIELDS, ShellWitness
    try:
        with ExitStack() as stack:
            shell = ShellWitness(api, desk, session, os.environ["SystemRoot"], stack)
            before = shell.sample()
            handle = int(proc._handle)
            if (api.process_id(handle) != proc.pid or desk.pid_session(proc.pid) != session
                    or not before["verified"] or shell.pid == proc.pid):
                return {"status": "unavailable", "reason": "process-or-shell-unverified"}
            same, own_level, shell_level = TokenReader().compare(api, stack, handle, shell.handle)
            after = shell.sample()
            if not after["verified"] or any(before[k] != after[k] for k in HOST_FIELDS):
                return {"status": "unavailable", "reason": "shell-changed"}
            explorer = dict(pid=shell.pid, session=before["taskbar_session"])
            if same:
                explorer["integrity"] = shell_level
            return dict(status="observed", sameUser=same, sender=dict(pid=proc.pid, session=session, integrity=own_level),
                        explorer=explorer)
    except (OSError, ValueError):
        return {"status": "unavailable", "reason": "query-unavailable"}


def verify(sample, sender_pid, session):
    if sample.get("status") == "unavailable" and set(sample) == {"status", "reason"} and sample["reason"] in (
            "process-or-shell-unverified", "shell-changed", "query-unavailable"):
        return
    if (set(sample) != {"status", "sender", "explorer", "sameUser"} or sample["status"] != "observed"
            or type(sample["sameUser"]) is not bool):
        raise ValueError("Invalid normal-sender token observation")
    for key in ("sender", "explorer"):
        row = sample[key]
        keys = {"pid", "session", "integrity"} if key == "sender" or sample["sameUser"] else {"pid", "session"}
        if (set(row) != keys or type(row["pid"]) is not int or not 0 < row["pid"] <= 0xffffffff
                or type(row["session"]) is not int or row["session"] != session
                or (key == "sender") != (row["pid"] == sender_pid)
                or ("integrity" in keys and row["integrity"] not in {name for _, name in LEVELS})):
            raise ValueError("Unexpected sender or Explorer identity or integrity class")

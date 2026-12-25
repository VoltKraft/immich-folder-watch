"""GDB child-only supervisor for the marked storage_startup publication fixture."""
import fcntl
import json
import os
from pathlib import Path
import signal

import gdb


area = Path(os.environ["IFW_PUBLICATION_AREA"]).resolve(strict=True)
binary = Path(os.environ["IFW_PUBLICATION_ELF"]).resolve(strict=True)
label = os.environ["IFW_PUBLICATION_STOP"]
if (area / "qa.marker").read_bytes() != b"ifw-recovery-profile-v1" or binary.name != "storage_startup":
    raise ValueError("Expected the marked private publication fixture and release example")
profile = area / "profile"
pending = profile / "settings-transactions"
history = profile / "ifw-applied-0000000000000192"
prepare = profile / "ifw-preparing-0000000000000192"
result = {"events": [], "stopped": False}
events = []
gdb.events.stop.connect(lambda stop: events.append(dict(stop.details)))
active = {}


def register(name):
    return int(gdb.parse_and_eval("$" + name))


def dirfd(pid, value):
    return Path(os.readlink(f"/proc/{pid}/fd/{value}"))


def filename(inferior, address):
    # Only read the exact NUL-terminated basename argument of the observed call.
    value = bytearray()
    for offset in range(256):
        byte = bytes(inferior.read_memory(address + offset, 1))
        if byte == b"\x00":
            return os.fsdecode(bytes(value))
        value.extend(byte)
    raise ValueError("Rename did not use an ordinary basename")


def rename(pid, inferior):
    src = dirfd(pid, register("rdi")) / filename(inferior, register("rsi"))
    dest = dirfd(pid, register("rdx")) / filename(inferior, register("r10"))
    flags = register("r8")
    edges = {
        (prepare, pending, 1): "reserve",
        (profile / "config.yaml", pending / "exchange.yaml", 2): "exchange",
        (pending, history, 1): "retire",
    }
    if found := edges.get((src, dest, flags)):
        return {"operation": found, "from": str(src), "to": str(dest), "flags": flags}
    return None


def receipt():
    if label.startswith("fail-"):
        wanted = (label.removeprefix("fail-"), "entry")
    else:
        timing, operation = label.split("-", 1)
        wanted = (operation, {"before": "entry", "after": "return"}[timing])
    for cmd in ("set pagination off", "set confirm off", "set disable-randomization off",
                "set print thread-events off", "catch syscall renameat2 fsync"):
        gdb.execute(cmd, to_string=True)
    gdb.execute("run", to_string=True)
    while inferior := gdb.selected_inferior():
        if not inferior.pid:
            break
        pid = inferior.pid
        if Path(f"/proc/{pid}/exe").resolve(strict=True) != binary:
            raise ValueError("Debugger selected a different executable")
        thread = gdb.selected_thread().ptid[1]
        stop, = events
        events.clear()
        kind = stop["reason"]
        if kind not in ("syscall-entry", "syscall-return"):
            raise ValueError("Unexpected debugger event " + repr(stop))
        timing = kind.removeprefix("syscall-")
        syscall = stop["syscall-name"]
        if timing == "entry":
            row = None
            if syscall == "renameat2":
                row = rename(pid, inferior)
            elif syscall == "fsync":
                fd = register("rdi")
                path = dirfd(pid, fd)
                if path in (pending, profile):
                    row = {"operation": "sync-pending" if path == pending else "sync-profile",
                           "path": str(path), "fd": fd}
            active[thread] = row
        else:
            row = active.pop(thread)
        if row is not None:
            event = dict(row, syscall=syscall, timing=timing, thread=thread, pid=pid)
            if timing == "return":
                event["kernelResult"] = register("rax")
            result["events"].append(event)
            if not result["stopped"] and (row["operation"], timing) == wanted:
                result["stopped"] = True
                with (profile / "writer.lock").open("r+b") as fd:
                    try:
                        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    except BlockingIOError:
                        result["writerBusyAtStop"] = True
                    else:
                        raise ValueError("The stopped editor did not retain its writer lock")
                if label.startswith("fail-"):
                    # Execute the real fsync with a bad descriptor in this child.
                    # No filesystem, kernel, product binary or persistent setting changes.
                    if syscall != "fsync" or timing != "entry":
                        raise ValueError("Wrong fault boundary")
                    gdb.execute("set $rdi = -1", to_string=True)
                    event["injectedFd"] = -1
                else:
                    # The kernel has not performed a syscall observed at entry.
                    # At return, require the real rename to have succeeded.
                    if timing == "return" and event["kernelResult"] != 0:
                        raise ValueError("Rename failed before the intended stop")
                    result["pid"] = pid
                    os.kill(pid, signal.SIGKILL)
        gdb.execute("continue", to_string=True)
    if not result["stopped"]:
        raise ValueError("The requested boundary was never reached")
    if label.startswith("fail-"):
        if not any(e.get("injectedFd") == -1 for e in result["events"]):
            raise ValueError("Missing descriptor fault")
        op = label.removeprefix("fail-")
        if not any(e["operation"] == op and e.get("kernelResult") == -9 for e in result["events"]):
            raise ValueError("The kernel did not return EBADF from the target fsync")
        if any(e["operation"] == "exchange" for e in result["events"]):
            raise ValueError("Attempted exchange following a failed durability barrier")
    result["exit"] = str(gdb.parse_and_eval("$_exitcode"))
    result["signal"] = str(gdb.parse_and_eval("$_exitsignal"))
    if label.startswith(("before-", "after-")) and result["signal"] != str(signal.SIGKILL.value):
        raise ValueError("Expected a genuine kernel SIGKILL")
    if label.startswith("fail-") and result["exit"] in ("0", "void"):
        raise ValueError("Expected the recovery CLI to reject the failing fsync")


try:
    receipt()
finally:
    with (area / (label + "-syscalls.json")).open("x") as out:
        json.dump(result, out, indent=2)
        out.write("\n")

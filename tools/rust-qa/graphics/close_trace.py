"""Read the device and lifecycle records up to the first explicit reopen."""
import re


def closed_root(prefix: bytes, expected_root: int | None) -> int:
    lines = prefix.decode("utf-8").splitlines()
    events = [line for line in lines if line.startswith(("GRAPHICS_CLOSE_", "GRAPHICS_DESTROY ", "GRAPHICS_LOST ",
                                                         "GRAPHICS_ERROR ", "GRAPHICS_RETRY ", "WINDOW_RELEASED "))]
    request = re.fullmatch(r"GRAPHICS_CLOSE_REQUEST generation=1 root=([1-9]\d*)", events[0]) if events else None
    if not request or len(events) != 7:
        raise ValueError("Incomplete root close, device destruction and release")
    root = int(request[1])
    if ((expected_root is not None and root != expected_root)
            or events[1:6] != ["GRAPHICS_DESTROY generation=1", "GRAPHICS_LOST generation=1 reason=Destroyed",
                               f"GRAPHICS_CLOSE_APPLIED generation=1 root={root} intent=HiddenByUser",
                               "GRAPHICS_ERROR device_lost=true detail=None",
                               "GRAPHICS_RETRY generation=1"]
            or not re.fullmatch(r"WINDOW_RELEASED passes=\d+", events[6])
            or [line for line in lines if line.startswith("GRAPHICS_ATTEMPT ")] !=
               ["GRAPHICS_ATTEMPT generation=1 policy=preferred"]):
        raise ValueError("The original root or renderer changed before the explicit Open")
    return root

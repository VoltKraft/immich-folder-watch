"""Reduce editor failures to trusted observer sites and fixed categories in the Live guest."""
SITES = {
    "/mnt/activation.py": ("primary", "surface", "visible", "settings", "reopen", "checked"),
    "/mnt/drivers/prototype/flatpak/login_profiles.py": (
        "editor", "images", "apps", "entry", "checked", "click", "set_current", "send", "wait_quit", "rows"),
    "/mnt/drivers/prototype/flatpak/gnome_trial.py": ("bus_names", "control", "command", "installed_worker"),
    "/mnt/drivers/performance/session.py": ("checked_start",),
}
KINDS = ("TimeoutError", "TimeoutExpired", "CalledProcessError", "PermissionError", "FileNotFoundError",
         "RuntimeError", "ValueError", "AssertionError", "AttributeError", "Error", "ImportError")
SIGNALS = {
    "panic": (b"panicked", b"segmentation fault"),
    "permission": (b"permission denied", b"operation not permitted"),
    "display": (b"failed to connect to wayland", b"cannot open display", b"no wayland display"),
    "graphics": (b"vulkan", b"wgpu", b"egl", b"graphics device"),
    "accessibility": (b"at-spi", b"atspi", b"accesskit"),
    "sessionBus": (b"dbus", b"d-bus", b"portal"),
}


def filtered(record):
    """Revalidate the user observer's diagnostic before copying it to the serial port."""
    if not isinstance(record, dict):
        return {}
    site = record.get("site")
    line = record.get("line")
    known = any(site in sites for sites in SITES.values())
    return dict(site=site if known else "other",
                line=line if known and type(line) is int and 0 < line < 1024 else 0,
                error=record.get("error") if record.get("error") in KINDS else "other",
                **{name: record.get(name) is True for name in ("database", "entry", "log", *SIGNALS)})


def failure(error, home, profile, entry):
    """Follow context-manager frames into the pinned observer without exporting exception text."""
    frame = error.__traceback__
    record = dict(error=type(error).__name__)
    while frame:
        code = frame.tb_frame.f_code
        if code.co_name in SITES.get(code.co_filename, ()):
            record.update(site=code.co_name, line=frame.tb_lineno)
        frame = frame.tb_next
    try:
        record["database"] = (profile/"active/sync-state.db").is_file()
        record["entry"] = entry.is_file()
        with (home/"initial.log").open("rb") as stream:
            data = stream.read(16384).lower()
        record["log"] = bool(data)
        record.update({name: any(token in data for token in tokens) for name, tokens in SIGNALS.items()})
    except OSError:
        pass
    return filtered(record)

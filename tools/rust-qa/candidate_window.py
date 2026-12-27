"""Refuse private candidate uploads that could consume the source retention margin."""

import os
import sys
import time


def number(name):
    """Read an unsigned decimal field from the hosted job or its prerequisite."""
    value = os.environ.get(name, "")
    if not value.isascii() or not value.isdecimal():
        raise SystemExit(f"Missing or invalid {name}")
    return int(value)


def main():
    """Check before building. All uploads in a checked job must finish within 90 minutes."""
    if number("GITHUB_RUN_ATTEMPT") != 1:
        raise SystemExit("Use a fresh candidate run so all artifacts share one attempt")
    if number("GITHUB_RETENTION_DAYS") < 14:
        raise SystemExit("The repository must allow the full 14 days for candidate inputs")
    if sys.argv[1:] == ["windows"]:
        # Bound queue delays across the Windows jobs. The Linux uploads share one job per target.
        if not 0 <= int(time.time()) - number("WINDOW_START") < 20 * 3600:
            raise SystemExit("Windows candidate window elapsed or clocks disagree. Start a fresh run")
    elif sys.argv[1:] != ["linux"]:
        raise SystemExit("Expected windows or linux")


if __name__ == "__main__":
    main()

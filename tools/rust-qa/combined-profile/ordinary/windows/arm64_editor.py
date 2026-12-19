"""Observe the newly linked ordinary ARM64 editor on the runner's unlocked input desktop."""
import argparse
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from native_arm64 import QA, binaries, require_host
from source_index import digest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compiler", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--compiler-sha256", required=True, help="digest of the original receipt from this job")
    args = parser.parse_args()
    revision = require_host()
    if digest(args.compiler / "compiler.json") != args.compiler_sha256:
        raise ValueError("The ARM64 compiler receipt has changed since the native trial started")
    compiler, images = binaries(args.compiler, revision)
    area = args.output.resolve()
    if area.is_relative_to(args.compiler.resolve()):
        parser.error("Choose a fresh editor observation directory outside the compiler archive")
    area.mkdir(parents=True, exist_ok=False)
    sys.path[:0] = [str(QA / n) for n in ("windows-performance", "windows-desktop", "windows-launcher")] + [str(QA)]
    from retained_window import ARM64_PROFILE, graphics
    from win32 import Desktop, ordinary_console
    desktop = Desktop()
    context = desktop.context()
    if not ordinary_console(context, "Default"):
        raise ValueError("The ordinary ARM64 observation requires the original unlocked Default desktop")
    observer = QA / "observe-windows-gui.py"
    run_case = runpy.run_path(str(observer))["run_case"]
    subject = images["native-gui-assessment"]
    case = run_case(subject, area, "foreground", False, True, True, retained=True)
    retained = case["retainedWindow"]
    after = desktop.context()
    raw = (area / "foreground.log").read_text(encoding="utf-8")
    if (not ordinary_console(after, "Default") or context["session"] != after["session"]
            or case["application"] != raw.splitlines() or retained["visibility"] != ["hide", "show"]
            or retained["hwnd"] <= 0 or retained["pid"] <= 0):
        raise ValueError("The original ARM64 desktop, root or its graphics trace changed")
    report = dict(revision=revision, run=compiler["run"], attempt=compiler["attempt"],
                  executableSha256=digest(subject), compilerSha256=digest(args.compiler / "compiler.json"),
                  before=context, after=after, case=case, observerSha256=digest(observer))
    graphics(raw, report, before_quit=False, subject=ARM64_PROFILE)
    (area / "result.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()

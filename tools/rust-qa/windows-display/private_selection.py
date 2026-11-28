"""Observe the actual filename selection on a temporary Windows ARM64 input desktop."""
import argparse
import os
from pathlib import Path
import re
import runpy
import sys
import traceback

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
PRIVATE = runpy.run_path(str(HERE / "private_source.py"))
DISPLAY, DESKTOP, TARGET = (PRIVATE[key] for key in ("DISPLAY", "DESKTOP", "TARGET"))
QA, ROOT = DISPLAY["QA"], DISPLAY["ROOT"]
BUILD = ROOT / "artifacts/rust/gui-native" / TARGET
OUTPUT = BUILD / "windows-selection-private"
SUBJECT = DESKTOP["GUI_BINARY"]
READ = DISPLAY["TEXT"]["read"]
WRITE = DISPLAY["write_json"]


def window_lifetime(build):
    profile = (build.get("rendererProfile"), build.get("windowLifetime"))
    if profile == ("ordinary-arm64-dx12", "retained"):
        return "retained"
    if profile == (None, None):
        return "teardown"
    raise ValueError("Unexpected renderer or window lifetime in the verified ARM64 build")


def select_build(current, digest, archived=None):
    lifetime = window_lifetime(current)
    selected = current if archived is None else archived
    if selected["binarySha256"] != digest or selected["target"] != TARGET:
        raise ValueError("The selected GUI differs from its verified native compiler receipt")
    # selection_archive.stage already required the archived profile fields to equal the current receipt.
    if archived is not None:
        if (archived["currentReceiptSha256"] != current["receiptSha256"]
                or any(key in archived and archived[key] != current.get(key) for key in ("rendererProfile", "windowLifetime"))):
            raise ValueError("The archived GUI was staged against a different compiler receipt")
        if lifetime == "retained":
            return {**archived, "rendererProfile": current["rendererProfile"], "windowLifetime": lifetime}
    return selected


def verify_trace(primary, secondary, field, lifetime):
    """Read the original process logs after the normal Quit on the private desktop."""
    pid, client, hwnd = field["primaryPid"], field["secondaryPid"], field["reopenedHwnd"]
    release = r"WINDOW_RELEASED passes=[0-9]+"
    # Allocation and surface negotiation can appear between these events.
    kinds = ("LAUNCHER_PRIMARY", "GRAPHICS_ATTEMPT", "GRAPHICS_READY", "ADAPTER", "GRAPHICS_LOST",
             "GRAPHICS_ERROR", "GRAPHICS_RETRY", "GRAPHICS_UNAVAILABLE", "LAUNCHER_OPEN", "WINDOW_HIDDEN",
             "WINDOW_RELEASED", "WINDOW_FOREGROUND_REQUEST", "DRAINED")
    events = [row for row in primary.splitlines() if row.partition(" ")[0] in kinds]
    expected = [f"LAUNCHER_PRIMARY pid={pid}", "GRAPHICS_ATTEMPT generation=1 policy=preferred",
                "GRAPHICS_READY generation=1", r"ADAPTER Dx12 \S+ .+", "WINDOW_HIDDEN" if lifetime == "retained" else release,
                f"LAUNCHER_OPEN client={client}"]
    if lifetime == "teardown":
        expected += ["GRAPHICS_ATTEMPT generation=2 policy=preferred", "GRAPHICS_READY generation=2", r"ADAPTER Dx12 \S+ .+"]
    expected += [f"WINDOW_FOREGROUND_REQUEST pid={pid} hwnd={hwnd} accepted=true", release, r"DRAINED passes=[0-9]+"]
    if (len(events) != len(expected) or not all(re.fullmatch(pattern, row) for pattern, row in zip(expected, events))
            or events[-2].partition("=")[2] != events[-1].partition("=")[2]
            or secondary.splitlines() != [f"LAUNCHER_FOREGROUND_GRANT server={pid} state=granted",
                                          f"LAUNCHER_SECONDARY server={pid}"]):
        raise ValueError("The primary/secondary logs do not show the expected close, device, foreground and drain")


def verify_selection(session, worker, field, name):
    PRIVATE["verify_restoration"](session, name)
    if (session["workerPid"] != worker["pid"] or session["workerExit"] or not session["jobClosed"]
            or not DESKTOP["ordinary_console"](worker["before"], name)
            or not DESKTOP["ordinary_console"](worker["after"], name)
            or worker["before"]["session"] != session["beforeSwitch"]["session"]
            or worker["after"]["session"] != worker["before"]["session"] or worker["exit"]
            or not worker["hiddenWindowDestroyed"] or not worker["profileRemoved"]
            or worker["transport"] != {"status": "observed", "code": 0, "transport": "console"}):
        raise ValueError("Expected the same private worker, console session and completed cleanup")
    if (field["status"] != "passed" or field["binarySha256"].lower() != session["build"]["binarySha256"]
            or field["observerDesktop"] != name or not field["profileRemoved"] or not field["closedAlive"]
            or field["primaryExit"] or field["secondaryExit"] or field.get("primaryTerminated")
            or field.get("secondaryTerminated") or field["primaryPid"] == field["secondaryPid"]):
        raise ValueError("The selection, native launcher identity or private process lifetime differs")
    lifetime = window_lifetime(session["build"])
    closed = field["closedWindow"]
    retained = lifetime == "retained"
    if (field["windowLifetime"] != lifetime or closed["hwnd"] != field["firstHwnd"]
            or closed["visible"] is not False or closed["exists"] is not retained
            or closed["pid"] != (field["primaryPid"] if retained else 0)
            or (closed["tid"] > 0) != retained or (retained and field["reopenedHwnd"] != field["firstHwnd"])):
        raise ValueError("The original HWND after WM_CLOSE differs from the selected build's window lifetime")
    verify_field_stages(field)


def verify_field_stages(field):
    initial = "Grüße – Sommer.jpg"
    for stage, hwnd, value, at, text in (
            ("beforeClose", field["firstHwnd"], initial, 2, "üße"),
            ("afterReopen", field["reopenedHwnd"], initial, 2, "üße"),
            ("afterShiftLeft", field["reopenedHwnd"], initial, 1, "rüße"),
            ("afterReplacement", field["reopenedHwnd"], "Gx – Sommer.jpg", 2, "")):
        state = field["stages"][stage]
        if (state["pid"] != field["primaryPid"] or state["hwnd"] != hwnd or state["foregroundHwnd"] != hwnd
                or not all(state[k] is True for k in ("inputDesktop", "foreground", "focusedElementMatches", "hasKeyboardFocus"))
                or state["value"] != value or state["document"] != value
                or state["selection"] != {"start": at, "text": text}):
            raise ValueError("Unexpected filename focus, document or selection during " + stage)


def observe_worker(api, name, binary, lifetime):
    record = {"pid": os.getpid(), "before": api.context()}
    try:
        record["transport"] = DISPLAY["protocol"](api, record["before"]["session"])
        if not DISPLAY["eligible_input"](record["before"], record["transport"], name):
            raise ValueError("Only the generated private input desktop on the original console may receive keys")
        with api.enumeration_witness(name, record), DISPLAY["private_profile"](OUTPUT, "uia-", record) as profile:
            env = DISPLAY["environment"](profile)
            for key in ("RUNNER_OS", "RUNNER_ARCH", "RUNNER_ENVIRONMENT", "RUNNER_TEMP", "GITHUB_ACTIONS",
                        "GITHUB_REPOSITORY", "GITHUB_REF"):
                env[key] = os.environ[key]
            env["PSModuleAnalysisCachePath"] = str(profile / "ModuleAnalysisCache")
            program, record["observerHosts"] = DISPLAY["select_powershell"](profile, "accessibility", env)
            if not program:
                raise RuntimeError("No local PowerShell host can load UI Automation")
            args = ["-Binary", binary, "-OutputDirectory", OUTPUT / "field", "-HostedDesktop", name,
                    "-QaRoot", QA, "-WindowLifetime", lifetime]
            record["exit"] = DISPLAY["powershell"](program, QA / "windows-text/reopen-selection.ps1",
                                                   args, env, profile, OUTPUT / "observer.log", 150)
        record["after"] = api.context()
        return record["exit"]
    finally:
        WRITE(OUTPUT / "worker.json", record)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--worker-desktop", help=argparse.SUPPRESS)
    parser.add_argument("--window-lifetime", choices=("retained", "teardown"), help=argparse.SUPPRESS)
    parser.add_argument("--archive", action="store_true", help="use the separately verified original compiler archive")
    args = parser.parse_args()
    if (not DISPLAY["hosted"]() or os.getenv("RUNNER_ARCH") != "ARM64"
            or os.getenv("GITHUB_REPOSITORY") != "VoltKraft/immich-folder-watch"
            or os.getenv("GITHUB_REF") != "refs/heads/rewrite/rust"):
        parser.error("Select the hosted Windows ARM64 rewrite runner")
    binary = BUILD / "selection-replay/native-gui-assessment.exe" if args.archive else SUBJECT
    if DESKTOP["pe_machine"](binary) != 0xaa64:
        parser.error("The selected subject must be a native ARM64 image")
    api = DESKTOP["Desktop"]()
    if bool(args.worker_desktop) != bool(args.window_lifetime):
        parser.error("The worker requires the window lifetime from the verified compiler receipt")
    if args.worker_desktop:
        return observe_worker(api, args.worker_desktop, binary, args.window_lifetime)
    OUTPUT.mkdir(exist_ok=False)
    session = dict(verified=False, source=os.environ["GITHUB_SHA"], run=os.environ["GITHUB_RUN_ID"],
                   attempt=os.environ["GITHUB_RUN_ATTEMPT"])
    try:
        current = DISPLAY["TEXT"]["check_build"](TARGET, SUBJECT, BUILD)
        archived = READ(binary.parent / "replay.json") if args.archive else None
        session["build"] = select_build(current, DISPLAY["sha256"](binary), archived)
        lifetime = window_lifetime(session["build"])
        with DESKTOP["named_input_desktop"](api, session) as name:
            flags = ["--archive"] if args.archive else []
            worker_args = [*flags, "--worker-desktop", name, "--window-lifetime", lifetime]
            DESKTOP["run_worker"](Path(__file__).resolve(), worker_args, name, ROOT, session, timeout_seconds=220)
        session["returnedDesktop"] = api.context()
        if session["workerExit"]:
            raise RuntimeError(f"The native selection worker exited {session['workerExit']}. See observer.log and worker.json.")
        field = READ(OUTPUT / "field/selection.json")
        verify_selection(session, READ(OUTPUT / "worker.json"), field, name)
        verify_trace((OUTPUT / "field/primary.log").read_text(encoding="utf-8-sig"),
                     (OUTPUT / "field/secondary.log").read_text(encoding="utf-8-sig"), field, lifetime)
        session["verified"] = True
        return 0
    except Exception:
        session["error"] = traceback.format_exc()
        print(session["error"], file=sys.stderr)
        return 1
    finally:
        WRITE(OUTPUT / "session.json", session)


if __name__ == "__main__":
    sys.exit(main())

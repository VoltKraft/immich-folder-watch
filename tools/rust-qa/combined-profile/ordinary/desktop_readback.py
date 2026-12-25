"""Replay the two Linux ELF identities and their original X11 and Wayland observations."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import struct


PROGRAMS = {"ifw-combined-assessment": "combined-profile", "native-gui-assessment": "gui"}
MACHINES = {"x86_64-unknown-linux-gnu": 62, "aarch64-unknown-linux-gnu": 183}
CASES = {"absent-tray": "Visible Unavailable", "background-quit": "BackgroundStartup Available",
         "background-activate": "BackgroundStartup Available", "foreground": "Visible Available"}
CLOSE = {"x11": "WM_DELETE_WINDOW", "wayland": "compositor Alt+F4"}
FILENAME = "Grüße – Sommer.jpg"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def positive(value):
    return type(value) is int and value > 0


def programs(directory, receipt):
    target = receipt["target"]
    require(receipt["passed"] is True and target in MACHINES, "Expected a successful native Linux compiler receipt")
    require(set(receipt["programs"]) == set(receipt["images"]) == set(PROGRAMS), "Expected both original executables")
    observed = {}
    for name, crate in PROGRAMS.items():
        project = "/project/tools/rust-qa/" + crate
        expected = dict(manifest=project + "/Cargo.toml", source=project + "/src/main.rs",
                        executable=f"/build/{target}/release/{name}")
        require(receipt["programs"][name] == expected, "Wrong Cargo target for " + name)
        file = directory / "bin" / name
        with file.open("rb") as stream:
            header = stream.read(64)
        require(len(header) == 64 and header.startswith(b"\x7fELF\x02\x01\x01")
                and struct.unpack_from("<H", header, 16)[0] in (2, 3)
                and struct.unpack_from("<H", header, 18)[0] == MACHINES[target], "Wrong native ELF architecture: " + name)
        observed[name] = sha(file)
        require(observed[name] == receipt["images"][name]["sha256"], "Wrong executable SHA-256: " + name)
    require(len(set(observed.values())) == len(PROGRAMS), "Both Cargo targets claim the same ELF")
    return observed


def second_launch(record, sidecar, primary):
    require(record == read(sidecar), "Second launch differs from " + sidecar.name)
    owner = record["ownerBefore"]
    require(positive(primary) and record["primaryPid"] == owner["pid"] == primary
            and re.fullmatch(r":\d+\.\d+", owner["busName"]) and record["ownerAfter"] == owner
            and positive(record["secondaryPid"]) and record["secondaryPid"] != primary
            and record["secondaryExit"] == 0 and record["primaryExit"] is None,
            "Secondary process did not return to its original D-Bus owner")


def lifecycle(directory, backend, row):
    case = row["case"]
    messages = (directory / (case + ".log")).read_text(encoding="utf-8").splitlines()
    require(row["exit"] == 0 and messages and messages == row["application"] and "READY " + CASES[case] in messages
            and re.fullmatch(r"DRAINED passes=\d+", messages[-1]), case + ": missing successful original log")
    actions = ["observed startup"]
    visibility = [event for event in row["window_events"] if event["event"] in ("map", "unmap")]
    if case == "background-quit":
        require(not visibility and messages[-1] == "DRAINED passes=0", "Hidden Quit mapped or rendered a window")
    else:
        if case == "background-activate":
            actions.append("SNI Activate")
        actions.extend([CLOSE[backend], "ordinary second launch" if case == "foreground" else "desktop Activate"])
        require([e["event"] for e in visibility][:3] == ["map", "unmap", "map"], case + ": missing visible reopen")
        if backend == "x11":
            require(positive(visibility[0]["window"]) and all(e["window"] == visibility[0]["window"] for e in visibility[:3])
                    and "WINDOW_HIDDEN" in messages, case + ": the X11 window changed across Close")
        else:
            require(any(line.startswith("WINDOW_RELEASED passes=") for line in messages), case + ": missing Wayland release")
    require([s["action"] for s in row["steps"]] == [*actions, "desktop Quit"], case + ": incomplete native actions")
    if case == "foreground":
        second_launch(row["secondLaunch"], directory / "foreground-secondary.json", row["secondLaunch"]["primaryPid"])


def editor_input(directory, backend, data):
    require(data["backend"] == backend and data["password_accessible_text"] == "•••", "Missing masked AT-SPI input")
    selection = read(directory / "selection-reopen.json")
    require(selection == data["selectionReopen"] and selection["close"] == CLOSE[backend], "Wrong selection sidecar or Close")
    primary = selection["primaryPid"]
    second_launch(selection["secondLaunch"], directory / "input-secondary.json", primary)
    for snapshot, filename, password, language, mask in (
            ("initial", "Dateiname", "Kennwort", "English", ""),
            ("after_keyboard_language_switch", "Filename", "Password", "Deutsch", "•••")):
        nodes = data[snapshot]
        require([n.get("process_id") for n in nodes if n["role"] == "application"] == [primary],
                "Accessible application differs from the original editor")
        require(any(n["role"] in ("entry", "text") and n["name"] == filename and n.get("text") == FILENAME for n in nodes)
                and any(n["role"] == "password text" and n["name"] == password and n.get("text") == mask for n in nodes)
                and any(n["role"] in ("button", "push button") and n["name"] == language for n in nodes),
                "Filename, language control or protected field missing from " + snapshot)
    traversal = data["tab_order"]
    require(("Kennwort", "English") in zip(traversal, traversal[1:]),
            "Tab did not move from the password field to the language control")
    clipboard = data["clipboard"]
    owner = clipboard["native_owner_or_selection_serial"]
    require(clipboard["text"] == FILENAME and str(owner).isdecimal() and int(owner) > 0, "Native clipboard round trip failed")
    if backend == "x11":
        require(positive(selection["focusedX11TopLevel"]), "Missing retained X11 input window")
    for stage, value, caret, spans in (("beforeClose", FILENAME, 2, [[2, 5]]), ("afterReopen", FILENAME, 2, [[2, 5]]),
                                      ("afterShiftLeft", FILENAME, 1, [[1, 5]]), ("afterReplacement", "Gx – Sommer.jpg", 2, [])):
        n = selection[stage]
        require(n["name"] == "Filename" and n["role"] in ("entry", "text") and n["focused"] is True
                and (n["text"], n["caret"], n["selections"]) == (value, caret, spans), "Wrong AT-SPI selection at " + stage)
    log = (directory / "input-app.log").read_text(encoding="utf-8").splitlines()
    require(log and re.fullmatch(r"DRAINED passes=[1-9]\d*", log[-1]), "Input editor did not drain after Quit")
    return primary


def desktop(path, backend, target, editor):
    result = read(path)
    directory = path.parent
    require(result["backend"] == backend and result["arch"] == target.split("-")[0]
            and result["binary_sha256"] == editor and result["mesa_present_mode_override"] is None,
            backend + ": backend, architecture, editor digest or ordinary rendering policy differs")
    build_path = directory / "build.json"
    if build_path.exists() or "build" in result:
        build = read(build_path)
        require(build == result.get("build") and build["binary_sha256"] == editor and build["target"] == target,
                backend + ": original desktop build record differs")
    driver = read(directory / "driver.json")
    needed = ["gui/native.py", "gui/desktop_input.py", "gui/wayland.py", "gui/watcher.py",
              "performance/linux.py", "performance/session.py", "performance/x11.py"]
    require(driver == result["driver"] and all("tools/rust-qa/" + file in driver for file in needed)
            and all(re.fullmatch("[0-9a-f]{64}", digest) for digest in driver.values()), "Incomplete original driver record")
    require([row["case"] for row in result["runs"]] == list(CASES), "Expected all four native lifecycle cases")
    for row in result["runs"]:
        lifecycle(directory, backend, row)
    primary = editor_input(directory, backend, result["input"])
    return dict(resultsSha256=sha(path), driverSha256=sha(directory / "driver.json"),
                selectionSha256=sha(directory / "selection-reopen.json"), display=result["display_server"],
                lifecycle=list(CASES), inputPrimary=primary)


def replay(native, x11, wayland):
    source = native / "native.json"
    receipt = read(source)
    binaries = programs(native, receipt)
    target = receipt["target"]
    observations = {backend: desktop(path, backend, target, binaries["native-gui-assessment"])
                    for backend, path in (("x11", x11), ("wayland", wayland))}
    require(read(x11.parent / "driver.json") == read(wayland.parent / "driver.json"), "Different X11 and Wayland observers")
    return dict(revision=receipt["revision"], target=target, nativeSha256=sha(source),
                images=binaries, desktops=observations, passed=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("native", "x11", "wayland"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    document = json.dumps(replay(args.native, args.x11, args.wayland), indent=2, ensure_ascii=False)
    if args.output:
        with args.output.open("x", encoding="utf-8") as stream:
            print(document, file=stream)
    else:
        print(document)
